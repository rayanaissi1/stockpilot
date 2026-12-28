select a.param_key from {{ ref('dim_param_appro') }} a
join {{ ref('dim_param_appro') }} b
  on a.produit_key = b.produit_key and a.magasin_key = b.magasin_key and a.param_key <> b.param_key
 and a.valide_du <= b.valide_au and b.valide_du <= a.valide_au
