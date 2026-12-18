-- Le montant brut est toujours positif ; le signe est porté par signed_amount.
select trans_id, amount
from {{ ref('fact_transactions') }}
where amount < 0
