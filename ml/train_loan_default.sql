-- Modèle de risque de défaut (régression logistique BigQuery ML).
-- Apprentissage sur les prêts terminés uniquement (A = remboursé, B = impayé) :
-- pour les prêts en cours, on ne connaît pas encore l'issue.
-- Toutes les variables décrivent le client AVANT la date du prêt.
create or replace model `{project}.{marts}.loan_default_model`
options (
    model_type = 'logistic_reg',
    input_label_cols = ['is_default'],
    auto_class_weights = true,
    data_split_method = 'random',
    data_split_eval_fraction = 0.25
) as
select
    l.is_default,
    l.amount,
    l.duration_months,
    l.monthly_payment,
    l.nb_tx_before,
    l.avg_balance_before,
    l.min_balance_before,
    l.nb_overdrafts_before,
    safe_divide(l.total_credit_before, nullif(l.total_debit_before, 0)) as credit_debit_ratio,
    d.avg_salary,
    d.unemployment_rate_96,
    c.age_1999,
    c.gender
from `{project}.{marts}.fact_loans` l
left join `{project}.{marts}.dim_district` d on d.district_id = l.branch_district_id
left join `{project}.{marts}.dim_client` c on c.client_id = l.client_id
where l.is_finished
