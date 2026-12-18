-- Calendrier couvrant toute l'activité de la banque (1993 à 1998).
with days as (
    select day
    from unnest(generate_date_array(
        date('{{ var("first_date") }}'), date('{{ var("last_date") }}')
    )) as day
)

select
    cast(format_date('%Y%m%d', day) as int64)          as date_key,
    day                                                 as full_date,
    extract(year from day)                              as year,
    extract(quarter from day)                           as quarter,
    extract(month from day)                             as month,
    case extract(month from day)
        when 1 then 'janvier' when 2 then 'février' when 3 then 'mars'
        when 4 then 'avril' when 5 then 'mai' when 6 then 'juin'
        when 7 then 'juillet' when 8 then 'août' when 9 then 'septembre'
        when 10 then 'octobre' when 11 then 'novembre' else 'décembre'
    end                                                 as month_name,
    date_trunc(day, month)                              as month_start,
    extract(dayofweek from day)                         as day_of_week,
    extract(dayofweek from day) in (1, 7)               as is_weekend
from days
