-- Risque de crédit par district, croisé avec le contexte économique.
select
    d.district_id,
    d.district_name,
    d.region,
    d.avg_salary,
    d.unemployment_rate_96,
    d.crimes_per_1000,
    count(l.loan_id)                                   as nb_loans,
    countif(l.is_default)                              as nb_defaults,
    safe_divide(countif(l.is_default), count(l.loan_id)) as default_rate,
    sum(l.amount)                                      as total_lent,
    sum(if(l.is_default, l.amount, 0))                 as amount_at_risk
from {{ ref('dim_district') }} d
left join {{ ref('fact_loans') }} l
    on l.branch_district_id = d.district_id
group by 1, 2, 3, 4, 5, 6
