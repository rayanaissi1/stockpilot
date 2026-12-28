select produit_key, magasin_key from {{ ref('dim_param_appro') }}
group by produit_key, magasin_key having sum(est_courant) <> 1
