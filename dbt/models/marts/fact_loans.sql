{{
  config(
    cluster_by=['branch_district_id', 'status_code']
  )
}}

-- 682 prêts : table trop petite pour gagner quoi que ce soit avec une partition.
-- On la clusterise seulement, pour les filtres par district et statut.
-- Les indicateurs de comportement sont calculés AVANT la date du prêt, sinon le
-- modèle de prédiction « verrait le futur » (fuite d'information).

with loans as (
    select * from {{ ref('stg_loans') }}
),

history as (
    select
        l.loan_id,
        count(t.trans_id)                                   as nb_tx_before,
        avg(t.balance_after)                                as avg_balance_before,
        min(t.balance_after)                                as min_balance_before,
        countif(t.balance_after < 0)                        as nb_overdrafts_before,
        sum(if(t.direction = 'credit', t.amount, 0))        as total_credit_before,
        sum(if(t.direction = 'debit', t.amount, 0))         as total_debit_before
    from loans l
    left join {{ ref('stg_transactions') }} t
        on t.account_id = l.account_id
       and t.trans_date < l.loan_date
    group by l.loan_id
)

select
    l.loan_id,
    cast(format_date('%Y%m%d', l.loan_date) as int64) as date_key,
    l.loan_date,
    l.account_id,
    acc.owner_client_id                               as client_id,
    acc.branch_district_id,
    l.amount,
    l.duration_months,
    l.monthly_payment,
    l.status_code,
    l.status_label,
    l.is_default,
    l.is_finished,
    h.nb_tx_before,
    h.avg_balance_before,
    h.min_balance_before,
    h.nb_overdrafts_before,
    h.total_credit_before,
    h.total_debit_before
from loans l
left join {{ ref('dim_account') }} acc using (account_id)
left join history h using (loan_id)
