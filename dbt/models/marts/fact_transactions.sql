{{
  config(
    materialized='incremental',
    incremental_strategy='insert_overwrite',
    partition_by={
      'field': 'trans_date',
      'data_type': 'date',
      'granularity': 'month'
    },
    cluster_by=['branch_district_id', 'operation_type', 'account_id'],
    on_schema_change='append_new_columns'
  )
}}

-- Table de faits principale : une ligne par transaction.
-- Partition mensuelle : les écrans du tableau de bord filtrent toujours sur une
-- période, BigQuery ne lit alors que les mois demandés.
-- Clustering : région/district puis type d'opération puis compte, l'ordre des
-- filtres les plus fréquents.

with tx as (
    select * from {{ ref('stg_transactions') }}
    {% if is_incremental() %}
    -- on ne recalcule que les mois touchés par la dernière ingestion
    where date_trunc(trans_date, month) in (
        select distinct date_trunc(trans_date, month)
        from {{ ref('stg_transactions') }}
        where _ingested_at > (select max(_loaded_at) from {{ this }})
    )
    {% endif %}
)

select
    tx.trans_id,
    cast(format_date('%Y%m%d', tx.trans_date) as int64)        as date_key,
    tx.trans_date,
    tx.account_id,
    acc.owner_client_id                                         as client_id,
    acc.branch_district_id,
    tx.direction,
    tx.operation_type,
    tx.category,
    tx.amount,
    if(tx.direction = 'credit', tx.amount, -tx.amount)          as signed_amount,
    tx.balance_after,
    tx.balance_after < 0                                        as is_overdrawn,
    tx.counterparty_bank,
    tx._ingested_at                                             as _loaded_at
from tx
left join {{ ref('dim_account') }} acc using (account_id)
