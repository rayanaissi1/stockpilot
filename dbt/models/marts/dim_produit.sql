select cast(row_number() over (order by item_id) as int) as produit_key,
       item_id as produit_code, dept_id as departement, cat_id as categorie
from (select distinct item_id, dept_id, cat_id from {{ source('raw', 'm5_article') }}) a
