"""Genere le projet Power BI (PBIP) : modele TMDL, mesures DAX, RLS et 5 pages."""
import hashlib
import json
import shutil
from pathlib import Path

ICI = Path(__file__).resolve().parent
MODELE, RAPPORT = ICI / "StockPilot.SemanticModel", ICI / "StockPilot.Report"
THEME = "CY24SU10"      # theme standard de Power BI, copie dans theme_CY24SU10.json
SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/"

# nom affiche : (table SQL, {colonne: type}, colonnes visibles)
E, R, S, D = "int64", "double", "string", "dateTime"
TABLES = {
    "Date": ("dim_date", dict(date_key=E, date_jour=D, annee=E, mois=E, debut_mois=D, debut_semaine=D,
                              evenement=S), "date_jour annee mois debut_mois debut_semaine evenement"),
    "Produit": ("dim_produit", dict(produit_key=E, produit_code=S, departement=S), "produit_code departement"),
    "Magasin": ("dim_magasin", dict(magasin_key=E, magasin_code=S, etat=S), "magasin_code etat"),
    "Fournisseur": ("dim_fournisseur", dict(fournisseur_key=E, fournisseur=S), "fournisseur"),
    "Scenario": ("dim_scenario", dict(scenario_key=E, scenario=S), "scenario"),
    "Modele": ("dim_modele", dict(modele_key=E, modele=S), "modele"),
    "Stock": ("fait_stock", dict(date_key=E, magasin_key=E, produit_key=E, scenario_key=E, fournisseur_key=E,
                                 demande=E, servi=E, perdu=E, cloture=E, ca_servi=R, ca_perdu=R, valeur_stock=R), ""),
    "Commande": ("fait_commande", dict(date_commande_key=E, magasin_key=E, produit_key=E, scenario_key=E,
                                       fournisseur_key=E, quantite=E, jours_retard=E, est_a_temps=E), ""),
    "Recommandation": ("fait_recommandation", dict(
        date_commande_key=E, magasin_key=E, produit_key=E, fournisseur_key=E, stock_disponible=E, en_commande=E,
        demande_prevue=R, stock_securite=R, quantite_recommandee=E, marge_menacee=R), ""),
    "Precision": ("agg_precision_semaine", dict(date_semaine=D, magasin_key=E, produit_key=E, modele_key=E,
                                                prevision=R, realise=E, erreur_absolue=R), ""),
    "Courbe": ("courbe_service_stock", dict(periode=S, politique=S, parametre=R, taux_service=R, stock_moyen=R,
                                            ca_perdu=R), "periode politique parametre taux_service stock_moyen ca_perdu"),
    "Securite": ("securite_utilisateur", dict(email=S, magasin_code=S), ""),
}
RELATIONS = [(f, k, d, k) for f, ks in {
    "Stock": ["Produit.produit_key", "Magasin.magasin_key", "Fournisseur.fournisseur_key", "Scenario.scenario_key"],
    "Commande": ["Produit.produit_key", "Magasin.magasin_key", "Fournisseur.fournisseur_key", "Scenario.scenario_key"],
    "Recommandation": ["Produit.produit_key", "Magasin.magasin_key", "Fournisseur.fournisseur_key"],
    "Precision": ["Produit.produit_key", "Magasin.magasin_key", "Modele.modele_key"],
}.items() for d, k in (x.split(".") for x in ks)] + [
    ("Stock", "date_key", "Date", "date_key"), ("Commande", "date_commande_key", "Date", "date_key"),
    ("Recommandation", "date_commande_key", "Date", "date_key"), ("Precision", "date_semaine", "Date", "date_jour")]


def scenario(expr):
    """Sans scenario selectionne, on affiche la politique proposee : jamais la somme des deux."""
    return f"CALCULATE({expr}, KEEPFILTERS(Scenario[scenario_key] = SELECTEDVALUE(Scenario[scenario_key], 2)))"


def derniere(expr):
    return ("VAR derniere = MAX(Recommandation[date_commande_key])\n"
            f"RETURN CALCULATE({expr}, Recommandation[date_commande_key] = derniere)")


PCT, MONTANT, ENTIER = "0.0%", "#,##0", "#,##0"
MESURES = {
    "Unités demandées": (scenario("SUM(Stock[demande])"), ENTIER),
    "Unités servies": (scenario("SUM(Stock[servi])"), ENTIER),
    "Taux de service": ("DIVIDE([Unités servies], [Unités demandées])", PCT),
    "Taux de rupture": ("VAR ruptures = " + scenario("COUNTROWS(FILTER(Stock, Stock[perdu] > 0))") + "\n"
                        "VAR jours = " + scenario("COUNTROWS(FILTER(Stock, Stock[demande] > 0))") + "\n"
                        "RETURN DIVIDE(ruptures, jours)", PCT),
    "CA perdu": (scenario("SUM(Stock[ca_perdu])"), MONTANT),
    "Valeur moyenne du stock": ("// Semi-additif : moyenne des jours, jamais leur somme\nDIVIDE("
                                + scenario("SUM(Stock[valeur_stock])") + ", DISTINCTCOUNT(Stock[date_key]))", MONTANT),
    "Valeur du stock en fin de période": ("VAR fin = MAX(Stock[date_key])\nRETURN "
                                          + scenario("CALCULATE(SUM(Stock[valeur_stock]), Stock[date_key] = fin)"), MONTANT),
    "CA perdu référence": ("CALCULATE(SUM(Stock[ca_perdu]), ALL(Scenario), Scenario[scenario_key] = 1)", MONTANT),
    "CA perdu proposée": ("CALCULATE(SUM(Stock[ca_perdu]), ALL(Scenario), Scenario[scenario_key] = 2)", MONTANT),
    "Variation du CA perdu": ("DIVIDE([CA perdu proposée] - [CA perdu référence], [CA perdu référence])", "+0.0%;-0.0%;0.0%"),
    "Stock moyen référence": ("CALCULATE([Valeur moyenne du stock], ALL(Scenario), Scenario[scenario_key] = 1)", MONTANT),
    "Stock moyen proposée": ("CALCULATE([Valeur moyenne du stock], ALL(Scenario), Scenario[scenario_key] = 2)", MONTANT),
    "Variation du stock moyen": ("DIVIDE([Stock moyen proposée] - [Stock moyen référence], [Stock moyen référence])", "+0.0%;-0.0%;0.0%"),
    "Lignes de commande": (scenario("COUNTROWS(Commande)"), ENTIER),
    "Ponctualité fournisseur": (scenario("DIVIDE(SUM(Commande[est_a_temps]), COUNTROWS(Commande))"), PCT),
    "WAPE": ("DIVIDE(SUM(Precision[erreur_absolue]), SUM(Precision[realise]))", PCT),
    "Biais de prévision": ("DIVIDE(SUM(Precision[prevision]) - SUM(Precision[realise]), SUM(Precision[realise]))", "+0.0%;-0.0%;0.0%"),
    "Quantité à commander": (derniere("SUM(Recommandation[quantite_recommandee])"), ENTIER),
    "Stock disponible": (derniere("SUM(Recommandation[stock_disponible])"), ENTIER),
    "Déjà en commande": (derniere("SUM(Recommandation[en_commande])"), ENTIER),
    "Demande prévue": (derniere("SUM(Recommandation[demande_prevue])"), "#,##0.0"),
    "Marge menacée": (derniere("SUM(Recommandation[marge_menacee])"), "#,##0.0"),
}


def ecrire(chemin, contenu):
    chemin.parent.mkdir(parents=True, exist_ok=True)
    texte = contenu if isinstance(contenu, str) else json.dumps(contenu, indent=2, ensure_ascii=False)
    chemin.write_text(texte, encoding="utf-8", newline="\n")


def nom(x):
    return x if x.isascii() and x.isalnum() else f"'{x}'"


def generer_modele():
    d = MODELE / "definition"
    ecrire(MODELE / "definition.pbism", {"version": "4.2", "settings": {}})
    ecrire(d / "database.tmdl", "database\n\tcompatibilityLevel: 1600\n")
    ecrire(d / "expressions.tmdl", "".join(
        f'expression {k} = "{v}" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]\n\n'
        for k, v in (("Serveur", r".\SQLEXPRESS"), ("Base", "StockPilot"))))
    refs = "".join(f"ref table {t}\n" for t in [*TABLES, "Mesures"])
    ecrire(d / "model.tmdl", "model Model\n\tculture: fr-FR\n\tdefaultPowerBIDataSourceVersion: powerBI_V3\n"
           "\tsourceQueryCulture: fr-FR\n\tdiscourageImplicitMeasures\n\n"
           "annotation __PBI_TimeIntelligenceEnabled = 0\n\n" + refs + "\nref role 'Responsable magasin'\n")
    for t, (sql, cols, visibles) in TABLES.items():
        o = [f"table {t}\n"]
        if t in ("Securite",):
            o.append("\tisHidden\n")
        if t == "Date":
            o.append("\tdataCategory: Time\n")
        for k, typ in cols.items():
            o.append(f"\n\tcolumn {k}\n\t\tdataType: {typ}\n")
            if k not in visibles.split():
                o.append("\t\tisHidden\n")
            if t == "Date" and k == "date_jour":
                o.append("\t\tisKey\n")
            if typ == D:
                o.append("\t\tformatString: dd/mm/yyyy\n")
            o.append(f"\t\tsummarizeBy: none\n\t\tsourceColumn: {k}\n")
        liste = ", ".join(f'"{k}"' for k in cols)
        o.append(f"\n\tpartition {t} = m\n\t\tmode: import\n\t\tsource =\n"
                 "\t\t\t\tlet\n\t\t\t\t    Source = Sql.Database(Serveur, Base),\n"
                 f'\t\t\t\t    Lignes = Source{{[Schema="mart", Item="{sql}"]}}[Data],\n'
                 f"\t\t\t\t    Colonnes = Table.SelectColumns(Lignes, {{{liste}}})\n"
                 "\t\t\t\tin\n\t\t\t\t    Colonnes\n")
        ecrire(d / "tables" / f"{t}.tmdl", "".join(o))
    o = ["table Mesures\n"]
    for m, (dax, fmt) in MESURES.items():
        lignes = dax.split("\n")
        corps = f" {lignes[0]}\n" if len(lignes) == 1 else "\n" + "".join(f"\t\t\t{x}\n" for x in lignes)
        o.append(f"\n\tmeasure {nom(m)} ={corps}\t\tformatString: {fmt}\n")
    o.append("\n\tcolumn Vide\n\t\tdataType: string\n\t\tisHidden\n\t\tsummarizeBy: none\n\t\tsourceColumn: Vide\n"
             "\n\tpartition Mesures = m\n\t\tmode: import\n\t\tsource =\n"
             '\t\t\t\t#table(type table [Vide = text], {})\n')
    ecrire(d / "tables" / "Mesures.tmdl", "".join(o))
    ecrire(d / "relationships.tmdl", "\n".join(
        f"relationship {a}_{ka}_{b}\n\tfromColumn: {a}.{ka}\n\ttoColumn: {b}.{kb}\n" for a, ka, b, kb in RELATIONS))
    ecrire(d / "roles" / "Responsable magasin.tmdl",
           "role 'Responsable magasin'\n\tmodelPermission: read\n\n"
           "\ttablePermission Magasin = Magasin[magasin_code] IN CALCULATETABLE(VALUES(Securite[magasin_code]), "
           "Securite[email] = USERPRINCIPALNAME())\n\n"
           "\ttablePermission Securite = Securite[email] = USERPRINCIPALNAME()\n")


LIBELLES = {"magasin_code": "Magasin", "produit_code": "Produit", "fournisseur": "Fournisseur", "scenario": "Politique",
            "modele": "Modèle", "debut_mois": "Mois", "debut_semaine": "Semaine"}


def champ(ref):
    table, prop = ref.split(".", 1)
    genre = "Measure" if table == "Mesures" else "Column"
    c = {"field": {genre: {"Expression": {"SourceRef": {"Entity": table}}, "Property": prop}},
         "queryRef": ref, "nativeQueryRef": prop}
    if prop in LIBELLES:
        c["displayName"] = LIBELLES[prop]
    return c


def litteral(x):
    return {"expr": {"Literal": {"Value": x}}}


def visuel(genre, titre, pos, roles, tri=None, objets=None):
    v = {"visualType": genre, "query": {"queryState": {
        r: {"projections": [champ(x) for x in xs]} for r, xs in roles.items()}}, "drillFilterOtherVisuals": True}
    if tri:
        v["query"]["sortDefinition"] = {"sort": [{"field": champ(tri)["field"], "direction": "Descending"}],
                                        "isDefaultSort": False}
    if objets:
        v["objects"] = objets
    if titre:
        v["visualContainerObjects"] = {"title": [{"properties": {
            "show": litteral("true"), "text": litteral("'" + titre.replace("'", "''") + "'")}}]}
    return pos, v


def texte(t, pos, taille="20pt"):
    return pos, {"visualType": "textbox", "drillFilterOtherVisuals": True, "objects": {"general": [{"properties": {
        "paragraphs": [{"textRuns": [{"value": t, "textStyle": {"fontSize": taille, "fontWeight": "bold"}}]}]}}]}}


def cartes(noms, y=122, h=118):
    largeur = (1240 - 12 * (len(noms) - 1)) / len(noms)
    return [visuel("card", None, (20 + i * (largeur + 12), y, largeur, h), {"Values": [f"Mesures.{n}"]})
            for i, n in enumerate(noms)]


def filtres(*cols):
    liste = {"data": [{"properties": {"mode": litteral("'Dropdown'")}}]}
    return [visuel("slicer", None, (20 + i * 250, 60, 238, 62), {"Values": [x]}, objets=liste) for i, x in enumerate(cols)]


SIMU = " (stocks et fournisseurs simulés)"
PAGES = {
    "Synthèse": [
        texte("Où en sont le service, le stock et les ventes perdues ?" + SIMU, (20, 8, 1240, 46)),
        *filtres("Magasin.magasin_code", "Fournisseur.fournisseur", "Scenario.scenario"),
        *cartes(["Taux de service", "Taux de rupture", "CA perdu", "Valeur moyenne du stock"]),
        visuel("lineChart", "CA perdu par mois", (20, 242, 614, 460),
               {"Category": ["Date.debut_mois"], "Y": ["Mesures.CA perdu proposée", "Mesures.CA perdu référence"]}),
        visuel("lineChart", "Taux de service par mois", (646, 242, 614, 460),
               {"Category": ["Date.debut_mois"], "Y": ["Mesures.Taux de service"]})],
    "À commander": [
        texte("Que faut-il commander maintenant, et dans quel ordre ?" + SIMU, (20, 8, 1240, 46)),
        *filtres("Magasin.magasin_code", "Fournisseur.fournisseur", "Date.debut_mois"),
        *cartes(["Quantité à commander", "Marge menacée", "Stock disponible", "Déjà en commande"]),
        visuel("tableEx", "Dernière commande de la période, triée par marge menacée", (20, 242, 1240, 460),
               {"Values": ["Magasin.magasin_code", "Produit.produit_code", "Fournisseur.fournisseur",
                           "Mesures.Stock disponible", "Mesures.Déjà en commande", "Mesures.Demande prévue",
                           "Mesures.Quantité à commander", "Mesures.Marge menacée"]}, tri="Mesures.Marge menacée")],
    "Diagnostic": [
        texte("D'où viennent les ruptures ?" + SIMU, (20, 8, 1240, 46)),
        *filtres("Magasin.magasin_code", "Scenario.scenario"),
        *cartes(["Taux de rupture", "Ponctualité fournisseur", "CA perdu", "Lignes de commande"]),
        visuel("barChart", "Taux de rupture par fournisseur", (20, 242, 405, 460),
               {"Category": ["Fournisseur.fournisseur"], "Y": ["Mesures.Taux de rupture"]}, tri="Mesures.Taux de rupture"),
        visuel("barChart", "Ponctualité par fournisseur", (437, 242, 405, 460),
               {"Category": ["Fournisseur.fournisseur"], "Y": ["Mesures.Ponctualité fournisseur"]},
               tri="Mesures.Ponctualité fournisseur"),
        visuel("tableEx", "Produits qui perdent le plus de CA", (854, 242, 406, 460),
               {"Values": ["Produit.produit_code", "Mesures.CA perdu", "Mesures.Taux de service"]}, tri="Mesures.CA perdu")],
    "Prévision": [
        texte("Où le modèle se trompe-t-il ? (horizon de 1 à 7 jours)", (20, 8, 1240, 46)),
        *filtres("Magasin.magasin_code", "Produit.produit_code"),
        visuel("barChart", "Erreur globale (WAPE) par modèle", (20, 134, 614, 270),
               {"Category": ["Modele.modele"], "Y": ["Mesures.WAPE"]}, tri="Mesures.WAPE"),
        visuel("barChart", "Biais par modèle", (646, 134, 614, 270),
               {"Category": ["Modele.modele"], "Y": ["Mesures.Biais de prévision"]}),
        visuel("lineChart", "WAPE par semaine et par modèle", (20, 416, 1240, 290),
               {"Category": ["Date.debut_semaine"], "Series": ["Modele.modele"], "Y": ["Mesures.WAPE"]})],
    "Comparaison": [
        texte("Que gagne-t-on par rapport à la règle simple ?" + SIMU, (20, 8, 1240, 46)),
        *filtres("Magasin.magasin_code", "Fournisseur.fournisseur"),
        *cartes(["CA perdu référence", "CA perdu proposée", "Variation du CA perdu", "Variation du stock moyen"]),
        visuel("clusteredColumnChart", "CA perdu par magasin", (20, 242, 614, 460),
               {"Category": ["Magasin.magasin_code"], "Y": ["Mesures.CA perdu proposée", "Mesures.CA perdu référence"]}),
        visuel("clusteredColumnChart", "Valeur moyenne du stock par magasin", (646, 242, 614, 460),
               {"Category": ["Magasin.magasin_code"], "Y": ["Mesures.Stock moyen proposée", "Mesures.Stock moyen référence"]})],
}


def identifiant(x):
    """Identifiant stable de 20 caracteres hexadecimaux, comme ceux de Power BI."""
    return hashlib.sha256(x.encode("utf-8")).hexdigest()[:20]


def generer_rapport():
    d = RAPPORT / "definition"
    ecrire(RAPPORT / "definition.pbir", {"$schema": SCHEMA + "definitionProperties/1.0.0/schema.json", "version": "4.0",
                                         "datasetReference": {"byPath": {"path": "../StockPilot.SemanticModel"}}})
    ecrire(d / "version.json", {"$schema": SCHEMA + "definition/versionMetadata/1.0.0/schema.json", "version": "2.0.0"})
    ecrire(d / "report.json", {"$schema": SCHEMA + "definition/report/1.3.0/schema.json",
                               "themeCollection": {"baseTheme": {"name": THEME, "reportVersionAtImport": "5.61",
                                                                 "type": "SharedResources"}},
                               "layoutOptimization": "None",
                               "resourcePackages": [{"name": "SharedResources", "type": "SharedResources", "items": [
                                   {"name": THEME, "path": f"BaseThemes/{THEME}.json", "type": "BaseTheme"}]}],
                               "settings": {"useStylableVisualContainerHeader": True, "defaultDrillFilterOtherVisuals": True,
                                            "allowChangeFilterTypes": True, "useEnhancedTooltips": True}})
    ecrire(RAPPORT / f"StaticResources/SharedResources/BaseThemes/{THEME}.json",
           (ICI / f"theme_{THEME}.json").read_text(encoding="utf-8-sig"))
    ids = [identifiant(titre) for titre in PAGES]
    ecrire(d / "pages/pages.json", {"$schema": SCHEMA + "definition/pagesMetadata/1.0.0/schema.json",
                                    "pageOrder": ids, "activePageName": ids[0]})
    for i, (titre, visuels) in zip(ids, PAGES.items()):
        ecrire(d / "pages" / i / "page.json", {"$schema": SCHEMA + "definition/page/1.0.0/schema.json", "name": i,
               "displayName": titre, "displayOption": "FitToPage", "height": 720, "width": 1280})
        for k, ((x, y, w, h), v) in enumerate(visuels):
            v_id = identifiant(f"{titre}/{k}")
            ecrire(d / "pages" / i / "visuals" / v_id / "visual.json", {
                "$schema": SCHEMA + "definition/visualContainer/1.0.0/schema.json", "name": v_id,
                "position": {"x": round(x, 1), "y": y, "z": k, "width": round(w, 1), "height": h, "tabOrder": k}, "visual": v})


if __name__ == "__main__":
    for dossier in (MODELE, RAPPORT):       # dossiers entierement generes par ce script
        shutil.rmtree(dossier, ignore_errors=True)
    generer_modele()
    generer_rapport()
    ecrire(ICI / "StockPilot.pbip", {"version": "1.0", "artifacts": [{"report": {"path": "StockPilot.Report"}}],
                                     "settings": {"enableAutoRecovery": True}})
    print(f"{len(TABLES)} tables, {len(MESURES)} mesures, {len(RELATIONS)} relations, {len(PAGES)} pages")
