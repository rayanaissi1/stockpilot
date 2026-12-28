"""Etape 3 : previsions hebdomadaires a 14 jours, evaluees sans donnee future."""
import json
import sys
import warnings

import lightgbm as lgb
import numpy as np
import pandas as pd

from . import base, config as c
from .panneau import charger

VARIABLES = ["horizon", "jour_semaine", "mois", "evenement", "snap", "prix", "prix_relatif",
             "moy7", "moy28", "moy56", "ecart28", "part_zero28", "jour4", "jour8",
             "an_passe", "anciennete", "magasin"]
CANDIDATS = {
    "simple": dict(num_leaves=31, min_child_samples=200),
    "moyen": dict(num_leaves=63, min_child_samples=100),
    "riche": dict(num_leaves=127, min_child_samples=100),
}


def moyenne(x):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)  # series pas encore lancees
        return np.nanmean(x, axis=0)


def variables(p, t):
    """Variables [horizon, series, variable] a l'origine t (dernier jour connu = t).

    Les ventes ne sont lues que dans p.ventes[:t + 1] : c'est la garantie anti-fuite.
    """
    connu = p.ventes[:t + 1]
    n = connu.shape[1]
    f28 = connu[-28:]
    fixes = {
        "moy7": moyenne(connu[-7:]), "moy28": moyenne(f28), "moy56": moyenne(connu[-56:]),
        "ecart28": np.sqrt(np.maximum(moyenne(f28 ** 2) - moyenne(f28) ** 2, 0)),
        "part_zero28": np.mean(f28 == 0, axis=0),
        "anciennete": np.minimum(np.sum(~np.isnan(connu[-730:]), axis=0), 730),
        "magasin": p.series.magasin_key.to_numpy(),
    }
    prix_recent = moyenne(p.prix[t - 83:t + 1])
    X = np.empty((c.HORIZON, n, len(VARIABLES)), np.float32)
    for h in range(1, c.HORIZON + 1):
        j = t + h
        retard = 7 * ((h - 1) // 7 + 1) - h          # meme jour de semaine le plus recent
        memes = [t - retard - 7 * k for k in range(8)]
        ligne = dict(
            fixes, horizon=h, jour_semaine=p.dates[j].dayofweek, mois=p.dates[j].month,
            evenement=p.evenement[j], snap=p.snap[j], prix=p.prix[j], prix_relatif=p.prix[j] / prix_recent,
            jour4=moyenne(connu[memes[:4]]), jour8=moyenne(connu[memes]),
            an_passe=moyenne(connu[j - 364 - 3:j - 364 + 4]))
        for k, nom in enumerate(VARIABLES):
            X[h - 1, :, k] = ligne[nom]
    return X


def series_actives(p, t):
    """Series commercialisees depuis au moins 28 jours a l'origine t."""
    return ~np.isnan(p.ventes[t - 27])


def naif(p, t):
    return np.stack([p.ventes[t - (7 * ((h - 1) // 7 + 1) - h)] for h in range(1, c.HORIZON + 1)])


def moyenne28(p, t):
    return np.repeat(moyenne(p.ventes[t - 27:t + 1])[None], c.HORIZON, 0)


def entrainer(p, coupure, reglages, arbres=250):
    """Apprend uniquement sur des cibles observees au plus tard au jour `coupure`."""
    rng = np.random.default_rng(c.GRAINE)
    Xs, ys = [], []
    for k in range(c.SEMAINES_APPRENTISSAGE):
        t = coupure - c.HORIZON - 7 * k
        X, y = variables(p, t), p.ventes[t + 1:t + 1 + c.HORIZON]
        garde = series_actives(p, t)[None] & (rng.random(y.shape) < 0.4)
        Xs.append(X[garde])
        ys.append(y[garde])
    X, y = np.concatenate(Xs), np.concatenate(ys)
    params = dict(objective="tweedie", tweedie_variance_power=1.2, learning_rate=0.06,
                  feature_fraction=0.8, bagging_fraction=0.8, bagging_freq=1, num_threads=3,
                  seed=c.GRAINE % 10_000, deterministic=True, force_row_wise=True, verbose=-1, **reglages)
    return lgb.train(params, lgb.Dataset(X, y, feature_name=VARIABLES), arbres)


def predire(modele, p, t):
    X = variables(p, t)
    return np.maximum(modele.predict(X.reshape(-1, X.shape[-1]), num_threads=3), 0).reshape(X.shape[:2])


def mesures(prev, reel):
    ok = ~np.isnan(reel) & ~np.isnan(prev)
    e = prev[ok] - reel[ok]
    return {"wape": float(np.abs(e).sum() / reel[ok].sum()), "biais": float(e.sum() / reel[ok].sum())}


def main():
    p = charger()
    print(f"  panneau : {p.ventes.shape}", flush=True)
    debut, val, test, fin = (p.indice(d) for d in
                             (c.DEBUT_CALIBRATION, c.DEBUT_VALIDATION, c.DEBUT_TEST, c.FIN_TEST))
    origines = np.arange(debut - 1, fin - 6, 7)
    reel = np.full((len(origines), c.HORIZON, p.ventes.shape[1]), np.nan, np.float32)
    for i, t in enumerate(origines):
        y = p.ventes[t + 1:t + 1 + c.HORIZON]
        reel[i, :len(y)] = y
    est_val = (origines >= val - 1) & (origines < test - 1)
    est_test = origines >= test - 1

    # 1. Choix des reglages sur la VALIDATION. Les cibles debordant sur le test sont ignorees.
    reel_val = reel[est_val].copy()
    for i, t in enumerate(origines[est_val]):
        reel_val[i, max(0, test - t - 1):] = np.nan
    essais, modeles = {}, {}
    for nom, r in CANDIDATS.items():
        modeles[nom] = entrainer(p, val - 1, r)
        prev = np.stack([predire(modeles[nom], p, t) for t in origines[est_val]])
        essais[nom] = mesures(prev, reel_val)
        print(f"  validation {nom:7s} {essais[nom]}", flush=True)
    choix = min(essais, key=lambda k: essais[k]["wape"])

    # 2. Previsions de toutes les origines avec le modele disponible a cette date
    coupures = [debut - 1, val - 1] + list(origines[est_test][::c.REENTRAINEMENT])
    cube = np.full((3, *reel.shape), np.nan, np.float32)
    for k, coupure in enumerate(coupures):
        m = modeles[choix] if coupure == val - 1 else entrainer(p, coupure, CANDIDATS[choix])
        suivante = coupures[k + 1] if k + 1 < len(coupures) else np.inf
        for i, t in enumerate(origines):
            if coupure <= t < suivante:
                cube[:, i] = naif(p, t), moyenne28(p, t), predire(m, p, t)
        print(f"  modele appris au {p.dates[coupure]:%Y-%m-%d}", flush=True)
    actif = np.stack([series_actives(p, t) for t in origines])
    cube[:, ~np.repeat(actif[:, None], c.HORIZON, 1)] = np.nan

    noms = ["Naïf saisonnier", "Moyenne 28 jours", "LightGBM"]
    bilan = {"reglages_retenus": choix, "essais_validation": essais,
             "validation": {n: mesures(cube[k][est_val], reel_val) for k, n in enumerate(noms)},
             "test": {n: mesures(cube[k][est_test], reel[est_test]) for k, n in enumerate(noms)},
             "importance": dict(zip(VARIABLES, (m.feature_importance("gain") /
                                                m.feature_importance("gain").sum()).round(4).tolist()))}
    (c.DONNEES / "bilan_prevision.json").write_text(json.dumps(bilan, indent=1, ensure_ascii=False), "utf-8")
    np.savez_compressed(c.DONNEES / "previsions.npz", cube=cube, origines=origines)
    print(json.dumps({k: bilan[k] for k in ("reglages_retenus", "validation", "test")}, indent=1, ensure_ascii=False))


def publier():
    """Charge les previsions de la periode de test dans raw.prevision."""
    cal = base.lire("SELECT date_key FROM mart.dim_date ORDER BY date_key").date_key.to_numpy()
    s = base.lire("SELECT magasin_key, produit_key FROM mart.dim_magasin CROSS JOIN mart.dim_produit "
                  "ORDER BY magasin_key, produit_key")
    z = np.load(c.DONNEES / "previsions.npz")
    cube, origines = z["cube"], z["origines"]
    test = int(np.searchsorted(cal, int(c.DEBUT_TEST.replace("-", ""))))
    fin = int(np.searchsorted(cal, int(c.FIN_TEST.replace("-", ""))))

    def lots():
        for i, t in enumerate(origines):
            if t < test - 1:
                continue
            m, h, k = np.nonzero(~np.isnan(cube[:, i]))
            garde = t + 1 + h <= fin
            m, h, k = m[garde], h[garde], k[garde]
            yield pd.DataFrame({
                "origine_key": cal[t], "date_key": cal[t + 1 + h],
                "magasin_key": s.magasin_key.to_numpy()[k], "produit_key": s.produit_key.to_numpy()[k],
                "modele_key": m + 1, "horizon": h + 1, "prevision": cube[m, i, h, k].round(3)})
    base.remplacer_table("prevision", {
        "origine_key": "int", "date_key": "int", "magasin_key": "int", "produit_key": "int",
        "modele_key": "int", "horizon": "tinyint", "prevision": "real"}, lots())


if __name__ == "__main__":
    publier() if "publier" in sys.argv else main()
