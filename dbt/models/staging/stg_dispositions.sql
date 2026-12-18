-- OWNER = titulaire du compte, DISPONENT = personne autorisée (mandataire).
select
    safe_cast(disp_id as int64)                  as disp_id,
    safe_cast(client_id as int64)                as client_id,
    safe_cast(account_id as int64)               as account_id,
    case upper(trim(type))
        when 'OWNER' then 'titulaire'
        else 'mandataire'
    end                                          as role
from {{ source('raw', 'disp') }}
