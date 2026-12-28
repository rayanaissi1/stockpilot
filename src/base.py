"""Acces a SQL Server : connexion, execution, chargement en masse."""
import subprocess
import tempfile
from pathlib import Path

import pandas as pd
import pyarrow as pa
import pyarrow.csv as pacsv
import pyodbc

from . import config as c


def connexion(base=None, autocommit=True):
    return pyodbc.connect(
        "DRIVER={ODBC Driver 18 for SQL Server};"
        f"SERVER={c.SERVEUR};DATABASE={base or c.BASE};"
        "Trusted_Connection=yes;TrustServerCertificate=yes",
        autocommit=autocommit,
    )


def executer(sql, base=None):
    with connexion(base) as cn:
        cn.execute(sql)


def lire(sql):
    with connexion() as cn:
        cur = cn.execute(sql)
        noms = [d[0] for d in cur.description]
        return pd.DataFrame.from_records(cur.fetchall(), columns=noms)


def preparer_base():
    executer(f"IF DB_ID('{c.BASE}') IS NULL CREATE DATABASE [{c.BASE}]", base="master")
    # Journal de transactions reduit : les donnees sont entierement reconstructibles
    executer(f"ALTER DATABASE [{c.BASE}] SET RECOVERY SIMPLE", base="master")
    executer("IF SCHEMA_ID('raw') IS NULL EXEC('CREATE SCHEMA raw')")


def remplacer_table(nom, colonnes, morceaux):
    """Recree raw.<nom> puis charge les DataFrames avec bcp. Relancer donne le meme resultat."""
    ddl = ", ".join(f"[{k}] {t}" for k, t in colonnes.items())
    executer(f"DROP TABLE IF EXISTS raw.[{nom}]; CREATE TABLE raw.[{nom}] ({ddl})")
    if isinstance(morceaux, pd.DataFrame):
        morceaux = [morceaux]
    attendu = 0
    with tempfile.TemporaryDirectory() as dossier:
        fichier = Path(dossier) / "lot.txt"
        for df in morceaux:
            pacsv.write_csv(
                pa.Table.from_pandas(df[list(colonnes)], preserve_index=False), fichier,
                pacsv.WriteOptions(include_header=False, delimiter="|", quoting_style="none"))
            r = subprocess.run(
                ["bcp", f"{c.BASE}.raw.{nom}", "in", str(fichier), "-S", c.SERVEUR, "-T",
                 "-c", "-C", "65001", "-t", "|", "-r", "0x0a", "-b", "200000", "-h", "TABLOCK"],
                capture_output=True, text=True, errors="replace")
            if r.returncode:
                raise RuntimeError(f"bcp {nom} : {r.stdout[-800:]} {r.stderr[-800:]}")
            attendu += len(df)
    charge = int(lire(f"SELECT COUNT_BIG(*) n FROM raw.[{nom}]").n[0])
    if charge != attendu:
        raise RuntimeError(f"raw.{nom} : {charge} lignes chargees pour {attendu} attendues")
    print(f"  raw.{nom} : {charge:,} lignes")
