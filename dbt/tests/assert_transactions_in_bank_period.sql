-- Aucune transaction ne doit sortir de la période d'activité connue de la banque.
select trans_id, trans_date
from {{ ref('fact_transactions') }}
where trans_date < date '{{ var("first_date") }}'
   or trans_date > date '{{ var("last_date") }}'
