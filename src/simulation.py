"""Etape 4 : simule les stocks et compare la regle de reference a la politique proposee.

Chronologie : la commande part le dimanche soir (origine t) et arrive a l'ouverture du jour
t + delai. La commande suivante arrive au plus tot a l'ouverture de t + 7 + delai : la commande
du jour doit donc couvrir les jours t+1 a t+6+delai, soit 6 + delai jours.
"""
import json

import numpy as np
import pandas as pd

from . import base, config as c
from .panneau import charger

ALPHAS = np.round(np.concatenate([np.arange(.50, .95, .025), np.arange(.95, .996, .005)]), 3)
COUVERTURES = np.array([8, 9, 10, 11, 12, 13, 14, 15, 16, 18, 20, 22, 25, 28])


def simuler(demande, initial, cibles, lots, delais):
    """demande [jours, series] ; cibles, lots, delais [semaines, series]. Renvoie les flux."""
    T, n = demande.shape
    arrivees = np.zeros((T + 40, n), np.int64)
    f = {k: np.zeros((T, n), np.int32) for k in
         ("ouverture", "reception", "servi", "perdu", "cloture", "en_commande")}
    quantites = np.zeros(cibles.shape, np.int64)
    positions = np.zeros((2, *cibles.shape), np.int64)
    stock, attente, col = initial.astype(np.int64).copy(), np.zeros(n, np.int64), np.arange(n)
    for j in range(T):
        if j % 7 == 0 and j // 7 < len(cibles):       # dimanche soir, avant le jour j
            w = j // 7
            positions[0, w], positions[1, w] = stock, attente
            besoin = np.maximum(cibles[w] - stock - attente, 0)
            quantites[w] = np.ceil(np.round(besoin / lots[w], 6)).astype(np.int64) * lots[w]
            np.add.at(arrivees, (j - 1 + delais[w], col), quantites[w])
            attente = attente + quantites[w]
        f["ouverture"][j] = stock
        f["reception"][j] = arrivees[j]
        attente = attente - arrivees[j]
        dispo = stock + arrivees[j]
        servi = np.minimum(dispo, demande[j])
        stock = dispo - servi
        f["servi"][j], f["perdu"][j] = servi, demande[j] - servi
        f["cloture"][j], f["en_commande"][j] = stock, attente
    f["quantites"], f["positions"] = quantites, positions
    return f


def cible_securite(cumul, reel_cumul, w, classes, alphas, passe=26, poids=8):
    """Demande prevue et stock de securite a la semaine w, pour chaque niveau alpha.

    cumul et reel_cumul [origines, series] portent sur la periode a couvrir. L'appelant garantit
    que reel_cumul vaut NaN lorsque la periode n'est pas entierement observee a l'origine w.
    """
    e = (reel_cumul - cumul)[max(0, w - passe):w]
    ok = ~np.isnan(e)
    e0 = np.where(ok, e, 0)
    F = cumul[w]
    prevu = np.where(ok, cumul[max(0, w - passe):w], 0)
    phi = (e0 ** 2).sum() / prevu.sum()               # dispersion commune (variance / moyenne)
    # Variance propre a la serie, ramenee vers la dispersion commune quand l'historique est court
    var = ((e0 ** 2).sum(0) + poids * phi * np.maximum(F, .1)) / (ok.sum(0) + poids)
    ecart = np.sqrt(var)
    securite = np.zeros((len(alphas), len(F)))
    for k in np.unique(classes):                      # quantiles empiriques, sans loi normale
        z = (e / ecart)[:, classes == k]
        q = np.quantile(z[~np.isnan(z)], alphas)
        securite[:, classes == k] = np.maximum(q, 0)[:, None] * ecart[classes == k]
    return F, securite


class Etude:
    """Prepare toutes les entrees d'une periode, puis simule n'importe quelle politique."""

    def __init__(self, p, param, debut, fin, plus_delai=0, facteur_retard=1.0):
        z = np.load(c.DONNEES / "previsions.npz")
        self.cube, self.origines = z["cube"], z["origines"]
        self.d0, self.T = p.indice(debut), p.indice(fin) - p.indice(debut) + 1
        self.w0 = int(np.searchsorted(self.origines, self.d0 - 1))
        self.W = self.T // 7
        assert self.T % 7 == 0 and self.origines[self.w0] == self.d0 - 1
        self.actif = ~np.isnan(p.ventes[self.d0 - 28])
        a = self.actif
        self.dates = p.dates[self.d0:self.d0 + self.T]
        self.ventes = p.ventes[:, a]
        self.demande = self.ventes[self.d0:self.d0 + self.T].astype(np.int64)
        self.prix = p.prix[self.d0:self.d0 + self.T][:, a].astype(float)
        self.series = p.series[a].reset_index(drop=True)
        self.cube = self.cube[:, :, :, a]
        # Parametres en vigueur a la date de commande (lecture de la SCD type 2)
        self.delai = np.zeros((self.W, a.sum()), int)
        self.lot, self.fourn = self.delai.copy(), self.delai.copy()
        rang = {k: i for i, k in enumerate(zip(self.series.magasin_key, self.series.produit_key))}
        for w in range(self.W):
            jour = p.dates[self.d0 - 1 + 7 * w].date()
            v = param[(param.valide_du <= jour) & (param.valide_au >= jour)]
            i = [rang.get(k, -1) for k in zip(v.magasin_key, v.produit_key)]
            i = np.array(i)
            g = i >= 0
            self.delai[w, i[g]] = v.delai_jours.to_numpy()[g]
            self.lot[w, i[g]] = v.lot.to_numpy()[g]
            self.fourn[w, i[g]] = v.fournisseur_key.to_numpy()[g]
        self.delai += plus_delai
        # Un camion en retard l'est pour tous les produits du meme fournisseur et du meme magasin
        rng = np.random.default_rng(c.GRAINE + self.d0)
        u, duree = rng.random((self.W, 5, 4)), rng.integers(1, 4, (self.W, 5, 4))
        proba = np.array([0] + [c.FOURNISSEURS[k][2] for k in (1, 2, 3, 4)]) * facteur_retard
        retard = np.where(u < proba[None, :, None], duree, 0)
        sem = np.arange(self.W)[:, None]
        self.delai_reel = self.delai + retard[sem, self.fourn, self.series.magasin_key.to_numpy()[None]]
        # En double precision : en float32, 14 x (12/28) depasse 6 et declenche un lot de trop
        self.moy28 = np.stack([self.ventes[self.d0 + 7 * w - 28:self.d0 + 7 * w].astype(float).mean(0)
                               for w in range(self.W)])
        self.initial = np.ceil(np.round(c.COUVERTURE_REFERENCE * self.moy28[0], 6))
        m = self.moy28[0]
        self.classes = np.digitize(m, np.quantile(m, [1 / 3, 2 / 3]))

    def cibles_reference(self, couverture):
        return couverture * self.moy28

    def cibles_proposees(self, modele, alphas):
        """Stock cible [alphas, semaines, series], avec le detail prevision et securite."""
        n = len(self.series)
        S = np.zeros((len(alphas), self.W, n))
        F, SS = np.zeros((self.W, n)), np.zeros((len(alphas), self.W, n))
        serie = np.arange(n)
        cum = np.cumsum(self.cube[modele], axis=1)
        for w in range(self.W):
            g, P = self.w0 + w, 6 + self.delai[w]
            cumul = cum[:g + 1, P - 1, serie]
            reel = np.full_like(cumul, np.nan)
            maintenant = self.origines[g]
            for i, o in enumerate(self.origines[:g]):
                fini = o + P <= maintenant            # periode entierement observee
                bloc = np.cumsum(self.ventes[o + 1:o + 1 + c.HORIZON], axis=0)
                lignes = np.minimum(P - 1, len(bloc) - 1)
                reel[i] = np.where(fini, bloc[lignes, serie], np.nan)
            F[w], SS[:, w] = cible_securite(cumul, reel, g, self.classes, alphas)
            S[:, w] = F[w] + SS[:, w]
        return S, F, SS

    def jouer(self, cibles):
        return simuler(self.demande, self.initial, cibles, self.lot, self.delai_reel)

    def bilan(self, f):
        cout = self.prix * c.TAUX_COUT
        return {
            "taux_service": f["servi"].sum() / self.demande.sum(),
            "taux_rupture": (f["perdu"] > 0).sum() / (self.demande > 0).sum(),
            "ca_perdu": (f["perdu"] * self.prix).sum(),
            "ca_total": (self.demande * self.prix).sum(),
            "stock_moyen": (f["cloture"] * cout).sum(1).mean(),
            "unites_perdues": int(f["perdu"].sum()),
            "commandes": int((f["quantites"] > 0).sum())}

    def courbes(self, modeles=(("Politique proposée", 2), ("Même formule, moyenne 28 jours", 1))):
        lignes = [dict(politique="Règle de référence", parametre=float(k),
                       **self.bilan(self.jouer(self.cibles_reference(k)))) for k in COUVERTURES]
        for nom, m in modeles:
            S, _, _ = self.cibles_proposees(m, ALPHAS)
            lignes += [dict(politique=nom, parametre=float(a), **self.bilan(self.jouer(S[i])))
                       for i, a in enumerate(ALPHAS)]
        return pd.DataFrame(lignes)


def a_stock_egal(courbe, politique, stock, colonne):
    d = courbe[courbe.politique == politique].sort_values("stock_moyen")
    if not d.stock_moyen.iloc[0] <= stock <= d.stock_moyen.iloc[-1]:
        return None                                   # pas d'extrapolation
    return float(np.interp(stock, d.stock_moyen, d[colonne]))


def intervalle(et, f_ref, f_prop, tirages=2000):
    """IC a 95 % de la variation de CA perdu, par reechantillonnage des produits."""
    g = pd.DataFrame({"p": et.series.produit_key, "r": (f_ref["perdu"] * et.prix).sum(0),
                      "q": (f_prop["perdu"] * et.prix).sum(0)}).groupby("p").sum().to_numpy()
    i = np.random.default_rng(c.GRAINE).integers(0, len(g), (tirages, len(g)))
    s = g[i].sum(1)
    return np.quantile(s[:, 1] / s[:, 0] - 1, [.025, .975]).round(4).tolist()


def publier(et, flux, detail):
    cle = et.dates.strftime("%Y%m%d").astype(int).to_numpy()
    mag, prod = (et.series[k].to_numpy() for k in ("magasin_key", "produit_key"))
    n = len(mag)

    def stock():
        for sc, f in flux.items():
            for a in range(0, et.T, 91):
                b = min(a + 91, et.T)
                yield pd.DataFrame({
                    "date_key": np.repeat(cle[a:b], n), "magasin_key": np.tile(mag, b - a),
                    "produit_key": np.tile(prod, b - a), "scenario_key": sc,
                    "demande": et.demande[a:b].ravel(),
                    **{k: f[k][a:b].ravel() for k in
                       ("ouverture", "reception", "servi", "perdu", "cloture", "en_commande")}})
    e = "int"
    base.remplacer_table("sim_stock", dict.fromkeys(
        ["date_key", "magasin_key", "produit_key", "scenario_key", "ouverture", "reception",
         "demande", "servi", "perdu", "cloture", "en_commande"], e), stock())

    veille = et.dates[0] - pd.Timedelta(days=1)
    envoi = [veille + pd.Timedelta(days=7 * w) for w in range(et.W)]
    envoi_key = np.array([int(d.strftime("%Y%m%d")) for d in envoi])

    def commandes():
        for sc, f in flux.items():
            w, i = np.nonzero(f["quantites"])
            depart = pd.DatetimeIndex(envoi)[w]
            yield pd.DataFrame({
                "scenario_key": sc, "date_commande_key": envoi_key[w], "magasin_key": mag[i],
                "produit_key": prod[i], "quantite": f["quantites"][w, i],
                "date_prevue": (depart + pd.to_timedelta(et.delai[w, i], "D")).strftime("%Y-%m-%d"),
                "date_reelle": (depart + pd.to_timedelta(et.delai_reel[w, i], "D")).strftime("%Y-%m-%d")})
    base.remplacer_table("sim_commande", {
        "scenario_key": e, "date_commande_key": e, "magasin_key": e, "produit_key": e,
        "quantite": e, "date_prevue": "date", "date_reelle": "date"}, commandes())

    F, SS = detail
    dispo, attente = flux[2]["positions"]
    prix = et.prix[::7]
    menace = np.maximum(F - dispo - attente, 0) * prix * (1 - c.TAUX_COUT)
    base.remplacer_table("recommandation", {
        "date_commande_key": e, "magasin_key": e, "produit_key": e, "stock_disponible": e,
        "en_commande": e, "demande_prevue": "decimal(10,2)", "stock_securite": "decimal(10,2)",
        "quantite_recommandee": e, "marge_menacee": "decimal(12,2)"}, pd.DataFrame({
            "date_commande_key": np.repeat(envoi_key, n), "magasin_key": np.tile(mag, et.W),
            "produit_key": np.tile(prod, et.W), "stock_disponible": dispo.ravel(),
            "en_commande": attente.ravel(), "demande_prevue": F.ravel().round(2),
            "stock_securite": SS.ravel().round(2),
            "quantite_recommandee": flux[2]["quantites"].ravel(), "marge_menacee": menace.ravel().round(2)}))


def main():
    p = charger()
    param = base.lire("SELECT * FROM mart.dim_param_appro")
    avant_test = p.dates[p.indice(c.DEBUT_TEST) - 1]

    # 1. VALIDATION : choisir alpha pour avoir le meme stock moyen que la regle de reference
    ev = Etude(p, param, c.DEBUT_VALIDATION, avant_test)
    cv = ev.courbes()
    stock_ref = cv[(cv.politique == "Règle de référence") & (cv.parametre == c.COUVERTURE_REFERENCE)].stock_moyen.iloc[0]
    d = cv[cv.politique == "Politique proposée"]
    alpha = float(d.loc[(d.stock_moyen - stock_ref).abs().idxmin(), "parametre"])
    print(f"  validation : alpha retenu = {alpha}", flush=True)

    # 2. TEST : alpha est fige
    et = Etude(p, param, c.DEBUT_TEST, c.FIN_TEST)
    S, F, SS = et.cibles_proposees(2, np.array([alpha]))
    f1, f2 = et.jouer(et.cibles_reference(c.COUVERTURE_REFERENCE)), et.jouer(S[0])
    ct = et.courbes()
    b1, b2 = et.bilan(f1), et.bilan(f2)
    egal = {n: a_stock_egal(ct, n, b1["stock_moyen"], "ca_perdu") for n in ct.politique.unique()}

    # 3. SENSIBILITE : le resultat tient-il si les hypotheses simulees changent ?
    sens = {}
    for nom, kw in {"Hypothèses de base": {}, "Délais + 2 jours": dict(plus_delai=2),
                    "Retards deux fois plus fréquents": dict(facteur_retard=2.0)}.items():
        x = et if not kw else Etude(p, param, c.DEBUT_TEST, c.FIN_TEST, **kw)
        Sx = S if not kw else x.cibles_proposees(2, np.array([alpha]))[0]
        r, q = x.bilan(x.jouer(x.cibles_reference(c.COUVERTURE_REFERENCE))), x.bilan(x.jouer(Sx[0]))
        # Comparaison equitable : la reference est evaluee au stock moyen de la politique proposee
        cr = x.courbes(modeles=())
        r_egal = a_stock_egal(cr, "Règle de référence", q["stock_moyen"], "ca_perdu")
        sens[nom] = {"reference": r, "proposee": q, "ca_perdu_reference_meme_stock": r_egal,
                     "variation_meme_stock": q["ca_perdu"] / r_egal - 1}

    bilan = {"alpha": alpha, "series": len(et.series), "reference": b1, "proposee": b2,
             "ic95_ca_perdu": intervalle(et, f1, f2), "ca_perdu_a_stock_egal": egal, "sensibilite": sens}
    (c.DONNEES / "bilan_simulation.json").write_text(
        json.dumps(bilan, indent=1, ensure_ascii=False, default=float), "utf-8")
    print(json.dumps(bilan, indent=1, ensure_ascii=False, default=float), flush=True)

    publier(et, {1: f1, 2: f2}, (F, SS[0]))
    courbe = pd.concat([cv.assign(periode="Validation"), ct.assign(periode="Test")])
    base.remplacer_table("sim_courbe", {
        "periode": "varchar(12)", "politique": "varchar(60)", "parametre": "float",
        "taux_service": "float", "stock_moyen": "float", "ca_perdu": "float"}, courbe)


if __name__ == "__main__":
    main()
