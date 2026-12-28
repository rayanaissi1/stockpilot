-- Un prix absent signifie "produit pas encore commercialise" : ces jours sont exclus,
-- ils ne doivent pas etre lus comme des jours a zero vente.
select
    c.date_key,
    c.date_jour,
    v.store_id,
    v.item_id,
    v.quantite,
    p.sell_price as prix_vente
from {{ source('raw', 'm5_ventes') }} v
join {{ ref('stg_calendrier') }} c on c.code_jour_m5 = v.d
join {{ source('raw', 'm5_prix') }} p
  on p.store_id = v.store_id and p.item_id = v.item_id and p.wm_yr_wk = c.semaine_walmart
