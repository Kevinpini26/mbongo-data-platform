select
    safe_cast(client_id as int64)                as client_id,
    upper(trim(cast(gender as string)))          as gender,
    cast(birth_date as date)                     as birth_date,
    safe_cast(district_id as int64)              as district_id
from {{ source('raw', 'client') }}
