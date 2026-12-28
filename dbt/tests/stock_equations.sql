select * from {{ ref('fait_stock') }}
where cloture <> ouverture + reception - servi or demande <> servi + perdu
   or cloture < 0 or servi < 0 or perdu < 0 or (perdu > 0 and cloture > 0)
