# Documentation technique de StockPilot

Ce document sert à lancer, modifier et dépanner le projet. Pour comprendre la démarche et les résultats, lire `Rapport_StockPilot.docx`.

## 1. Déroulement du pipeline

`run_pipeline.py` enchaîne sept étapes et s'arrête à la première erreur.

| Étape | Commande interne | Lit | Écrit |
|---|---|---|---|
| `ingestion` | `src.ingestion` | `data/m5.zip` | `raw.m5_*`, `raw.param_appro`, `raw.fournisseur` |
| `socle` | `dbt build` (partiel) | `raw` | vues `staging`, dimensions, `mart.fait_ventes` |
| `prevision` | `src.prevision` | `mart` | `data/previsions.npz`, `data/bilan_prevision.json` |
| `publication` | `src.prevision publier` | `previsions.npz` | `raw.prevision` |
| `simulation` | `src.simulation` | `mart`, `previsions.npz` | `raw.sim_*`, `raw.recommandation`, `data/bilan_simulation.json` |
| `entrepot` | `dbt build` (complet) | `raw` | tout `mart`, puis les 36 tests |
| `rapport` | `src.rapport` | `mart`, fichiers `bilan_*.json` | `docs/figures`, `docs/Rapport_StockPilot.docx` |

| Option | Quand l'utiliser |
|---|---|
| `--reentrainer` | Après une modification des variables ou des réglages du modèle |
| `--reconstruire` | Après un changement de périmètre (magasins, département) ou une correction de l'historique |
| `--depuis simulation` | Pour reprendre à une étape donnée |

**Attention :** sans `--reentrainer`, les prévisions existantes sont réutilisées. Si vous changez le périmètre ou les dates, utilisez `--reconstruire --reentrainer`.

## 2. Fichiers Python

| Fichier | Contenu |
|---|---|
| `src/config.py` | Toutes les hypothèses : périmètre, dates, coût, fournisseurs, graine aléatoire |
| `src/base.py` | Connexion SQL Server et chargement en masse avec `bcp`, avec contrôle du nombre de lignes |
| `src/ingestion.py` | Lecture de M5 et génération des paramètres fournisseurs |
| `src/panneau.py` | Lecture de l'entrepôt sous forme de matrices jours × séries |
| `src/prevision.py` | Variables, entraînement, choix du modèle, évaluation |
| `src/simulation.py` | Simulateur, stock de sécurité, comparaison, sensibilité |
| `src/rapport.py` | Figures et rapport Word, à partir des fichiers de résultats |

## 3. Modèle de données

### Dimensions

| Table | Clé | Remarque |
|---|---|---|
| `dim_date` | `date_key` (AAAAMMJJ) | `debut_semaine` est toujours un lundi |
| `dim_produit` | `produit_key` | 823 produits |
| `dim_magasin` | `magasin_key` | 3 magasins |
| `dim_fournisseur` | `fournisseur_key` | 4 fournisseurs simulés |
| `dim_param_appro` | `param_key` | SCD type 2 : `valide_du`, `valide_au`, `est_courant` |
| `dim_scenario` | `scenario_key` | 1 = référence, 2 = proposée |
| `dim_modele` | `modele_key` | 1 = naïf, 2 = moyenne 28 jours, 3 = LightGBM |

### Faits

| Table | Une ligne représente | Lignes |
|---|---|---|
| `fait_ventes` | Date × magasin × produit commercialisé | 3 761 432 |
| `fait_stock` | Date × magasin × produit × scénario | 1 792 336 |
| `fait_commande` | Commande × scénario | 164 413 |
| `fait_prevision` | Origine × date cible × magasin × produit × modèle | 5 333 853 |
| `fait_recommandation` | Semaine × magasin × produit | 128 024 |

Tables annexes : `agg_precision_semaine` (allège Power BI), `courbe_service_stock`, `securite_utilisateur` (RLS).

### Règles à respecter

- **Ne jamais sommer `cloture` ou `valeur_stock` sur plusieurs dates.** Prendre la moyenne ou la dernière valeur.
- **Toujours filtrer un scénario.** Les mesures DAX affichent la politique proposée si rien n'est choisi.
- **`fait_ventes` ne contient pas les jours avant le lancement d'un produit.** Une ligne à zéro signifie donc « en vente, mais non vendu ».

### Pourquoi pas de snapshot dbt ?

Un snapshot dbt enregistre les changements au fil des exécutions. Ici, la source fournit déjà les dates d'effet : l'historique est calculé avec `LEAD()`. Il peut être reconstruit à tout moment, à l'identique.

## 4. Tests

### Tests dbt (36)

| Test | Ce qu'il garantit |
|---|---|
| `ventes_total_source` | L'entrepôt contient exactement les unités des fichiers M5 |
| `ventes_grain_unique`, `stock_grain_unique` | Aucun doublon |
| `param_sans_chevauchement`, `param_un_seul_courant` | Historique SCD 2 cohérent |
| `stock_equations` | Clôture = ouverture + réception − servi ; demande = servi + perdu |
| `stock_continuite` | L'ouverture est la clôture de la veille |
| `stock_demande_egale_ventes` | La demande simulée est bien la vente réelle |
| `stock_aucune_ligne_perdue` | Les jointures ne perdent aucune ligne |
| `scenarios_comparables` | Même demande et même stock initial pour les deux politiques |
| `prevision_sans_futur` | Toute prévision porte sur une date postérieure à son origine |
| 25 tests génériques | Clés uniques, valeurs non nulles, relations valides |

### Tests Python (8)

Ils couvrent le simulateur (exemple calculé à la main, vente perdue, commande en cours, conservation, arrondi), le stock de sécurité, l'absence d'extrapolation et l'absence de fuite de données futures.

La CI GitHub Actions exécute uniquement les tests Python : les tests dbt demandent SQL Server et les données.

## 5. Power BI

Le rapport Word est régénéré à chaque exécution : ne le modifiez pas directement, ou travaillez sur une copie. Les captures `powerbi_*.png` sont, elles, faites à la main.

Le projet est au format PBIP. `powerbi/generer_projet.py` écrit tous les fichiers.

**Attention :** relancer ce script efface les modifications faites à la main dans Power BI Desktop. Une fois que vous personnalisez le rapport dans Desktop, ne le relancez plus.

### Mesures principales

| Mesure | Principe |
|---|---|
| `Taux de service` | Unités servies ÷ unités demandées |
| `Taux de rupture` | Jours-produits avec vente perdue ÷ jours-produits avec demande |
| `Valeur moyenne du stock` | Somme ÷ nombre de jours (semi-additif) |
| `Variation du CA perdu` | Proposée comparée à la référence, quel que soit le filtre de scénario |
| `WAPE` | Somme des erreurs absolues ÷ somme des ventes |
| `Quantité à commander` | Dernière date de commande de la période filtrée |

### Sécurité par ligne

Le rôle `Responsable magasin` compare l'adresse de l'utilisateur à la table `Securite`. Pour l'essayer : *Modélisation > Afficher comme*, cocher « Autre utilisateur », saisir `responsable.ca1@exemple.com`, puis cocher le rôle.

`powerbi/tester_mesures.ps1` interroge le modèle ouvert et affiche les mesures et les magasins autorisés.

## 6. Dépannage

| Symptôme | Solution |
|---|---|
| `bcp` introuvable | Installer les utilitaires en ligne de commande SQL Server |
| Erreur de connexion ODBC | Vérifier le service `MSSQL$SQLEXPRESS` et `STOCKPILOT_SERVEUR` |
| Power BI signale une connexion non chiffrée | Le certificat local est auto-signé. À accepter uniquement pour une base sur votre propre PC |
| Le chargement Power BI reste sur « Évaluation en cours » | Mémoire insuffisante : fermer des applications, attendre une minute, puis réessayer |
| Pages Power BI vides ou erreur de chemin | Placer le projet dans un dossier au chemin court, par exemple `C:\projets\stockpilot` |

## 7. Ajouter un magasin ou un département

1. Modifier `MAGASINS` ou `DEPARTEMENT` dans `src/config.py`.
2. Lancer `run_pipeline.py --reconstruire --reentrainer`.
3. Ajouter les comptes dans `dbt/models/marts/securite_utilisateur.sql`.
4. Actualiser Power BI.

Pour un autre département que `FOODS_3`, adapter aussi le contrôle `823` dans `src/ingestion.py`. Le temps et la mémoire augmentent à peu près en proportion du nombre de séries.
