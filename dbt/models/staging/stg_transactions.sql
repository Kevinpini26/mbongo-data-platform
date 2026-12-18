-- Une ligne par transaction. Le sens (crédit ou débit) vient du champ `type` :
-- PRIJEM = entrée d'argent, VYDAJ et VYBER = sortie.
select
    safe_cast(trans_id as int64)                 as trans_id,
    safe_cast(account_id as int64)               as account_id,
    cast(date as date)                           as trans_date,
    case upper(trim(type))
        when 'PRIJEM' then 'credit'
        else 'debit'
    end                                          as direction,
    {{ operation_label('operation') }}           as operation_type,
    {{ k_symbol_label('k_symbol') }}             as category,
    safe_cast(amount as float64)                 as amount,
    safe_cast(balance as float64)                as balance_after,
    nullif(trim(cast(bank as string)), '')       as counterparty_bank,
    _ingested_at
from {{ source('raw', 'trans') }}
