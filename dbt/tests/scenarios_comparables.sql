-- Les deux politiques affrontent la meme demande et le meme stock initial.
select date_key, magasin_key, produit_key from {{ ref('fait_stock') }}
group by date_key, magasin_key, produit_key
having count(*) <> 2 or min(demande) <> max(demande)
    or (date_key = (select min(date_key) from {{ ref('fait_stock') }}) and min(ouverture) <> max(ouverture))
