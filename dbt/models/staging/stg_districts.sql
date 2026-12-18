-- Districts : la base garde les noms de colonnes d'origine (a2 à a16).
-- Quelques valeurs manquent dans la source ('?'), d'où les safe_cast.
select
    safe_cast(district_id as int64)              as district_id,
    trim(cast(a2 as string))                     as district_name,
    trim(cast(a3 as string))                     as region,
    safe_cast(a4 as int64)                       as inhabitants,
    safe_cast(a9 as int64)                       as nb_cities,
    safe_cast(a10 as float64)                    as urban_ratio_pct,
    safe_cast(a11 as float64)                    as avg_salary,
    safe_cast(a12 as float64)                    as unemployment_rate_95,
    safe_cast(a13 as float64)                    as unemployment_rate_96,
    safe_cast(a14 as float64)                    as entrepreneurs_per_1000,
    safe_cast(a15 as float64)                    as crimes_95,
    safe_cast(a16 as float64)                    as crimes_96
from {{ source('raw', 'district') }}
