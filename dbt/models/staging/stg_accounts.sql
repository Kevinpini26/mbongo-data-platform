select
    safe_cast(account_id as int64)               as account_id,
    safe_cast(district_id as int64)              as district_id,
    {{ frequency_label('frequency') }}           as statement_frequency,
    cast(date as date)                           as opened_date
from {{ source('raw', 'account') }}
