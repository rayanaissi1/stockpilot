"""Lance le pipeline complet, rapport compris. Une etape en echec arrete tout.

  python run_pipeline.py                      tout, sauf le reentrainement si les previsions existent
  python run_pipeline.py --reentrainer        refait aussi les previsions (environ 5 minutes)
  python run_pipeline.py --reconstruire       recree fait_ventes au lieu d'ajouter les nouvelles dates
  python run_pipeline.py --depuis simulation  reprend a une etape
"""
import argparse
import os
import subprocess
import sys
import time
from pathlib import Path

RACINE = Path(__file__).resolve().parent
DBT = [str(Path(sys.executable).parent / "dbt"), "build", "--project-dir", "dbt", "--profiles-dir", "dbt"]
SOCLE = ["dim_date", "dim_produit", "dim_magasin", "dim_fournisseur", "dim_param_appro",
         "dim_scenario", "dim_modele", "fait_ventes"]


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--reentrainer", action="store_true")
    a.add_argument("--reconstruire", action="store_true")
    a.add_argument("--depuis", default="ingestion")
    o = a.parse_args()
    py = [sys.executable, "-m"]
    socle = DBT + ["--select", "staging", *SOCLE, "--indirect-selection", "cautious"]
    etapes = [
        ("ingestion", py + ["src.ingestion"]),
        ("socle", socle + (["--full-refresh"] if o.reconstruire else [])),
        ("prevision", py + ["src.prevision"]),
        ("publication", py + ["src.prevision", "publier"]),
        ("simulation", py + ["src.simulation"]),
        ("entrepot", DBT),       # tous les modeles et TOUS les tests
        ("rapport", py + ["src.rapport"]),
    ]
    noms = [n for n, _ in etapes]
    if o.depuis not in noms:
        a.error(f"etape inconnue ; choisir parmi {noms}")
    env = dict(os.environ, PYTHONUTF8="1")
    for nom, commande in etapes[noms.index(o.depuis):]:
        if nom == "prevision" and not o.reentrainer and (RACINE / "data/previsions.npz").exists():
            print("== prevision : fichier existant reutilise (--reentrainer pour refaire)", flush=True)
            continue
        print(f"== {nom}", flush=True)
        debut = time.time()
        if subprocess.run(commande, cwd=RACINE, env=env).returncode:
            sys.exit(f"ECHEC a l'etape {nom}. Corriger, puis relancer avec --depuis {nom}")
        print(f"== {nom} termine en {time.time() - debut:.0f} s", flush=True)


if __name__ == "__main__":
    main()
