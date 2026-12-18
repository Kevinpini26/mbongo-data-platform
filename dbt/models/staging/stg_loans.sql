select
    safe_cast(loan_id as int64)                  as loan_id,
    safe_cast(account_id as int64)               as account_id,
    cast(date as date)                           as loan_date,
    safe_cast(amount as float64)                 as amount,
    safe_cast(duration as int64)                 as duration_months,
    safe_cast(payments as float64)               as monthly_payment,
    upper(trim(status))                          as status_code,
    case upper(trim(status))
        when 'A' then 'termine_rembourse'
        when 'B' then 'termine_impaye'
        when 'C' then 'en_cours_sans_retard'
        when 'D' then 'en_cours_en_retard'
    end                                          as status_label,
    upper(trim(status)) in ('B', 'D')            as is_default,
    upper(trim(status)) in ('A', 'B')            as is_finished
from {{ source('raw', 'loan') }}
