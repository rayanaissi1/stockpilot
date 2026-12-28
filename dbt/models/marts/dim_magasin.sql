select cast(row_number() over (order by store_id) as int) as magasin_key,
       store_id as magasin_code, state_id as etat
from (select distinct store_id, state_id from {{ source('raw', 'm5_article') }}) a
