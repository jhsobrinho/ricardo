# -*- coding: utf-8 -*-
"""Gera relatorios/alvos_bancos_destino.pdf
   Resumo por alvo + bancos que receberam os envios (banco_destino).
"""
import collections
import os
import re
import sqlite3

from fpdf import FPDF

from alvos import ALVOS, classificar

BASE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(BASE, "extratos.db")
OUT = os.path.join(BASE, "relatorios", "alvos_bancos_destino.pdf")

COR = {"ricardo": (52, 211, 153), "vanessa": (244, 114, 182),
       "ivanilda": (250, 204, 21), "sergio": (56, 189, 248),
       "infinity": (167, 139, 250)}


def brl(v):
    return f"R$ {v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def latin(s):
    return str(s).encode("latin-1", "replace").decode("latin-1")


def main():
    con = sqlite3.connect(DB)
    rows = con.execute(
        "SELECT t.data, c.banco, c.natureza, t.contraparte, t.contraparte_doc,"
        " t.descricao, t.detalhe, t.valor FROM transacoes t"
        " JOIN contas c ON c.id=t.conta_id WHERE t.tipo='saida'").fetchall()
    con.close()

    alvos = {a: [] for a in ALVOS}
    for r in rows:
        a, _ = classificar(r[3], r[4], r[5], r[6])
        if a:
            alvos[a].append(r)

    pdf = FPDF(orientation="P", unit="mm", format="A4")
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.set_fill_color(31, 41, 55)

    pdf.add_page()
    pdf.set_font("helvetica", "B", 18)
    pdf.cell(0, 12, latin("Alvos — bancos de destino dos envios"),
             new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("helvetica", "", 10)
    pdf.cell(0, 6, latin("Conta(s) bancária(s) que receberam os recursos, "
                         "conforme registrado nos extratos"),
             new_x="LMARGIN", new_y="NEXT")
    pdf.ln(6)

    # ---------------- resumo geral ----------------
    cw = [40, 40, 20, 40, 30]
    pdf.set_font("helvetica", "B", 10)
    for h, w in zip(["Alvo", "Total recebido", "Envios", "Banco principal",
                     "Nº bancos"], cw):
        pdf.cell(w, 8, latin(h), border=1, align="C", fill=True)
    pdf.ln()
    pdf.set_font("helvetica", "", 9)
    for a in ALVOS:
        lst = alvos[a]
        if not lst:
            continue
        agg = _bancos(lst)
        top_b = max(agg, key=lambda k: agg[k][1])
        pdf.cell(cw[0], 7, latin(a.capitalize()), border=1)
        pdf.cell(cw[1], 7, brl(sum(x[1] for x in agg.values())), border=1,
                 align="R")
        pdf.cell(cw[2], 7, str(len(lst)), border=1, align="C")
        pdf.cell(cw[3], 7, latin(top_b[:26]), border=1)
        pdf.cell(cw[4], 7, str(len(agg)), border=1, align="C")
        pdf.ln()
    pdf.ln(8)

    # ---------------- por alvo ----------------
    for a in ALVOS:
        lst = alvos[a]
        if not lst:
            continue
        agg = _bancos(lst)
        total = sum(x[1] for x in agg.values())
        pdf.set_font("helvetica", "B", 13)
        r_, g_, b_ = COR.get(a, (124, 108, 255))
        pdf.set_text_color(r_, g_, b_)
        pdf.cell(0, 9, latin(f"{a.upper()}   —   {len(lst)} envios   ·   "
                             f"{brl(total)}"), new_x="LMARGIN", new_y="NEXT")
        pdf.set_text_color(0, 0, 0)
        bw = [70, 20, 40, 22]
        pdf.set_font("helvetica", "B", 9)
        for h, w in zip(["Banco de destino", "Envios", "Total",
                         "% do alvo"], bw):
            pdf.cell(w, 7, latin(h), border=1, align="C", fill=True)
        pdf.ln()
        pdf.set_font("helvetica", "", 9)
        for banco, (n, v) in sorted(agg.items(), key=lambda x: -x[1][1]):
            pdf.cell(bw[0], 6.5, latin(banco[:44]), border=1)
            pdf.cell(bw[1], 6.5, str(n), border=1, align="C")
            pdf.cell(bw[2], 6.5, brl(v), border=1, align="R")
            pdf.cell(bw[3], 6.5, f"{v/total*100:.1f}%", border=1, align="R")
            pdf.ln()
        pdf.set_font("helvetica", "B", 9)
        pdf.cell(bw[0], 7, "TOTAL", border=1, fill=True)
        pdf.cell(bw[1], 7, str(len(lst)), border=1, align="C", fill=True)
        pdf.cell(bw[2], 7, brl(total), border=1, align="R", fill=True)
        pdf.cell(bw[3], 7, "100%", border=1, align="R", fill=True)
        pdf.ln(6)

        # maiores envios do alvo
        pdf.set_font("helvetica", "B", 10)
        pdf.cell(0, 7, latin("Maiores envios:"), new_x="LMARGIN",
                 new_y="NEXT")
        pdf.set_font("helvetica", "", 8)
        for r in sorted(lst, key=lambda x: -x[7])[:8]:
            data, banco_o, nat, cp, cpdoc, desc, det, valor = r
            dest = re.search(r"banco_destino:(.+)", det or "")
            linha = (f"{data}   {banco_o[:10]:10s} -> "
                     f"{(dest.group(1) if dest else '-')[:38]:38s} "
                     f"{brl(valor)}")
            pdf.cell(0, 5, latin(linha), new_x="LMARGIN", new_y="NEXT")
        pdf.ln(8)

    pdf.ln(4)
    pdf.set_font("helvetica", "I", 8)
    pdf.cell(0, 5, latin("Nota: 'sem info' = extratos de origem (BB, Itaú,"
                         " Santander, Inter) que não registram o banco de"
                         " destino; nesses casos o próprio banco de origem"
                         " é indicado."), new_x="LMARGIN", new_y="NEXT")

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    pdf.output(OUT)
    print("gerado:", OUT)


def _bancos(lst):
    agg = collections.defaultdict(lambda: [0, 0.0])
    for data, banco, nat, cp, cpdoc, desc, det, valor in lst:
        m = re.search(r"banco_destino:(.+)", det or "")
        k = m.group(1).strip() if m else f"sem info (origem {banco})"
        agg[k][0] += 1
        agg[k][1] += valor
    return agg


if __name__ == "__main__":
    main()
