import numpy as np
import pandas as pd

from src.prevision import variables
from src.panneau import Panneau
from src.simulation import a_stock_egal, cible_securite, simuler


def un(x):
    return np.array(x).reshape(-1, 1)


def test_exemple_calcule_a_la_main():
    # Stock 5, demande 2/jour, cible 14, lot 6, delai 2 jours.
    # Commande : 14 - 5 = 9 -> 12 (lot de 6), recue a l'ouverture du 2e jour.
    f = simuler(np.full((7, 1), 2), np.array([5]), un([14]), un([6]), un([2]))
    assert f["quantites"][0, 0] == 12
    assert f["reception"].ravel().tolist() == [0, 12, 0, 0, 0, 0, 0]
    assert f["cloture"].ravel().tolist() == [3, 13, 11, 9, 7, 5, 3]
    assert f["perdu"].sum() == 0


def test_vente_perdue_non_reportee():
    f = simuler(un([3, 3, 3]), np.array([4]), un([0]), un([1]), un([2]))
    assert f["servi"].ravel().tolist() == [3, 1, 0]
    assert f["perdu"].ravel().tolist() == [0, 2, 3]


def test_encours_evite_double_commande():
    # La 1re commande n'est pas arrivee quand on passe la 2e : elle doit compter.
    f = simuler(np.zeros((14, 1), int), np.array([0]), un([10, 10]), un([1, 1]), un([12, 2]))
    assert f["quantites"].ravel().tolist() == [10, 0]


def test_conservation_aleatoire():
    r = np.random.default_rng(0)
    d = r.poisson(3, (70, 50))
    ini = r.integers(0, 40, 50)
    f = simuler(d, ini, r.uniform(0, 60, (10, 50)), r.choice([1, 6, 12], (10, 50)), r.integers(2, 9, (10, 50)))
    assert (f["cloture"] == f["ouverture"] + f["reception"] - f["servi"]).all()
    assert (f["ouverture"][1:] == f["cloture"][:-1]).all()
    assert (f["servi"] + f["perdu"] == d).all() and (f["cloture"] >= 0).all()
    assert (f["reception"].sum(0) + f["en_commande"][-1] == f["quantites"].sum(0)).all()


def test_securite_croit_avec_le_niveau_de_service():
    r = np.random.default_rng(1)
    prevu = np.full((20, 90), 10.0)
    _, s = cible_securite(prevu, r.poisson(10, prevu.shape).astype(float), 19, np.zeros(90), np.array([.5, .9, .99]))
    assert (np.diff(s, axis=0) > 0).all()
    assert 3 < s[1].mean() < 5.5          # Poisson(10) : quantile 90 % = 14, soit +4


def test_aucune_extrapolation_de_la_courbe():
    k = pd.DataFrame({"politique": "a", "stock_moyen": [10., 20.], "ca_perdu": [4., 2.]})
    assert a_stock_egal(k, "a", 15, "ca_perdu") == 3
    assert a_stock_egal(k, "a", 25, "ca_perdu") is None


def test_modifier_le_futur_ne_change_pas_les_variables():
    r = np.random.default_rng(2)
    T, n, t = 800, 4, 700
    v = r.poisson(3, (T, n)).astype(np.float32)
    dates = pd.date_range("2013-01-01", periods=T + 20)
    serie = pd.DataFrame({"magasin_key": [1, 1, 2, 2], "produit_key": [1, 2, 1, 2]})
    p = Panneau(dates, T, v, np.ones((T + 20, n), np.float32), np.zeros((T + 20, n)), np.zeros(T + 20), serie)
    avant = variables(p, t).copy()
    p.ventes[t + 1:] = 999
    np.testing.assert_array_equal(avant, variables(p, t))
    p.ventes[t] = 999                     # le present, lui, doit compter
    assert not np.array_equal(avant, variables(p, t))


def test_arrondi_float32_ne_commande_pas_un_lot_de_trop():
    # 14 jours x 12/28 = 6 unites exactement, soit un lot de 6 et non deux.
    cible = 14 * np.full((1, 1), 12 / 28, np.float32)
    f = simuler(np.zeros((7, 1), int), np.array([0]), cible, un([6]), un([2]))
    assert f["quantites"][0, 0] == 6
