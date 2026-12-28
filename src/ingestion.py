"""Etape 1 : fichiers M5 et parametres fournisseurs -> schema raw."""
import zipfile

import numpy as np
import pandas as pd

from . import base, config as c


def lire_m5():
    with zipfile.ZipFile(c.ZIP_M5) as z:
        cal = pd.read_csv(z.open("calendar.csv"), keep_default_na=False)
        morceaux = [m[(m.dept_id == c.DEPARTEMENT) & m.store_id.isin(c.MAGASINS)]
                    for m in pd.read_csv(z.open("sales_train_evaluation.csv"), chunksize=3000)]
        ventes = pd.concat(morceaux, ignore_index=True)
        morceaux = [m[m.item_id.str.startswith(c.DEPARTEMENT + "_") & m.store_id.isin(c.MAGASINS)]
                    for m in pd.read_csv(z.open("sell_prices.csv"), chunksize=500_000)]
        prix = pd.concat(morceaux, ignore_index=True)
    return cal, ventes, prix


def parametres_appro(ventes):
    """Fournisseur, delai et conditionnement par produit et magasin (SIMULES, graine fixe)."""
    rng = np.random.default_rng(c.GRAINE)
    produits = np.sort(ventes.item_id.unique())
    fournisseur = dict(zip(produits, rng.choice([1, 2, 3, 4], len(produits), p=[.3, .3, .25, .15])))
    # Conditionnement selon le volume observe AVANT la calibration (aucune donnee future)
    jours = [f"d_{i}" for i in range(1046, 1411)]  # 365 jours jusqu'au 2014-12-08 exclu
    moyenne = ventes[jours].mean(axis=1)
    lot = np.select([moyenne < 0.5, moyenne < 2, moyenne < 10], [2, 6, 12], 24)
    p = ventes[["item_id", "store_id"]].copy()
    p["fournisseur_id"] = p.item_id.map(fournisseur)
    p["lot"] = lot
    p["delai_jours"] = p.fournisseur_id.map({k: v[1] for k, v in c.FOURNISSEURS.items()})
    p["date_effet"] = "2011-01-29"
    ch = c.CHANGEMENT_DELAI
    n = p[p.fournisseur_id == ch["fournisseur_id"]].copy()
    n["delai_jours"], n["date_effet"] = ch["delai"], ch["date_effet"]
    return pd.concat([p, n], ignore_index=True)


def main():
    base.preparer_base()
    cal, ventes, prix = lire_m5()
    assert ventes.shape[0] == 823 * len(c.MAGASINS), ventes.shape
    ids = ["item_id", "dept_id", "cat_id", "store_id", "state_id"]
    jours = [k for k in ventes.columns if k.startswith("d_")]

    base.remplacer_table("m5_calendrier", {
        "date": "date", "wm_yr_wk": "int", "d": "varchar(6)",
        "event_name_1": "varchar(40)", "event_type_1": "varchar(20)",
        "snap_CA": "tinyint", "snap_TX": "tinyint", "snap_WI": "tinyint"}, cal)
    base.remplacer_table("m5_article", {
        "item_id": "varchar(20)", "dept_id": "varchar(10)", "cat_id": "varchar(10)",
        "store_id": "varchar(5)", "state_id": "varchar(2)"}, ventes[ids])

    def lots():
        for i in range(0, len(jours), 250):
            yield ventes[["item_id", "store_id"] + jours[i:i + 250]].melt(
                ["item_id", "store_id"], var_name="d", value_name="quantite")
    base.remplacer_table("m5_ventes", {
        "item_id": "varchar(20)", "store_id": "varchar(5)", "d": "varchar(6)", "quantite": "int"}, lots())
    base.remplacer_table("m5_prix", {
        "store_id": "varchar(5)", "item_id": "varchar(20)", "wm_yr_wk": "int",
        "sell_price": "decimal(8,2)"}, prix)
    base.remplacer_table("param_appro", {
        "item_id": "varchar(20)", "store_id": "varchar(5)", "date_effet": "date",
        "fournisseur_id": "tinyint", "delai_jours": "tinyint", "lot": "smallint"}, parametres_appro(ventes))
    base.remplacer_table("fournisseur", {
        "fournisseur_id": "tinyint", "nom": "varchar(40)", "proba_retard": "decimal(4,2)"},
        pd.DataFrame([(k, v[0], v[2]) for k, v in c.FOURNISSEURS.items()],
                     columns=["fournisseur_id", "nom", "proba_retard"]))
    print(f"  controle source : {int(ventes[jours].to_numpy().sum()):,} unites vendues")


if __name__ == "__main__":
    main()
