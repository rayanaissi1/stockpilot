select r.date_commande_key, r.magasin_key, r.produit_key, a.fournisseur_key,
       r.stock_disponible, r.en_commande, r.demande_prevue, r.stock_securite,
       r.quantite_recommandee, r.marge_menacee
from {{ source('raw', 'recommandation') }} r
join {{ ref('dim_date') }} d on d.date_key = r.date_commande_key
join {{ ref('dim_param_appro') }} a
  on a.magasin_key = r.magasin_key and a.produit_key = r.produit_key
 and d.date_jour between a.valide_du and a.valide_au
