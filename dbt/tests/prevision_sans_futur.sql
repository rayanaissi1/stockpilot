-- Une prevision porte toujours sur une date posterieure a son origine.
select * from {{ ref('fait_prevision') }} where date_key <= origine_key or prevision < 0
