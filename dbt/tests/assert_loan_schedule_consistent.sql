{{ config(severity='warn') }}
-- Contrôle métier : mensualité x durée doit retomber sur le montant prêté
-- (tolérance de 1 % pour les arrondis de la banque).
select loan_id, amount, monthly_payment, duration_months
from {{ ref('fact_loans') }}
where abs(monthly_payment * duration_months - amount) > 0.01 * amount
