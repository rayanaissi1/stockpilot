"""Donnees lues dans l'entrepot, sous forme de matrices jours x series."""
from dataclasses import dataclass

import numpy as np
import pandas as pd

from . import base, config as c


@dataclass
class Panneau:
    dates: pd.DatetimeIndex      # toutes les dates du calendrier
    nb_connus: int               # nombre de jours avec ventes observees
    ventes: np.ndarray           # [jours connus, series] ; NaN avant le lancement
    prix: np.ndarray             # [toutes les dates, series]
    snap: np.ndarray             # [toutes les dates, series]
    evenement: np.ndarray        # [toutes les dates], code du type d'evenement
    series: pd.DataFrame         # magasin_key, produit_key

    def indice(self, date):
        return self.dates.get_loc(pd.Timestamp(date))


def charger():
    cal = base.lire("SELECT date_key, date_jour, type_evenement, snap_CA, snap_TX, snap_WI "
                    "FROM mart.dim_date ORDER BY date_key")
    dates = pd.DatetimeIndex(pd.to_datetime(cal.date_jour))
    series = base.lire("""
        SELECT m.magasin_key, p.produit_key, m.magasin_code, m.etat, p.produit_code
        FROM raw.m5_article a JOIN mart.dim_magasin m ON m.magasin_code = a.store_id
        JOIN mart.dim_produit p ON p.produit_code = a.item_id
        ORDER BY m.magasin_key, p.produit_key""")
    nb_produits = series.produit_key.max()
    jour = {k: i for i, k in enumerate(cal.date_key)}
    fin = int(base.lire("SELECT MAX(date_key) k FROM mart.fait_ventes").k[0])
    ventes = np.full((jour[fin] + 1, len(series)), np.nan, np.float32)
    with base.connexion() as cn:
        cur = cn.execute("SELECT date_key, (magasin_key-1)*? + produit_key-1, quantite "
                         "FROM mart.fait_ventes", int(nb_produits))
        while lot := cur.fetchmany(200_000):
            a = np.array([tuple(r) for r in lot], dtype=np.int64)
            ventes[[jour[k] for k in a[:, 0]], a[:, 1]] = a[:, 2]

    # Prix par semaine, y compris les semaines a venir : l'enseigne fixe ses propres prix.
    pr = base.lire("""
        SELECT x.wm_yr_wk, m.magasin_key, p.produit_key, CAST(x.sell_price AS float) prix
        FROM raw.m5_prix x JOIN mart.dim_magasin m ON m.magasin_code = x.store_id
        JOIN mart.dim_produit p ON p.produit_code = x.item_id""")
    sem = base.lire("SELECT semaine_walmart w FROM staging.stg_calendrier ORDER BY date_key").w.to_numpy()
    semaines, position = np.unique(sem, return_inverse=True)
    par_sem = np.full((len(semaines), len(series)), np.nan, np.float32)
    par_sem[np.searchsorted(semaines, pr.wm_yr_wk),
            (pr.magasin_key - 1) * nb_produits + pr.produit_key - 1] = pr.prix
    snap = np.column_stack([cal[f"snap_{e}"].to_numpy(np.int8) for e in series.etat])
    types = {None: 0, "Cultural": 1, "National": 2, "Religious": 3, "Sporting": 4}
    evt = cal.type_evenement.map(lambda x: types[x if isinstance(x, str) else None]).to_numpy(np.int8)
    return Panneau(dates, len(ventes), ventes, par_sem[position], snap, evt, series)
