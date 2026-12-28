select
    p.origine_key, p.date_key, p.magasin_key, p.produit_key, p.modele_key,
    p.horizon, p.prevision, v.quantite as realise
from {{ source('raw', 'prevision') }} p
join {{ ref('fait_ventes') }} v
  on v.date_key = p.date_key and v.magasin_key = p.magasin_key and v.produit_key = p.produit_key
