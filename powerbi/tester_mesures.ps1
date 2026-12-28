# Interroge en DAX le modele ouvert dans Power BI Desktop, puis teste la RLS.
# Usage : ouvrir StockPilot.pbip, actualiser, puis executer ce script.
$pk = (Get-AppxPackage *PowerBIDesktop*).InstallLocation
[void][Reflection.Assembly]::LoadFrom("$pk\bin\Microsoft.PowerBI.AdomdClient.dll")
$port = (Get-NetTCPConnection -OwningProcess (Get-Process msmdsrv | Select-Object -First 1).Id -State Listen | Select-Object -First 1).LocalPort
function Invoke-Dax($requete, $options = "") {
    $cn = New-Object Microsoft.AnalysisServices.AdomdClient.AdomdConnection "Data Source=localhost:$port;$options"
    $cn.Open()
    try {
        $c = $cn.CreateCommand(); $c.CommandText = $requete; $r = $c.ExecuteReader()
        while ($r.Read()) { (0..($r.FieldCount - 1) | ForEach-Object { "$($r.GetName($_))=$($r.GetValue($_))" }) -join " | " }
        $r.Close()
    } finally { $cn.Close() }
}
"== Mesures"
Invoke-Dax 'EVALUATE ROW("service",[Taux de service],"rupture",[Taux de rupture],"perdu",[CA perdu],"stock",[Valeur moyenne du stock],"ref",[CA perdu reference],"variation",[Variation du CA perdu],"var stock",[Variation du stock moyen])'.Replace("reference]", "r$([char]233)f$([char]233)rence]")
Invoke-Dax 'EVALUATE ROW("ponctualite",[Ponctualite fournisseur],"a commander",[Quantite a commander],"marge",[Marge menacee])'.Replace("Ponctualite ", "Ponctualit$([char]233) ").Replace("Quantite a", "Quantit$([char]233) $([char]224)").Replace("menacee", "menac$([char]233)e")
Invoke-Dax 'EVALUATE SUMMARIZECOLUMNS(Modele[modele],"wape",[WAPE])'
"== RLS : le compte Windows courant n'est pas declare, il ne doit voir AUCUN magasin"
"lignes visibles : " + @(Invoke-Dax 'EVALUATE Magasin' "Roles=Responsable magasin").Count
"== RLS : magasins autorises par la regle pour chaque compte"
foreach ($u in "responsable.ca1@exemple.com", "direction@exemple.com", "inconnu@exemple.com") {
    "$u -> " + (@(Invoke-Dax "EVALUATE FILTER(VALUES(Magasin[magasin_code]), Magasin[magasin_code] IN CALCULATETABLE(VALUES(Securite[magasin_code]), Securite[email] = `"$u`"))") -join " ; ")
}
