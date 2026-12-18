-- Score de risque pour les prêts encore en cours (statuts C et D).
create or replace table `{project}.{marts}.mart_loan_risk_scores` as
select
    p.loan_id,
    p.branch_district_id,
    p.status_label,
    p.amount,
    (select prob from unnest(p.predicted_is_default_probs) where label = true) as default_probability
from ml.predict(
    model `{project}.{marts}.loan_default_model`,
    (
        select
            l.*,
            safe_divide(l.total_credit_before, nullif(l.total_debit_before, 0)) as credit_debit_ratio,
            d.avg_salary,
            d.unemployment_rate_96,
            c.age_1999,
            c.gender
        from `{project}.{marts}.fact_loans` l
        left join `{project}.{marts}.dim_district` d on d.district_id = l.branch_district_id
        left join `{project}.{marts}.dim_client` c on c.client_id = l.client_id
        where not l.is_finished
    )
) as p
