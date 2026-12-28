{{ config(materialized='incremental', incremental_strategy='append') }}
-- En mode incremental, seules les dates plus recentes que la derniere chargee sont ajoutees.
select
    v.date_key, m.magasin_key, p.produit_key,
    v.quantite, v.prix_vente,
    cast(v.quantite * v.prix_vente as decimal(12,2)) as chiffre_affaires
from {{ ref('stg_ventes') }} v
join {{ ref('dim_produit') }} p on p.produit_code = v.item_id
join {{ ref('dim_magasin') }} m on m.magasin_code = v.store_id
{% if is_incremental() %}
where v.date_key > (select isnull(max(date_key), 0) from {{ this }})
{% endif %}
