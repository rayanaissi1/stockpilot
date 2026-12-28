-- Instantane quotidien. Le stock est SEMI-ADDITIF : ne jamais le sommer sur les dates.
select
    s.date_key, s.magasin_key, s.produit_key, s.scenario_key, a.fournisseur_key,
    s.ouverture, s.reception, s.demande, s.servi, s.perdu, s.cloture, s.en_commande,
    cast(s.servi * v.prix_vente as decimal(12,2))                          as ca_servi,
    cast(s.perdu * v.prix_vente as decimal(12,2))                          as ca_perdu,
    cast(s.cloture * v.prix_vente * {{ var('taux_cout') }} as decimal(14,4)) as valeur_stock
from {{ source('raw', 'sim_stock') }} s
join {{ ref('dim_date') }} d on d.date_key = s.date_key
join {{ ref('fait_ventes') }} v
  on v.date_key = s.date_key and v.magasin_key = s.magasin_key and v.produit_key = s.produit_key
join {{ ref('dim_param_appro') }} a
  on a.magasin_key = s.magasin_key and a.produit_key = s.produit_key
 and d.date_jour between a.valide_du and a.valide_au
