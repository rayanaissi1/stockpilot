select
    cast(convert(char(8), [date], 112) as int) as date_key,
    [date]                                     as date_jour,
    d                                          as code_jour_m5,
    wm_yr_wk                                   as semaine_walmart,
    nullif(event_name_1, '')                   as evenement,
    nullif(event_type_1, '')                   as type_evenement,
    snap_CA, snap_TX, snap_WI
from {{ source('raw', 'm5_calendrier') }}
