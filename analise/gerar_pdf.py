# -*- coding: utf-8 -*-
"""Gera relatorios/recebimentos_mensais_alvos.pdf
   - página 1: totais por alvo + tabela mês a mês
   - páginas seguintes: detalhe de todos os lançamentos aos alvos
"""
import os
import sqlite3

import pandas as pd
from fpdf import FPDF

from alvos import ALVOS, classificar

BASE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(BASE, "extratos.db")
OUT = os.path.join(BASE, "relatorios", "recebimentos_mensais_alvos.pdf")


def brl(v):
    return f"R$ {v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def latin(s):
    return str(s).encode("latin-1", "replace").decode("latin-1")


def main():
    con = sqlite3.connect(DB)
    df = pd.read_sql(
        """SELECT t.data, c.banco, c.natureza, c.titular, t.descricao,
                  t.detalhe, t.contraparte, t.contraparte_doc, t.valor
           FROM transacoes t JOIN contas c ON c.id=t.conta_id
           WHERE t.tipo='saida'""", con)
    con.close()
    df["alvo"] = [c[0] for c in df.apply(
        lambda r: classificar(r["contraparte"], r["contraparte_doc"],
                              r["descricao"], r["detalhe"]), axis=1)]
    df = df[df["alvo"] != ""].copy()
    df["dt"] = pd.to_datetime(df["data"])
    df["mes_ord"] = df["dt"].dt.strftime("%Y-%m")

    piv = df.pivot_table(index="mes_ord", columns="alvo", values="valor",
                         aggfunc="sum", fill_value=0)
    ordem = list(ALVOS)          # todos os alvos, mesmo sem movimento
    for a in ordem:
        if a not in piv.columns:
            piv[a] = 0.0
    piv = piv[ordem]

    pdf = FPDF(orientation="L", unit="mm", format="A4")
    pdf.set_auto_page_break(auto=True, margin=15)

    # ---------- página resumo ----------
    pdf.add_page()
    pdf.set_font("helvetica", "B", 18)
    pdf.cell(0, 12, latin("Recebimentos por alvo — mês a mês"), new_x="LMARGIN",
             new_y="NEXT")
    pdf.set_font("helvetica", "", 10)
    pdf.cell(0, 6, latin(f"Período: {df['data'].min()} a {df['data'].max()}   ·   "
                         f"fonte: extratos.db"), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)

    # totais por alvo
    tot = df.groupby("alvo")["valor"].agg(["sum", "count"])
    pdf.set_font("helvetica", "B", 11)
    cw = [50, 45, 25, 45]
    for h, w in zip(["Alvo", "Total recebido", "Envios", "Maior envio"], cw):
        pdf.cell(w, 8, latin(h), border=1, align="C",
                 fill=True)
    pdf.ln()
    pdf.set_font("helvetica", "", 10)
    for a in ordem:
        sub = df[df["alvo"] == a]
        pdf.cell(cw[0], 7, latin(a.capitalize()), border=1)
        pdf.cell(cw[1], 7, brl(sub["valor"].sum()), border=1, align="R")
        pdf.cell(cw[2], 7, str(len(sub)), border=1, align="C")
        pdf.cell(cw[3], 7, brl(sub["valor"].max()), border=1, align="R")
        pdf.ln()
    pdf.set_font("helvetica", "B", 10)
    pdf.cell(cw[0], 7, "TOTAL", border=1, fill=True)
    pdf.cell(cw[1], 7, brl(df["valor"].sum()), border=1, align="R", fill=True)
    pdf.cell(cw[2], 7, str(len(df)), border=1, align="C", fill=True)
    pdf.cell(cw[3], 7, "", border=1, fill=True)
    pdf.ln(10)

    # ---------- tabela mensal ----------
    pdf.set_font("helvetica", "B", 12)
    pdf.cell(0, 9, latin("Mês a mês"), new_x="LMARGIN", new_y="NEXT")
    col_w = [26] + [40] * len(ordem) + [44]
    headers = ["Mês"] + [a.capitalize() for a in ordem] + ["Total alvos"]
    pdf.set_font("helvetica", "B", 10)
    for h, w in zip(headers, col_w):
        pdf.cell(w, 8, latin(h), border=1, align="C", fill=True)
    pdf.ln()
    pdf.set_font("helvetica", "", 9)
    ano_atual = None
    for mes, row in piv.iterrows():
        ano = mes[:4]
        # subtotal quando o ano muda
        if ano_atual is not None and ano != ano_atual:
            sub = piv[piv.index.str.startswith(ano_atual)]
            pdf.set_font("helvetica", "B", 9)
            pdf.cell(col_w[0], 7, f"Subtotal {ano_atual}", border=1,
                     align="C", fill=True)
            for i, a in enumerate(ordem):
                pdf.cell(col_w[1 + i], 7, brl(sub[a].sum()), border=1,
                         align="R", fill=True)
            pdf.cell(col_w[-1], 7, brl(sub.values.sum()), border=1,
                     align="R", fill=True)
            pdf.ln()
            pdf.set_font("helvetica", "", 9)
        ano_atual = ano
        pdf.cell(col_w[0], 6.5, f"{mes[5:7]}/{mes[:4]}", border=1, align="C")
        for i, a in enumerate(ordem):
            v = row[a]
            pdf.cell(col_w[1 + i], 6.5,
                     brl(v) if v else "-", border=1, align="R")
        pdf.cell(col_w[-1], 6.5, brl(row.sum()), border=1, align="R")
        pdf.ln()
    # subtotal do último ano
    if ano_atual is not None:
        sub = piv[piv.index.str.startswith(ano_atual)]
        pdf.set_font("helvetica", "B", 9)
        pdf.cell(col_w[0], 7, f"Subtotal {ano_atual}", border=1,
                 align="C", fill=True)
        for i, a in enumerate(ordem):
            pdf.cell(col_w[1 + i], 7, brl(sub[a].sum()), border=1,
                     align="R", fill=True)
        pdf.cell(col_w[-1], 7, brl(sub.values.sum()), border=1,
                 align="R", fill=True)
        pdf.ln()
    # total geral
    pdf.cell(col_w[0], 7, "TOTAL GERAL", border=1, fill=True)
    for i, a in enumerate(ordem):
        pdf.cell(col_w[1 + i], 7, brl(piv[a].sum()), border=1, align="R",
                 fill=True)
    pdf.cell(col_w[-1], 7, brl(piv.values.sum()), border=1, align="R",
             fill=True)

    # ---------- detalhe ----------
    pdf.add_page()
    pdf.set_font("helvetica", "B", 12)
    pdf.cell(0, 9, latin("Detalhe dos lançamentos"),
             new_x="LMARGIN", new_y="NEXT")
    dc = [22, 22, 22, 30, 100, 30, 40]
    dh = ["Data", "Alvo", "Banco", "Conta origem", "Contraparte",
          "CPF/CNPJ", "Valor"]
    pdf.set_font("helvetica", "B", 9)
    for h, w in zip(dh, dc):
        pdf.cell(w, 7, latin(h), border=1, align="C", fill=True)
    pdf.ln()
    pdf.set_font("helvetica", "", 8)
    for _, r in df.sort_values("data").iterrows():
        if pdf.get_y() > 190:
            pdf.add_page()
            pdf.set_font("helvetica", "B", 9)
            for h, w in zip(dh, dc):
                pdf.cell(w, 7, latin(h), border=1, align="C", fill=True)
            pdf.ln()
            pdf.set_font("helvetica", "", 8)
        pdf.cell(dc[0], 5.5, r["data"], border=1)
        pdf.cell(dc[1], 5.5, latin(r["alvo"].capitalize()), border=1)
        pdf.cell(dc[2], 5.5, latin(r["banco"][:12]), border=1)
        pdf.cell(dc[3], 5.5, latin(str(r["titular"])[:18]), border=1)
        pdf.cell(dc[4], 5.5, latin(str(r["contraparte"] or
                                       r["descricao"])[:55]), border=1)
        pdf.cell(dc[5], 5.5, latin(str(r["contraparte_doc"] or "")[:20]),
                 border=1)
        pdf.cell(dc[6], 5.5, brl(r["valor"]), border=1, align="R")
        pdf.ln()

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    pdf.output(OUT)
    print("gerado:", OUT, f"({len(df)} lançamentos)")


if __name__ == "__main__":
    main()
