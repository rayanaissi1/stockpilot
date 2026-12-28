-- Le total de l'entrepot doit etre celui des fichiers M5.
select a.q as source, b.q as entrepot
from (select sum(quantite) q from {{ source('raw', 'm5_ventes') }}) a
cross join (select sum(quantite) q from {{ ref('fait_ventes') }}) b
where a.q <> b.q
