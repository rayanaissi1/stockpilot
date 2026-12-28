select a.n, b.n as n_mart from (select count(*) n from {{ source('raw', 'sim_stock') }}) a
cross join (select count(*) n from {{ ref('fait_stock') }}) b where a.n <> b.n
