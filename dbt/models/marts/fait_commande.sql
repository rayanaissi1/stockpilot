select
    c.scenario_key, c.date_commande_key, c.magasin_key, c.produit_key,
    a.param_key, a.fournisseur_key,
    c.quantite, c.date_prevue, c.date_reelle,
    datediff(day, c.date_prevue, c.date_reelle) as jours_retard,
    case when c.date_reelle <= c.date_prevue then 1 else 0 end as est_a_temps
from {{ source('raw', 'sim_commande') }} c
join {{ ref('dim_date') }} d on d.date_key = c.date_commande_key
join {{ ref('dim_param_appro') }} a
  on a.magasin_key = c.magasin_key and a.produit_key = c.produit_key
 and d.date_jour between a.valide_du and a.valide_au
