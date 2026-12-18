-- L'âge est calculé au 1er janvier 1999, date de clôture des données.
select
    client_id,
    gender,
    birth_date,
    date_diff(date '1999-01-01', birth_date, year) as age_1999,
    case
        when date_diff(date '1999-01-01', birth_date, year) < 25 then 'moins de 25'
        when date_diff(date '1999-01-01', birth_date, year) < 35 then '25-34'
        when date_diff(date '1999-01-01', birth_date, year) < 50 then '35-49'
        when date_diff(date '1999-01-01', birth_date, year) < 65 then '50-64'
        else '65+'
    end as age_band,
    district_id as home_district_id
from {{ ref('stg_clients') }}
