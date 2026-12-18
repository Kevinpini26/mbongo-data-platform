select
    district_id,
    district_name,
    region,
    inhabitants,
    nb_cities,
    urban_ratio_pct,
    avg_salary,
    unemployment_rate_96,
    entrepreneurs_per_1000,
    crimes_96,
    safe_divide(crimes_96, inhabitants) * 1000 as crimes_per_1000
from {{ ref('stg_districts') }}
