select cast(fournisseur_id as int) as fournisseur_key, nom as fournisseur, proba_retard
from {{ source('raw', 'fournisseur') }}
