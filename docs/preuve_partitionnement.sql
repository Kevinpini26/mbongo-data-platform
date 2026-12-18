-- À lancer dans la console BigQuery pour la vidéo et le rapport.
-- Comparer les « octets traités » affichés avant l'exécution.
-- Remplacer VOTRE_PROJET par l'identifiant du projet.

-- Requête A : sans filtre de date, BigQuery lit toutes les partitions.
select operation_type, sum(amount) as total
from `VOTRE_PROJET.mbongo_marts.fact_transactions`
group by operation_type;

-- Requête B : une seule année et un seul district.
-- La partition mensuelle élimine 5 années sur 6,
-- le clustering réduit encore la lecture au district demandé.
select operation_type, sum(amount) as total
from `VOTRE_PROJET.mbongo_marts.fact_transactions`
where trans_date between '1997-01-01' and '1997-12-31'
  and branch_district_id = 1
group by operation_type;
