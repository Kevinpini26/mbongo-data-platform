-- Un prêt ne peut pas être accordé avant l'ouverture du compte.
select l.loan_id, l.loan_date, a.opened_date
from {{ ref('fact_loans') }} l
join {{ ref('dim_account') }} a using (account_id)
where l.loan_date < a.opened_date
