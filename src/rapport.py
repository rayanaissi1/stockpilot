"""Etape finale : figures (docs/figures) et rapport Word. Les chiffres viennent des resultats."""
import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

from . import base, config as c

DOCS = c.RACINE / "docs"
FIG = DOCS / "figures"
BLEU, ORANGE, VERT = "#257de0", "#f47230", "#00b894"
ENCRE, GRIS, GRILLE = "#191919", "#666666", "#e3e3e3"


def n(x, d=0):
    return f"{x:,.{d}f}".replace(",", "\u202f").replace(".", ",")


def pct(x, d=1, signe=False):
    t = f"{x * 100:+.{d}f}" if signe else f"{x * 100:.{d}f}"
    return t.replace(".", ",").replace("-", "\u2212") + "\u00a0%"


# ---------------------------------------------------------------- figures
def axe(l=8.2, h=4.2):
    plt.rcParams.update({"font.family": "Segoe UI", "font.size": 10.5, "text.color": ENCRE,
                         "axes.labelcolor": GRIS, "xtick.color": GRIS, "ytick.color": GRIS})
    f, a = plt.subplots(figsize=(l, h), layout="constrained")
    a.spines[["top", "right", "left"]].set_visible(False)
    a.spines["bottom"].set_color(GRILLE)
    a.tick_params(length=0)
    a.set_axisbelow(True)
    return f, a


def sauver(f, nom):
    FIG.mkdir(parents=True, exist_ok=True)
    f.savefig(FIG / f"{nom}.png", dpi=170, facecolor="white")
    plt.close(f)


def figures(s, p, ex):
    k = base.lire("SELECT * FROM mart.courbe_service_stock WHERE periode='Test'")
    f, a = axe()
    a.grid(color=GRILLE, lw=.8)
    for nom, coul in (("Règle de référence", ORANGE), ("Même formule, moyenne 28 jours", VERT),
                      ("Politique proposée", BLEU)):
        d = k[k.politique == nom].sort_values("stock_moyen")
        d = d[d.stock_moyen.between(65e3, 160e3)]
        a.plot(d.stock_moyen / 1e3, d.ca_perdu / 1e3, color=coul, lw=2, label=nom)
    for b, coul, t, dec in ((s["reference"], ORANGE, "Référence retenue\n(14 jours)", (12, 10)),
                            (s["proposee"], BLEU, "Proposée, réglage\nchoisi en validation", (-118, -42))):
        x, y = b["stock_moyen"] / 1e3, b["ca_perdu"] / 1e3
        a.plot(x, y, "o", ms=10, color=coul, mec="white", mew=2, zorder=5)
        a.annotate(t, (x, y), xytext=dec, textcoords="offset points", fontsize=9.5)
    a.set(xlabel="Stock moyen (milliers de $, au coût d'achat)", ylabel="CA perdu en 52 semaines (milliers de $)", ylim=0)
    a.legend(frameon=False, loc="upper right")
    sauver(f, "courbe_service_stock")

    f, a = axe(7.2, 2.5)
    noms = ["Naïf saisonnier", "Moyenne 28 jours", "LightGBM"][::-1]
    v = [p["test"][x]["wape"] * 100 for x in noms]
    a.barh(noms, v, color=BLEU, height=.45)
    for i, x in enumerate(v):
        a.text(x + 1, i, n(x, 1) + " %", va="center")
    a.set(xlim=(0, 92), xticks=[])
    sauver(f, "wape")

    f, a = axe(7.2, 3.2)
    cas = list(s["sensibilite"].items())
    for i, (_, d) in enumerate(cas):
        for j, (val, coul, lab) in enumerate(((d["ca_perdu_reference_meme_stock"], ORANGE, "Référence, au même stock"),
                                              (d["proposee"]["ca_perdu"], BLEU, "Politique proposée"))):
            x = i + (j - .5) * .3
            a.bar(x, val / 1e3, .28, color=coul, label=lab if i == 0 else None)
            a.text(x, val / 1e3 + 4, n(val / 1e3), ha="center", fontsize=9.5)
    a.set(xticks=range(len(cas)), xticklabels=[x for x, _ in cas], yticks=[], ylabel="CA perdu (milliers de $)", ylim=(0, 285))
    a.legend(frameon=False, loc="upper left", ncols=2)
    sauver(f, "sensibilite")

    d = base.lire(f"""SELECT t.date_jour, s.scenario_key, s.cloture, s.perdu FROM mart.fait_stock s
        JOIN mart.dim_date t ON t.date_key=s.date_key
        WHERE s.magasin_key={ex.magasin_key} AND s.produit_key={ex.produit_key}
          AND t.date_jour BETWEEN '2015-08-31' AND '2015-12-20' ORDER BY t.date_jour""")
    plt.rcParams.update({"font.family": "Segoe UI", "font.size": 10.5})
    f, axes = plt.subplots(2, 1, figsize=(8.2, 4.2), sharex=True, sharey=True, layout="constrained")
    for a, (sc, nom, coul) in zip(axes, ((1, "Règle de référence", ORANGE), (2, "Politique proposée", BLEU))):
        e = d[d.scenario_key == sc]
        j = pd.to_datetime(e.date_jour)
        a.fill_between(j, e.cloture, step="mid", color=coul, alpha=.12, lw=0)
        a.step(j, e.cloture, where="mid", color=coul, lw=2)
        r = e.perdu.to_numpy() > 0
        a.plot(j[r], [0] * r.sum(), "x", color=ENCRE, ms=6, mew=1.6, clip_on=False, zorder=5)
        a.set_title(f"{nom} : {r.sum()} jours avec ventes perdues (croix)", loc="left", fontsize=10.5, color=ENCRE)
        a.spines[["top", "right", "left"]].set_visible(False)
        a.spines["bottom"].set_color(GRILLE)
        a.tick_params(length=0, colors=GRIS)
        a.grid(axis="y", color=GRILLE, lw=.8)
        a.set_axisbelow(True)
        a.set_ylim(0)
    axes[1].xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%d/%m/%Y"))
    f.supylabel("Stock en fin de journée (unités)", color=GRIS, fontsize=10.5)
    sauver(f, "exemple_stock")


# ---------------------------------------------------------------- Word
class Rapport:
    def __init__(self):
        self.d = Document()
        s = self.d.sections[0]
        s.page_width, s.page_height = Cm(21), Cm(29.7)
        s.left_margin = s.right_margin = Cm(2.3)
        s.top_margin = s.bottom_margin = Cm(2.2)
        st = self.d.styles
        for nom, t, av, ap in (("Normal", 11, 0, 7), ("Title", 26, 0, 4), ("Heading 1", 17, 20, 7), ("Heading 2", 13, 13, 4)):
            x = st[nom]
            x.font.name, x.font.size = "Calibri", Pt(t)
            rf = x.element.get_or_add_rPr().get_or_add_rFonts()
            for att in list(rf.attrib):
                if "Theme" in att:
                    del rf.attrib[att]
            for att in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
                rf.set(qn(att), "Calibri")
            x.paragraph_format.space_before, x.paragraph_format.space_after = Pt(av), Pt(ap)
            if nom != "Normal":
                x.font.bold, x.font.color.rgb = True, RGBColor(0x1B, 0x3A, 0x5C)
        st["Normal"].paragraph_format.line_spacing = 1.12
        for x in ("List Bullet", "List Number"):
            st[x].paragraph_format.space_after = Pt(3)
        lang = OxmlElement("w:lang")
        lang.set(qn("w:val"), "fr-FR")
        st["Normal"].element.get_or_add_rPr().append(lang)
        pied = s.footer.paragraphs[0]
        pied.alignment = WD_ALIGN_PARAGRAPH.CENTER
        for genre, txt in (("begin", None), (None, "PAGE"), ("end", None)):
            r = pied.add_run()
            e = OxmlElement("w:fldChar" if genre else "w:instrText")
            if genre:
                e.set(qn("w:fldCharType"), genre)
            else:
                e.text = txt
            r._r.append(e)
        self.nf = self.nt = 0

    def riche(self, par, t):
        for i, x in enumerate(t.split("**")):
            par.add_run(x).bold = i % 2 == 1
        return par

    def h1(self, t): self.d.add_heading(t, 1)
    def h2(self, t): self.d.add_heading(t, 2)
    def p(self, t): return self.riche(self.d.add_paragraph(), t)

    def puces(self, *xs):
        for x in xs:
            self.riche(self.d.add_paragraph(style="List Bullet"), x)

    def formule(self, t):
        q = self.d.add_paragraph()
        q.paragraph_format.left_indent = Cm(1)
        q.add_run(t).italic = True

    def image(self, nom, legende, l=16.2):
        self.nf += 1
        q = self.d.add_paragraph()
        q.paragraph_format.keep_with_next = True
        q.paragraph_format.space_after = Pt(2)
        q.add_run().add_picture(str(FIG / nom), width=Cm(l))
        q._p.xpath(".//wp:docPr")[0].set("descr", legende)
        self.leg(f"Figure {self.nf}. {legende}")

    def leg(self, t, apres=11, garder=False):
        q = self.d.add_paragraph()
        r = q.add_run(t)
        r.font.size, r.font.color.rgb = Pt(9.5), RGBColor(0x55, 0x55, 0x55)
        q.paragraph_format.space_after = Pt(apres)
        q.paragraph_format.keep_with_next = garder

    def table(self, legende, entetes, lignes, largeurs):
        self.nt += 1
        self.leg(f"Tableau {self.nt}. {legende}", 3, True)
        t = self.d.add_table(rows=1, cols=len(entetes), style="Table Grid")
        t.autofit = False
        b = t._tbl.tblPr.xpath("./w:tblBorders")
        bord = OxmlElement("w:tblBorders")
        for cote in ("top", "left", "bottom", "right", "insideH", "insideV"):
            e = OxmlElement(f"w:{cote}")
            e.set(qn("w:val"), "single" if cote in ("bottom", "insideH") else "nil")
            e.set(qn("w:sz"), "4"); e.set(qn("w:color"), "D0D0D0")
            bord.append(e)
        t._tbl.tblPr.append(bord)
        for _ in lignes:
            t.add_row()
        for i, l in enumerate([entetes, *lignes]):
            tr = t.rows[i]._tr.get_or_add_trPr()
            tr.append(OxmlElement("w:cantSplit"))
            if i == 0:
                tr.append(OxmlElement("w:tblHeader"))
            for j, x in enumerate(l):
                cel = t.cell(i, j)
                cel.width = Cm(largeurs[j])
                par = cel.paragraphs[0]
                par.paragraph_format.space_after = par.paragraph_format.space_before = Pt(2.5)
                par.paragraph_format.keep_with_next = i < len(lignes)
                self.riche(par, f"**{x}**" if i == 0 else str(x))
                for r in par.runs:
                    r.font.size = Pt(10)
                if i == 0:
                    f = OxmlElement("w:shd")
                    f.set(qn("w:val"), "clear"); f.set(qn("w:fill"), "E8EFF7")
                    cel._tc.get_or_add_tcPr().append(f)
        self.d.add_paragraph().paragraph_format.space_after = Pt(4)


def exemple():
    """Une recommandation reelle, a volume moyen, dont le lot n'est pas trivial."""
    return base.lire("""
        SELECT TOP 1 r.*, p.produit_code, m.magasin_code, a.delai_jours, a.lot, f.fournisseur
        FROM mart.fait_recommandation r
        JOIN mart.dim_produit p ON p.produit_key=r.produit_key JOIN mart.dim_magasin m ON m.magasin_key=r.magasin_key
        JOIN mart.dim_date d ON d.date_key=r.date_commande_key
        JOIN mart.dim_param_appro a ON a.produit_key=r.produit_key AND a.magasin_key=r.magasin_key
             AND d.date_jour BETWEEN a.valide_du AND a.valide_au
        JOIN mart.dim_fournisseur f ON f.fournisseur_key=a.fournisseur_key
        WHERE r.date_commande_key=20151108 AND r.demande_prevue BETWEEN 60 AND 110 AND r.stock_disponible > 10
          AND r.quantite_recommandee > 0 AND a.fournisseur_key=3
        ORDER BY r.marge_menacee DESC, r.produit_key""").iloc[0]


def ecrire(s, p, ex):
    from .texte_rapport import rediger
    r = Rapport()
    rediger(r, s, p, ex, n, pct, FIG)
    r.d.core_properties.title = "StockPilot : rapport de projet"
    r.d.core_properties.author = ""
    r.d.save(DOCS / "Rapport_StockPilot.docx")


def main():
    s = json.loads((c.DONNEES / "bilan_simulation.json").read_text("utf-8"))
    p = json.loads((c.DONNEES / "bilan_prevision.json").read_text("utf-8"))
    ex = exemple()
    figures(s, p, ex)
    ecrire(s, p, ex)
    print("  docs/Rapport_StockPilot.docx")


if __name__ == "__main__":
    main()
