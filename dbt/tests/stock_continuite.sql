-- L'ouverture du jour est la cloture de la veille.
select * from (
    select ouverture, lag(cloture) over (
        partition by scenario_key, magasin_key, produit_key order by date_key) as veille
    from {{ ref('fait_stock') }}
) x where veille is not null and ouverture <> veille
