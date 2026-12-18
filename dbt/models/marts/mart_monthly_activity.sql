{{ config(partition_by={'field': 'month_start', 'data_type': 'date', 'granularity': 'year'},
          cluster_by=['region', 'operation_type']) }}

-- Table d'agrégats pour le tableau de bord : lecture rapide et peu coûteuse.
select
    date_trunc(f.trans_date, month)             as month_start,
    d.region,
    d.district_name,
    f.operation_type,
    f.direction,
    count(*)                                    as nb_transactions,
    count(distinct f.account_id)                as nb_active_accounts,
    sum(f.amount)                               as total_amount,
    sum(f.signed_amount)                        as net_flow,
    avg(f.amount)                               as avg_amount,
    countif(f.is_overdrawn)                     as nb_overdrawn_tx
from {{ ref('fact_transactions') }} f
left join {{ ref('dim_district') }} d
    on d.district_id = f.branch_district_id
group by 1, 2, 3, 4, 5
