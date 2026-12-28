"""Texte du rapport Word. Les nombres variables viennent des fichiers de resultats."""


def rediger(r, s, p, ex, n, pct, figures):
    ref, pro = s["reference"], s["proposee"]
    perte = pro["ca_perdu"] / ref["ca_perdu"] - 1
    stock = pro["stock_moyen"] / ref["stock_moyen"] - 1
    egal = s["ca_perdu_a_stock_egal"]
    e_form = egal["Même formule, moyenne 28 jours"] / egal["Règle de référence"] - 1
    e_tot = egal["Politique proposée"] / egal["Règle de référence"] - 1
    bas, haut = sorted(-x for x in s["ic95_ca_perdu"])
    t = p["test"]
    w = {k: pct(v["wape"]) for k, v in t.items()}
    P = 6 + int(ex.delai_jours)
    dem, secu = float(ex.demande_prevue), float(ex.stock_securite)
    besoin = dem + secu - ex.stock_disponible - ex.en_commande

    r.d.add_heading("StockPilot", 0)
    r.p("**Pilotage des stocks et prévention des ruptures.** Rapport de projet, décembre 2026")

    r.h1("Résumé")
    r.p("Un distributeur perd des ventes quand un produit manque, et immobilise de l'argent quand il en stocke trop. "
        "StockPilot calcule chaque semaine quoi commander, en quelle quantité et dans quel ordre.")
    r.p(f"Sur 52 semaines simulées, la politique proposée réduit le chiffre d'affaires perdu de **{pct(-perte, 0)}** avec "
        f"**{pct(-stock, 0)} de stock en moins**, par rapport à une règle simple de 14 jours de couverture.")
    r.table("Résultats sur la période de test, du 25 mai 2015 au 22 mai 2016",
            ["Indicateur", "Règle de référence", "Politique proposée", "Écart"], [
        ["CA perdu", n(ref["ca_perdu"]) + " $", n(pro["ca_perdu"]) + " $", "**" + pct(perte, 1, True) + "**"],
        ["Stock moyen, au coût d'achat", n(ref["stock_moyen"]) + " $", n(pro["stock_moyen"]) + " $", "**" + pct(stock, 1, True) + "**"],
        ["Taux de service", pct(ref["taux_service"]), pct(pro["taux_service"]),
         "+" + n((pro["taux_service"] - ref["taux_service"]) * 100, 1) + " point"],
        ["Taux de rupture", pct(ref["taux_rupture"]), pct(pro["taux_rupture"]),
         n((pro["taux_rupture"] - ref["taux_rupture"]) * 100, 1).replace("-", "\u2212") + " points"]], [5.2, 3.9, 3.9, 3.2])
    r.p("**À garder en tête :** les ventes et les prix sont réels (jeu public M5 de Walmart, États-Unis). Les stocks, les "
        "commandes et les fournisseurs sont simulés. Ce résultat est donc une simulation, pas un gain obtenu en entreprise.")

    r.h1("1. Le problème")
    r.p("Commander, c'est arbitrer entre deux coûts opposés. Trop peu de stock provoque des ruptures : le client repart sans "
        "acheter. Trop de stock immobilise de la trésorerie et de la place.")
    r.p("Beaucoup de règles simples appliquent la même couverture à tous les produits, par exemple « 14 jours de ventes ». Elles "
        "ignorent trois choses : la demande change, certains produits sont plus imprévisibles que d'autres, et les fournisseurs "
        "n'ont pas tous le même délai.")
    r.table("À qui sert le projet", ["Utilisateur", "Question", "Page Power BI"], [
        ["Responsable de magasin", "Que commander aujourd'hui, et dans quel ordre ?", "À commander"],
        ["Responsable approvisionnement", "D'où viennent les ruptures ?", "Diagnostic, Prévision"],
        ["Direction", "Le stock est-il justifié ? Que gagne-t-on ?", "Synthèse, Comparaison"]], [4.8, 7.2, 4.2])

    r.h1("2. Les données")
    r.p("Le jeu M5 contient les ventes quotidiennes de magasins Walmart de 2011 à 2016. Le projet retient trois magasins "
        "(un en Californie, un au Texas, un au Wisconsin) et le département alimentaire FOODS_3, soit 823 produits.")
    r.table("Ce qui est réel et ce qui ne l'est pas", ["Donnée", "Statut", "Origine"], [
        ["Ventes, prix, calendrier, événements", "Réel", "Jeu M5"],
        ["Fournisseurs, délais, taille des lots", "Simulé", "src/config.py, src/ingestion.py"],
        ["Stocks, commandes, réceptions, retards", "Simulé", "src/simulation.py"],
        ["Coût d'achat : 75 % du prix de vente", "Hypothèse", "src/config.py"]], [7.2, 3, 6])
    r.h2("Un piège évité : zéro vente ou produit absent ?")
    r.p("Le fichier M5 affiche zéro vente pour un produit qui n'est pas encore lancé. Sur 4 792 329 lignes, 1 030 897 (21,5 %) "
        "sont dans ce cas. Les garder ferait croire que ces produits se vendent mal. Un prix absent signale qu'un produit n'est pas "
        "encore commercialisé : ces lignes sont exclues, et la table des ventes en compte 3 761 432. Le total des unités, "
        "9 200 889, reste identique à celui des fichiers source.")

    r.h1("3. L'architecture")
    r.p("Les données traversent des couches successives. Chacune a un seul rôle, ce qui permet de localiser vite une erreur.")
    r.table("Le parcours des données", ["Étape", "Outil", "Rôle"], [
        ["1. Ingestion", "Python, bcp", "Copier les fichiers dans SQL Server, sans interprétation"],
        ["2. Entrepôt", "dbt, SQL", "Nettoyer, organiser en étoile et tester"],
        ["3. Prévision", "LightGBM", "Estimer les ventes des 14 prochains jours"],
        ["4. Décision", "Python", "Calculer les commandes et simuler le stock"],
        ["5. Restitution", "Power BI, DAX", "Montrer quoi faire et pourquoi"]], [3.2, 3.6, 9.4])
    r.p("Les prévisions et les simulations ne vont pas directement dans Power BI. Elles repassent par SQL Server et dbt : tout "
        "chiffre affiché a donc été contrôlé par les mêmes tests.")
    r.h2("Pourquoi ces outils ?")
    r.puces("**SQL Server** : très présent dans les entreprises qui utilisent Power BI. L'édition Express, gratuite, suffit ici.",
            "**dbt** : les transformations sont du SQL versionné, avec des tests et des dépendances gérées automatiquement.",
            "**LightGBM** : rapide sur un PC ordinaire, et efficace sur des données en tableau.",
            "**Format PBIP** : le rapport Power BI est enregistré en fichiers texte, donc comparable dans Git.")

    r.h1("4. L'entrepôt de données")
    r.h2("Le schéma en étoile")
    r.p("Les **faits** contiennent ce qui se mesure (ventes, stock, commandes). Les **dimensions** décrivent le contexte (date, produit, "
        "magasin, fournisseur). La question essentielle pour chaque table de faits est son **grain** : que représente une ligne ?")
    r.table("Le grain des tables de faits", ["Table", "Une ligne représente"], [
        ["fait_ventes", "Un produit, dans un magasin, un jour"],
        ["fait_stock", "Un produit, dans un magasin, un jour, pour une politique"],
        ["fait_commande", "Une commande passée, pour une politique"],
        ["fait_prevision", "Une prévision faite à une date, pour une autre date, par un modèle"],
        ["fait_recommandation", "Un produit, dans un magasin, une semaine de commande"]], [5, 11.2])
    r.h2("Le stock ne s'additionne pas dans le temps")
    r.p("Si un magasin a 100 unités lundi et 100 mardi, il n'en a pas 200. Le stock est une mesure **semi-additive** : on peut "
        "l'additionner entre produits ou magasins, jamais entre dates. Les mesures DAX utilisent donc une moyenne ou la dernière valeur.")
    r.h2("Garder l'historique : la SCD type 2")
    r.p("Le 2 novembre 2015, le délai du Fournisseur Souss passe de 4 à 6 jours. Si l'on remplaçait simplement 4 par 6, les commandes "
        "d'octobre sembleraient arriver en avance. La table dim_param_appro garde donc deux versions, chacune avec ses dates de "
        "validité. Chaque commande est rattachée à la version en vigueur ce jour-là.")

    r.h1("5. La prévision des ventes")
    r.h2("Le principe")
    r.p("Chaque dimanche soir, le modèle prévoit les ventes de chaque produit pour les 14 jours suivants. Il utilise les ventes "
        "récentes, le jour de la semaine, le prix, les événements et la même période de l'année précédente.")
    r.h2("Ne jamais regarder le futur")
    r.p("L'erreur la plus fréquente consiste à laisser une information future entrer dans le modèle : les résultats deviennent "
        "excellents, mais faux. Trois protections sont en place :")
    r.puces("les ventes utilisées s'arrêtent au dimanche du calcul ; un test modifie toutes les ventes futures et vérifie que rien ne change ;",
            "les réglages sont choisis sur une période de **validation**, distincte de la période de **test** ;",
            "le modèle est réentraîné toutes les 13 semaines, uniquement sur le passé.")
    r.p("Une exception est assumée : le prix de la semaine à venir est connu, car c'est l'enseigne qui le fixe.")
    r.table("Le découpage du temps", ["Période", "Dates", "Usage"], [
        ["Calibration", "8 décembre 2014 au 1er mars 2015", "Mesurer les premières erreurs de prévision"],
        ["Validation", "2 mars au 24 mai 2015", "Choisir le modèle et le niveau de sécurité"],
        ["Test", "25 mai 2015 au 22 mai 2016", "Mesurer le résultat final"]], [3, 6.2, 7])
    r.h2("Le résultat")
    r.image("wape.png", "Erreur de prévision (WAPE) sur la période de test. Plus la barre est courte, mieux c'est.", 14)
    r.p(f"Le **WAPE** rapporte le total des erreurs au total des ventes. LightGBM obtient {w['LightGBM']}, contre {w['Moyenne 28 jours']} pour une "
        f"moyenne sur 28 jours et {w['Naïf saisonnier']} pour la répétition de la semaine précédente.")
    r.p("Une erreur de cet ordre semble énorme. Elle est attendue ici, car on prévoit un seul produit, dans un seul magasin, un "
        "seul jour. Prévoir 1 vente et en observer 2 donne déjà 50 % d'erreur. Le modèle a aussi un léger biais "
        f"({pct(t['LightGBM']['biais'], 1, True)}) : il sous-estime un peu la demande, ce que le stock de sécurité compense en partie.")
    r.p(f"Les variables les plus utiles sont les moyennes récentes des ventes. Celle des 7 derniers jours pèse à elle seule "
        f"{pct(p['importance']['moy7'], 0)} du gain du dernier modèle entraîné.")

    r.h1("6. De la prévision à la commande")
    r.p("Une prévision ne dit pas quoi commander. Il faut encore tenir compte du délai, de l'incertitude et du stock existant.")
    r.h2("Étape A : combien de jours couvrir ?")
    r.p("On commande chaque dimanche soir. La commande suivante partira dans 7 jours, puis mettra le délai du fournisseur pour arriver. "
        "La commande d'aujourd'hui doit donc tenir jusque-là :")
    r.formule("jours à couvrir = 6 + délai du fournisseur")
    r.h2("Étape B : quelle marge de sécurité ?")
    r.p("Le stock de sécurité dépend des erreurs passées du modèle sur ce produit, mesurées sur la même durée. Un produit régulier "
        "en a peu besoin, un produit imprévisible davantage. Le calcul utilise les erreurs réellement observées et ne "
        "suppose pas qu'elles suivent une loi normale.")
    r.p(f"Le niveau de sécurité est fixé à {n(s['alpha'] * 100)} %. Il a été choisi sur la validation, parmi 28 valeurs, comme celui dont le stock moyen "
        "se rapprochait le plus de la règle de référence.")
    r.h2("Étape C : la quantité")
    r.formule("quantité = demande prévue + stock de sécurité − stock disponible − quantités déjà en commande")
    r.p("Le résultat est arrondi au lot supérieur, et vaut zéro s'il est négatif.")
    r.h2("Un exemple réel du projet")
    r.p(f"Produit {ex.produit_code}, magasin {ex.magasin_code}, commande du 8 novembre 2015 au {ex.fournisseur} "
        f"(délai de {ex.delai_jours} jours, lots de {ex.lot}). Il faut couvrir 6 + {ex.delai_jours} = {P} jours.")
    r.table("Calcul d'une commande", ["Élément", "Unités"], [
        [f"Demande prévue sur {P} jours", n(dem, 1)], ["+ Stock de sécurité", n(secu, 1)],
        ["− Stock disponible", n(ex.stock_disponible)], ["− Déjà en commande", n(ex.en_commande)],
        ["= Besoin", n(besoin, 1)],
        [f"**Quantité commandée ({ex.quantite_recommandee // ex.lot} lots de {ex.lot})**", f"**{n(ex.quantite_recommandee)}**"]], [9, 4])
    r.h2("Étape D : par quoi commencer ?")
    r.p("La liste est triée par **marge menacée** : la marge que l'on risque de perdre si l'on ne commande pas. Sur l'année de test, "
        "les 20 % de lignes prioritaires de chaque semaine et de chaque magasin portent 84 % de cette marge. Un responsable pressé sait donc par où commencer.")

    r.h1("7. La simulation")
    r.p(f"Le simulateur rejoue 364 jours pour {n(s['series'])} couples produit-magasin. Chaque jour, il reçoit les livraisons, sert les clients dans la "
        "limite du stock, puis note les ventes perdues. Une vente perdue n'est pas reportée au lendemain.")
    r.h2("Une comparaison équitable")
    r.puces("Les deux politiques affrontent la même demande et partent du même stock.",
            "Elles subissent exactement les mêmes retards de livraison.",
            "On compare toujours le service **et** le stock : augmenter le stock suffit à réduire les ruptures.")
    r.image("exemple_stock.png", f"Stock du produit {ex.produit_code} dans le magasin {ex.magasin_code}, sous les deux politiques (simulation). "
            "Ce produit illustre bien l'écart ; il n'est pas représentatif de tous les autres.")
    r.p("Cette figure montre aussi une limite des données. Le stock reste plat plusieurs jours de suite, début septembre et fin octobre : "
        "aucune vente n'est enregistrée pour un produit qui part habituellement chaque jour. Il était "
        "probablement en rupture chez Walmart, mais les données ne permettent pas de le prouver.")

    r.h1("8. Les résultats")
    r.image("courbe_service_stock.png", "CA perdu selon le stock moyen, sur la période de test (simulation). Plus la courbe est basse, mieux c'est.")
    r.p("Chaque courbe montre ce qu'une politique obtient quand on fait varier son niveau de prudence. La politique proposée reste sous la "
        "référence partout où les deux courbes se comparent : l'avantage ne dépend pas d'un réglage particulier.")
    r.h2("D'où vient le gain ?")
    r.p(f"À stock égal ({n(ref['stock_moyen'])} $), le CA perdu baisse de {pct(-e_tot, 0)}. Pour comprendre pourquoi, une version intermédiaire "
        "applique la même formule de commande avec une simple moyenne des 28 derniers jours.")
    r.puces(f"Adapter la commande au délai et à l'incertitude de chaque produit apporte déjà **{pct(-e_form, 0)}** de baisse.",
            f"Remplacer la moyenne par LightGBM porte la baisse à **{pct(-e_tot, 0)}**.")
    r.p("Une bonne logique de gestion apporte donc plus que le modèle de machine learning. C'est l'un des enseignements les plus utiles du projet.")
    r.h2("Le résultat est-il solide ?")
    r.p(f"En rééchantillonnant les produits 2 000 fois, la baisse du CA perdu se situe entre {pct(bas, 0)} et {pct(haut, 0)} (intervalle à 95 %). "
        "Cet intervalle mesure la variation entre produits, pas l'incertitude sur les hypothèses simulées.")
    r.image("sensibilite.png", "CA perdu par la politique proposée et par la référence, à stock moyen égal, selon trois jeux d'hypothèses (simulation).", 14.5)
    v = [d["variation_meme_stock"] for d in s["sensibilite"].values()]
    r.p(f"Avec des délais plus longs ou des retards deux fois plus fréquents, l'avantage à stock égal reste compris entre {pct(-max(v), 0)} et {pct(-min(v), 0)}.")

    r.h1("9. Le rapport Power BI")
    if (figures / "powerbi_synthese.png").exists():
        r.image("powerbi_synthese.png", "Page Synthèse du rapport Power BI (stocks simulés).", 14.5)
        r.image("powerbi_a_commander.png", "Page À commander : la liste triée par marge menacée.", 14.5)
        r.image("powerbi_comparaison.png", "Page Comparaison.", 14.5)
    r.table("Les cinq pages", ["Page", "Question"], [
        ["Synthèse", "Où en sont le service, le stock et les ventes perdues ?"],
        ["À commander", "Que faut-il commander maintenant, et dans quel ordre ?"],
        ["Diagnostic", "D'où viennent les ruptures ?"],
        ["Prévision", "Où le modèle se trompe-t-il ?"],
        ["Comparaison", "Que gagne-t-on par rapport à la règle simple ?"]], [4, 12.2])
    r.p("**Sécurité par ligne (RLS).** Un responsable ne voit que son magasin ; la direction voit les trois. Une adresse inconnue ne voit rien.")
    r.p("**Un choix de conception.** Si l'utilisateur ne choisit aucune politique, les mesures affichent la politique proposée. Sans cette "
        "précaution, Power BI additionnerait les stocks des deux scénarios.")

    r.h1("10. La qualité et les contrôles")
    r.p("Le projet compte 36 tests sur les données et 8 tests unitaires, tous réussis. Les plus importants :")
    r.puces("le total des ventes de l'entrepôt est égal à celui des fichiers source ;",
            "pour chaque ligne, stock final = stock initial + réceptions − ventes servies ;",
            "le stock d'ouverture est toujours celui de la veille au soir ;",
            "les deux politiques affrontent la même demande ;",
            "les mêmes indicateurs, calculés en Python, en SQL et en DAX, donnent les mêmes valeurs.")
    r.h2("Une erreur trouvée grâce à un recoupement")
    r.p("Pendant le développement, la règle de référence donnait deux résultats légèrement différents selon l'endroit du calcul : 186 497 $ et "
        "182 757 $. La cause était un arrondi. En simple précision, 14 × 12/28 donne un peu plus de 6 au lieu de 6 exactement, et le programme "
        "commandait un lot de trop. Le calcul a été corrigé et un test empêche le retour de l'erreur.")
    r.p("La correction a aussi changé le niveau de sécurité choisi en validation, de 92,5 % à 90 %. Le résultat affiché est devenu moins "
        "flatteur (−31 % au lieu de −44 % de CA perdu, avec moins de stock), mais il est juste.")

    r.h1("11. Les écarts avec le cadrage initial")
    r.table("Ce qui a changé, et pourquoi", ["Prévu", "Réalisé", "Raison"], [
        ["Airflow", "Script run_pipeline.py", "Airflow ne tourne pas nativement sous Windows, et la mémoire du PC est limitée"],
        ["SQL Server Developer dans Docker", "SQL Server Express déjà installé", "Plus léger, et suffisant pour ce volume"],
        ["Prévision à 28 jours", "Prévision à 14 jours", "La commande couvre au plus 12 jours"],
        ["Actualisation incrémentielle Power BI", "Non réalisée", "Elle n'a d'effet qu'après publication sur le Service"],
        ["Relecture par un professionnel", "À faire", "Elle demande un contact dans le métier"]], [5, 4.8, 6.4])

    r.h1("12. Les limites")
    r.puces("**Les ventes ne sont pas la demande.** Les ruptures passées de Walmart sont invisibles, et la vraie demande est sans doute plus élevée.",
            "**La péremption est ignorée.** Pour des produits alimentaires, trop de stock provoque aussi des pertes.",
            "**Les fournisseurs sont inventés.** Les tests de sensibilité réduisent ce risque sans le supprimer.",
            "**La règle de référence est simple.** Une entreprise bien équipée aurait un point de départ plus solide, donc un gain plus faible.",
            "**Le coût des commandes n'est pas compté.** "
            f"La politique proposée passe {pct(pro['commandes'] / ref['commandes'] - 1, 0)} de lignes de commande en plus.")

    r.h1("13. S'approprier le projet")
    r.p("Avant de présenter ce projet, il faut pouvoir l'expliquer et le modifier sans aide. Voici un parcours conseillé.")
    for x in ("**Lancer.** Exécuter run_pipeline.py, puis explorer les tables du schéma mart avec des requêtes SQL.",
              "**Vérifier.** Refaire à la main le calcul du chapitre 6 pour trois autres produits.",
              "**Comprendre.** Lire les modèles dbt, puis simulation.py en suivant les tests unitaires.",
              "**Casser.** Introduire une erreur volontaire et observer quel test échoue.",
              "**Modifier.** Changer la couverture de référence ou le coût d'achat, et expliquer l'effet obtenu.",
              "**Ajouter.** Construire une page Power BI ou une mesure de son choix. C'est la partie la plus parlante en entretien."):
        r.riche(r.d.add_paragraph(style="List Number"), x)
    r.h2("Questions d'entretien probables")
    qr = [("Pourquoi une SCD type 2 ?", "Pour juger chaque commande avec le délai en vigueur à sa date, et non avec le délai actuel."),
          ("Comment évitez-vous la fuite de données ?", "Les variables s'arrêtent à la date de calcul, un test le vérifie, et les réglages sont choisis hors de la période de test."),
          ("Votre erreur de prévision est de 64 %, est-ce mauvais ?", "C'est une erreur par produit, magasin et jour. L'important est la comparaison avec une référence et l'effet sur les ruptures."),
          ("Le machine learning était-il nécessaire ?", f"Pas pour tout : la formule de commande apporte à elle seule {pct(-e_form, 0)} de baisse, et le modèle la porte à {pct(-e_tot, 0)}."),
          ("Que feriez-vous en entreprise ?", "Utiliser les vrais stocks, estimer la demande perdue, ajouter la péremption et tester sur quelques magasins avant de généraliser.")]
    for q, a in qr:
        x = r.p(f"**{q}**")
        x.paragraph_format.space_after, x.paragraph_format.keep_with_next = 0, True
        r.p(a)

    r.h1("Glossaire")
    r.table("Termes utilisés", ["Terme", "Définition"], [
        ["Biais", "Tendance d'un modèle à prévoir trop (positif) ou pas assez (négatif)"],
        ["CA perdu", "Prix des unités demandées qui n'étaient pas en stock"],
        ["DAX", "Langage de calcul de Power BI"],
        ["Grain", "Ce que représente une ligne d'une table"],
        ["Marge menacée", "Marge que l'on risque de perdre sans nouvelle commande"],
        ["RLS", "Sécurité par ligne : chaque utilisateur ne voit que ses données"],
        ["SCD type 2", "Méthode qui conserve les anciennes versions d'une information, avec leurs dates"],
        ["Taux de rupture", "Part des jours avec demande où une partie de cette demande n'a pas été servie"],
        ["Taux de service", "Unités servies divisées par unités demandées"],
        ["WAPE", "Total des erreurs absolues divisé par le total des ventes"]], [4, 12.2])
    r.h1("Sources")
    r.puces("Jeu de données M5 Forecasting Accuracy, Kaggle : kaggle.com/competitions/m5-forecasting-accuracy. Copie utilisée : "
            "zenodo.org/records/12636070, affichée sous licence CC BY 4.0. Les conditions officielles de Kaggle restent à vérifier avant toute redistribution.",
            "Documentation de dbt pour SQL Server : docs.getdbt.com.")
