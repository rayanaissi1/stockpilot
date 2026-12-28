-- Comptes fictifs, utilises par la RLS de Power BI.
select 'responsable.ca1@exemple.com' as email, 'CA_1' as magasin_code
union all select 'responsable.tx1@exemple.com', 'TX_1'
union all select 'responsable.wi1@exemple.com', 'WI_1'
union all select 'direction@exemple.com', 'CA_1'
union all select 'direction@exemple.com', 'TX_1'
union all select 'direction@exemple.com', 'WI_1'
