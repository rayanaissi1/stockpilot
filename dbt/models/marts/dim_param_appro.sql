-- SCD type 2 : chaque version est valable de valide_du a valide_au inclus.
-- L'historique vient des dates d'effet de la source, donc la table est reconstructible.
with v as (
    select p.*, lead(date_effet) over (partition by item_id, store_id order by date_effet) as suivante
    from {{ source('raw', 'param_appro') }} p
)
select
    cast(row_number() over (order by v.item_id, v.store_id, v.date_effet) as int) as param_key,
    d.produit_key, m.magasin_key,
    cast(v.fournisseur_id as int) as fournisseur_key,
    cast(v.delai_jours as int)    as delai_jours,
    cast(v.lot as int)            as lot,
    v.date_effet                  as valide_du,
    isnull(dateadd(day, -1, v.suivante), cast('9999-12-31' as date)) as valide_au,
    case when v.suivante is null then 1 else 0 end as est_courant
from v
join {{ ref('dim_produit') }} d on d.produit_code = v.item_id
join {{ ref('dim_magasin') }} m on m.magasin_code = v.store_id
