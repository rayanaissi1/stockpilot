select date_key, magasin_key, produit_key, scenario_key from {{ ref('fait_stock') }}
group by date_key, magasin_key, produit_key, scenario_key having count(*) > 1
