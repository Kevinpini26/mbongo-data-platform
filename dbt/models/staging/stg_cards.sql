select
    safe_cast(card_id as int64)                  as card_id,
    safe_cast(disp_id as int64)                  as disp_id,
    lower(trim(type))                            as card_type,
    cast(issued as date)                         as issued_date
from {{ source('raw', 'card') }}
