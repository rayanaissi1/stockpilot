select
    date_key, date_jour,
    year(date_jour)                                      as annee,
    month(date_jour)                                     as mois,
    datefromparts(year(date_jour), month(date_jour), 1)  as debut_mois,
    -- Lundi de la semaine, independamment du reglage DATEFIRST (1900-01-01 est un lundi)
    dateadd(day, -(datediff(day, '19000101', date_jour) % 7), date_jour) as debut_semaine,
    datediff(day, '19000101', date_jour) % 7 + 1         as jour_semaine,
    evenement, type_evenement, snap_CA, snap_TX, snap_WI
from {{ ref('stg_calendrier') }}
