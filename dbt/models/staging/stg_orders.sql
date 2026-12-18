select
    safe_cast(order_id as int64)                 as order_id,
    safe_cast(account_id as int64)               as account_id,
    trim(cast(bank_to as string))                as bank_to,
    safe_cast(account_to as int64)               as account_to,
    safe_cast(amount as float64)                 as amount,
    {{ k_symbol_label('k_symbol') }}             as order_category
from {{ source('raw', 'orders') }}
