# StockPilot : pilotage des stocks et prévention des ruptures

Chaque semaine, quels produits commander, en quelle quantité, pour quel magasin, et par lesquels commencer ?

StockPilot répond à cette question avec un entrepôt SQL Server, des transformations dbt, une prévision LightGBM, un simulateur de stock et un rapport Power BI.

## Résultat

Simulation sur 52 semaines (25 mai 2015 au 22 mai 2016), 3 magasins, 2 462 couples produit-magasin :

| | Règle de référence | Politique proposée | Écart |
|---|---|---|---|
| Chiffre d'affaires perdu | 186 508 $ | 127 922 $ | **−31 %** |
| Stock moyen (au coût d'achat) | 101 215 $ | 96 265 $ | **−5 %** |
| Taux de service | 95,6 % | 96,9 % | +1,3 point |

Intervalle de confiance à 95 % sur la baisse du chiffre d'affaires perdu : 24 % à 38 % (rééchantillonnage des produits).

![Ventes perdues selon le stock moyen](docs/figures/courbe_service_stock.png)

**Ce qui est réel et ce qui est simulé.** Les ventes, les prix et le calendrier viennent du jeu public M5 (Walmart, États-Unis). Les stocks, commandes, fournisseurs, délais et retards sont **simulés**, et le coût d'achat est une hypothèse (75 % du prix). Ces gains ne sont donc pas des gains obtenus chez Walmart.

## Architecture

```mermaid
flowchart LR
    A[Fichiers M5] --> B[Ingestion Python]
    B --> C[(raw)]
    C --> D[dbt : staging puis mart]
    D --> F[Prévision LightGBM]
    F --> G[Simulateur de stock]
    F --> C
    G --> C
    D --> I[Power BI]
```

## Lancer le projet

Prérequis : Windows, Python 3.12, SQL Server (Express suffit), pilote ODBC 18 et utilitaire `bcp`.

1. Créer l'environnement :

```powershell
python -m venv $HOME\.venvs\stockpilot
```

```powershell
& $HOME\.venvs\stockpilot\Scripts\python -m pip install -r requirements.txt
```

2. Télécharger le jeu M5 (48 Mo) et l'enregistrer sous `data/m5.zip` : [copie Zenodo](https://zenodo.org/records/12636070) ou [Kaggle](https://www.kaggle.com/competitions/m5-forecasting-accuracy/data). Lire les conditions d'utilisation de la source choisie.

3. Lancer le pipeline :

```powershell
& $HOME\.venvs\stockpilot\Scripts\python run_pipeline.py
```

4. Ouvrir `powerbi/StockPilot.pbip` dans Power BI Desktop, puis cliquer sur « Actualiser maintenant ».

Pour une autre instance SQL Server, définir `STOCKPILOT_SERVEUR` et changer le paramètre `Serveur` dans Power BI.

## Tests

- 8 tests unitaires Python : exemple calculé à la main, conservation du stock, absence de fuite de données futures.
- 36 tests dbt sur les données : totaux, clés, relations, équations de stock, historique sans chevauchement.

```powershell
& $HOME\.venvs\stockpilot\Scripts\python -m pytest -q
```

## Contenu

| Dossier | Rôle |
|---|---|
| `src/` | Ingestion, prévision, simulation |
| `dbt/` | Modèles SQL et tests de données |
| `powerbi/` | Modèle, mesures DAX, rôles et pages, au format texte PBIP |
| `tests/` | Tests unitaires |
| `docs/` | [Documentation technique](docs/DOCUMENTATION.md) et rapport complet |

## Limites principales

- Les ventes observées remplacent la demande : une rupture passée chez Walmart est invisible.
- La péremption n'est pas modélisée, alors qu'il s'agit de produits alimentaires.
- Les paramètres fournisseurs sont inventés ; le rapport teste leur influence.
- Le projet tourne en local avec un script d'orchestration, sans Airflow.
