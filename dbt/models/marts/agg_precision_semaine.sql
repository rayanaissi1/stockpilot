-- Agregat pour Power BI : evite d'importer plusieurs millions de lignes de prevision.
select d.debut_semaine as date_semaine, p.magasin_key, p.produit_key, p.modele_key,
       sum(cast(p.prevision as float))                     as prevision,
       sum(p.realise)                                      as realise,
       sum(abs(cast(p.prevision as float) - p.realise))    as erreur_absolue
from {{ ref('fait_prevision') }} p
join {{ ref('dim_date') }} d on d.date_key = p.date_key
where p.horizon <= 7
group by d.debut_semaine, p.magasin_key, p.produit_key, p.modele_key
