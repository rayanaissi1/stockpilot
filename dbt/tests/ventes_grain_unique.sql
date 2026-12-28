select date_key, magasin_key, produit_key from {{ ref('fait_ventes') }}
group by date_key, magasin_key, produit_key having count(*) > 1
