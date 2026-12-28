"""Parametres du projet. Toute hypothese chiffree est ici, et nulle part ailleurs."""
import os
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
DONNEES = RACINE / "data"
ZIP_M5 = DONNEES / "m5.zip"

SERVEUR = os.environ.get("STOCKPILOT_SERVEUR", r".\SQLEXPRESS")
BASE = os.environ.get("STOCKPILOT_BASE", "StockPilot")

# Perimetre
MAGASINS = ["CA_1", "TX_1", "WI_1"]
DEPARTEMENT = "FOODS_3"

# Decoupage temporel. Une "origine" est un dimanche soir : tout ce qui precede est connu.
DEBUT_CALIBRATION = "2014-12-08"
DEBUT_VALIDATION = "2015-03-02"
DEBUT_TEST = "2015-05-25"
FIN_TEST = "2016-05-22"
HORIZON = 14            # jours prevus a chaque origine
SEMAINES_APPRENTISSAGE = 60
REENTRAINEMENT = 13     # semaines entre deux reentrainements pendant le test

# Hypotheses de gestion (simulees)
CYCLE = 7               # une commande par semaine
TAUX_COUT = 0.75        # cout d'achat = 75 % du prix de vente
COUVERTURE_REFERENCE = 14   # regle de reference : 14 jours de ventes moyennes
GRAINE = 20261228

# fournisseur : (nom, delai initial, probabilite de retard d'une livraison)
FOURNISSEURS = {
    1: ("Fournisseur Atlas", 2, 0.05),
    2: ("Fournisseur Rif", 3, 0.10),
    3: ("Fournisseur Souss", 4, 0.15),
    4: ("Fournisseur Oriental", 5, 0.25),
}
# Changement de delai en cours d'annee : il justifie l'historisation SCD type 2
CHANGEMENT_DELAI = {"fournisseur_id": 3, "date_effet": "2015-11-02", "delai": 6}
