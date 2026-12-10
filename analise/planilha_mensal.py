# -*- coding: utf-8 -*-
"""Gera relatorios/recebimentos_mensais_alvos.xlsx
   Aba 'Mensal': mês a mês × alvo (+ total).
   Aba 'Detalhe': todos os lançamentos para os alvos.
"""
import os
import sqlite3

import pandas as pd
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from alvos import ALVOS, classificar

BASE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(BASE, "extratos.db")
OUT = os.path.join(BASE, "relatorios", "recebimentos_mensais_alvos.xlsx")


def main():
    con = sqlite3.connect(DB)
    df = pd.read_sql(
        """SELECT t.data, c.banco, c.natureza, c.titular, t.descricao,
                  t.detalhe, t.contraparte, t.contraparte_doc, t.valor
           FROM transacoes t JOIN contas c ON c.id=t.conta_id
           WHERE t.tipo='saida'""", con)
    con.close()

    cl = df.apply(lambda r: classificar(
        r["contraparte"], r["contraparte_doc"], r["descricao"], r["detalhe"]),
        axis=1)
    df["alvo"] = [c[0] for c in cl]
    df = df[df["alvo"] != ""].copy()
    df["dt"] = pd.to_datetime(df["data"])
    df["mes"] = df["dt"].dt.strftime("%m/%Y")
    df["mes_ord"] = df["dt"].dt.strftime("%Y-%m")

    # ---------- pivô mês × alvo ----------
    piv = df.pivot_table(index="mes_ord", columns="alvo", values="valor",
                         aggfunc="sum", fill_value=0)
    ordem = [a for a in ALVOS if a in piv.columns]
    piv = piv[ordem]
    piv.columns = [c.capitalize() for c in piv.columns]
    piv["Total alvos"] = piv.sum(axis=1)
    piv.index = [f"{m[5:7]}/{m[:4]}" for m in piv.index]
    piv.index.name = "Mês"

    # ---------- detalhe ----------
    det = (df.sort_values("data")
           [["data", "alvo", "banco", "natureza", "titular", "descricao",
             "contraparte", "contraparte_doc", "valor"]])
    det.columns = ["Data", "Alvo", "Banco", "Origem", "Conta origem",
                   "Descrição", "Contraparte", "CPF/CNPJ", "Valor"]

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with pd.ExcelWriter(OUT, engine="openpyxl") as xw:
        piv.to_excel(xw, sheet_name="Mensal")
        det.to_excel(xw, sheet_name="Detalhe", index=False)

        wb = xw.book
        ws = wb["Mensal"]
        hdr_fill = PatternFill("solid", fgColor="1F2937")
        hdr_font = Font(bold=True, color="FFFFFF")
        for cell in ws[1]:
            cell.fill = hdr_fill
            cell.font = hdr_font
            cell.alignment = Alignment(horizontal="center")
        ncols = ws.max_column
        for r in range(2, ws.max_row + 1):
            for c in range(2, ncols + 1):
                ws.cell(r, c).number_format = '#,##0.00'
        # linha de total
        tr = ws.max_row + 1
        ws.cell(tr, 1, "TOTAL").font = Font(bold=True)
        for c in range(2, ncols + 1):
            cell = ws.cell(tr, c, f"=SUM({get_column_letter(c)}2:"
                                  f"{get_column_letter(c)}{tr-1})")
            cell.font = Font(bold=True)
            cell.number_format = '#,##0.00'
            cell.fill = PatternFill("solid", fgColor="E5E7EB")
        ws.column_dimensions["A"].width = 12
        for c in range(2, ncols + 1):
            ws.column_dimensions[get_column_letter(c)].width = 16
        ws.freeze_panes = "B2"

        ws2 = wb["Detalhe"]
        for cell in ws2[1]:
            cell.fill = hdr_fill
            cell.font = hdr_font
        for r in range(2, ws2.max_row + 1):
            ws2.cell(r, 9).number_format = '#,##0.00'
        larguras = [11, 10, 14, 9, 22, 34, 40, 20, 12]
        for i, w in enumerate(larguras, 1):
            ws2.column_dimensions[get_column_letter(i)].width = w
        ws2.freeze_panes = "A2"

    print("gerado:", OUT)
    print(piv.round(2).to_string())


if __name__ == "__main__":
    main()
