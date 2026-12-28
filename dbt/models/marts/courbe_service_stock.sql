select periode, politique, parametre, taux_service, stock_moyen, ca_perdu
from {{ source('raw', 'sim_courbe') }}
