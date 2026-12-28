select s.date_key from {{ ref('fait_stock') }} s
join {{ ref('fait_ventes') }} v
  on v.date_key = s.date_key and v.magasin_key = s.magasin_key and v.produit_key = s.produit_key
where s.demande <> v.quantite
