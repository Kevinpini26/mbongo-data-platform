with loans as (
    select account_id, count(*) as nb_loans
    from {{ ref('stg_loans') }}
    group by account_id
)

select
    a.account_id,
    a.district_id          as branch_district_id,
    a.statement_frequency,
    a.opened_date,
    h.owner_client_id,
    h.nb_proxies,
    h.card_type,
    coalesce(l.nb_loans, 0) > 0 as has_loan
from {{ ref('stg_accounts') }} a
left join {{ ref('int_account_holders') }} h using (account_id)
left join loans l using (account_id)
