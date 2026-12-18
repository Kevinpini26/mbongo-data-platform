<p align="center"><img src="docs/logo_upc.jpg" alt="Université Protestante au Congo" width="120"></p>

# Mbongo : plateforme de données bancaires de bout en bout

> Capstone Big Data & Data Engineering, Master Big Data Analytics, FASI / Université Protestante au Congo, 2026.
> Titulaire : Professeur Mukenze N.J. Secteur attribué au groupe : **Banque**.

*Mbongo* veut dire « argent » en lingala. Le nom nous a paru juste pour une plateforme qui suit l'argent d'une banque, du guichet jusqu'au tableau de bord du comité de crédit.

![Architecture](docs/architecture.png)

## Sommaire

1. [Le problème métier](#1-le-problème-métier)
2. [Le jeu de données](#2-le-jeu-de-données)
3. [Architecture](#3-architecture)
4. [Choix technologiques](#4-choix-technologiques)
5. [Modèle de données et optimisation BigQuery](#5-modèle-de-données-et-optimisation-bigquery)
6. [Qualité des données](#6-qualité-des-données)
7. [Tableau de bord](#7-tableau-de-bord)
8. [Reproduire le projet pas à pas](#8-reproduire-le-projet-pas-à-pas)
9. [Sécurité](#9-sécurité)
10. [Bonus](#10-bonus)
11. [Limites et suites possibles](#11-limites-et-suites-possibles)
12. [Équipe, sources et attribution](#12-équipe-sources-et-attribution)

---

## 1. Le problème métier

À Kinshasa, on voit le même tableau d'une agence à l'autre. Les relevés sortent du système central une fois par mois, souvent en Excel. L'analyste du crédit recolle les morceaux à la main et la direction découvre un district en difficulté avec trois mois de retard. Ce n'est pas une question de volonté : l'information existe, elle n'est simplement pas rassemblée au même endroit.

Nous avons donc posé la question suivante :

**Comment une banque de détail peut-elle suivre chaque mois l'activité de ses agences et repérer tôt les zones et les clients où le risque de non-remboursement monte ?**

Trois personnes doivent pouvoir y répondre seules, sans passer par l'équipe informatique : le directeur commercial, le responsable du risque de crédit et le chef d'agence.

### Indicateurs suivis (KPIs)

| Indicateur | Définition | Pour qui |
|---|---|---|
| Volume mensuel de transactions | nombre et montant des opérations par mois | direction commerciale |
| Flux net | entrées moins sorties d'argent, par région | direction financière |
| Répartition par type d'opération | retraits carte, dépôts, virements, opérations internes | chefs d'agence |
| Taux de défaut | prêts au statut B (terminé impayé) ou D (en cours, en retard) sur le total des prêts | risque de crédit |
| Montant à risque | somme des prêts en défaut, par district | risque de crédit |
| Probabilité de défaut des prêts en cours | score du modèle BigQuery ML | risque de crédit |

## 2. Le jeu de données

Nous utilisons la base **PKDD'99 Financial**, souvent appelée « jeu Berka ». Il s'agit des données réelles, anonymisées, d'une banque tchèque, publiées en 1999 pour un concours de fouille de données. Ce n'est pas le jeu des taxis de New York.

Nous l'avons choisie après en avoir écarté d'autres. Les jeux bancaires de Kaggle sont souvent simulés, ou ne contiennent qu'une table. Ici, on a une vraie base relationnelle de banque, avec ses clients, ses comptes et ses prêts, comme celle qu'on trouverait derrière le logiciel d'une banque de la Gombe.

| Table | Contenu | Lignes (environ) |
|---|---|---|
| `trans` | transactions | 1 056 000 |
| `order` | ordres permanents | 6 500 |
| `client` | clients | 5 400 |
| `disp` | lien client et compte (titulaire ou mandataire) | 5 400 |
| `account` | comptes | 4 500 |
| `card` | cartes bancaires | 900 |
| `loan` | prêts et statut de remboursement | 682 |
| `district` | 77 districts avec salaire moyen, chômage, criminalité | 77 |

Le jeu remplit les conditions du guide :

- **Volume** : un peu plus d'un million de lignes, dont la table des transactions qui grossit chaque mois.
- **Dimension temporelle** : chaque transaction, prêt, compte et carte est daté, de janvier 1993 à décembre 1998.
- **Variables catégorielles et quantitatives** : type d'opération, catégorie, région, type de carte, statut du prêt d'un côté ; montants, soldes, durées, salaires, taux de chômage de l'autre.

**Pourquoi c'est utile pour la RDC.** Le schéma de cette banque ressemble beaucoup à celui d'une institution congolaise : des comptes, des retraits en espèces très fréquents, des virements, des prêts aux particuliers et des agences réparties sur un territoire inégal. Le pipeline ne dépend d'aucune particularité tchèque. Pour l'appliquer à une banque de Kinshasa, il suffit de changer la connexion source et les libellés de la couche staging. Les montants restent en couronnes tchèques (CZK), puisque ce sont les données d'origine.

### Accès à la source

La base est hébergée sur un serveur MariaDB public de l'Université technique de Prague (`relational.fel.cvut.cz`), avec un compte invité en lecture seule. Ce montage nous place dans la situation d'un vrai projet : on ne télécharge pas un CSV une fois pour toutes, on se connecte à la base opérationnelle de la banque et on en extrait les données à intervalles réguliers.

Si le serveur ne répond pas le jour de la démonstration, le mode `SOURCE_MODE=csv` lit le même contenu depuis `data/raw/`.

## 3. Architecture

Le pipeline suit les six couches demandées.

| Couche | Rôle | Outil |
|---|---|---|
| 1. Infrastructure | crée le bucket et les datasets, lance les services | Terraform, Docker Compose, Makefile |
| 2. Ingestion et orchestration | extrait la base source mois par mois, avec reprises automatiques | Kestra, Python |
| 3. Data Lake | stocke la donnée brute (Bronze) | Google Cloud Storage, Parquet |
| 4. Data Warehouse | stockage analytique partitionné et clusterisé | BigQuery |
| 5. Analytics engineering | schéma en étoile, tests, lignage | dbt |
| 6. Restitution | tableau de bord interactif | Streamlit |

### Le chemin d'une transaction

```mermaid
flowchart LR
    A[(MariaDB<br/>banque source)] -->|Python, un mois à la fois| B[Parquet<br/>gs://bucket/bronze/trans/year=1997/month=03]
    B -->|load job BigQuery| C[(mbongo_raw.trans<br/>partition mensuelle)]
    C -->|dbt staging| D[stg_transactions]
    D -->|dbt marts| E[fact_transactions]
    E --> F[mart_monthly_activity]
    F --> G[Streamlit]
    K{{Kestra}} -.orchestre.-> A
    K -.-> C
    K -.-> D
```

### Deux flux Kestra

**`mbongo_backfill`** charge toute l'histoire de la banque en une exécution : les sept tables de référence, puis 72 mois de transactions, puis `dbt build`, puis le modèle de risque. Les dates de début et de fin sont des paramètres, ce qui permet de relancer une seule année.

**`mbongo_monthly`** tourne le 1er de chaque mois à 6 h, heure de Kinshasa. Comme la banque a fermé ses livres fin 1998, on rejoue le calendrier avec un décalage de 28 ans : en décembre 2026, le flux charge novembre 1998. C'est une simulation, et nous la présentons comme telle, mais elle montre le comportement attendu en production : un petit lot par mois, puis une mise à jour incrémentale de dbt.

### Idempotence et reprises

On peut relancer un flux autant de fois qu'on veut sans créer de doublons. Trois mécanismes y contribuent :

- le chemin du fichier Parquet est fixé par le mois (`bronze/trans/year=1997/month=03/trans_1997_03.parquet`) : une relance écrase le même objet ;
- dans BigQuery, on efface d'abord les lignes du mois, puis on les recharge ;
- les tables de référence sont remplacées en entier (`WRITE_TRUNCATE`).

Chaque tâche Kestra a une politique de reprise. L'ingestion réessaie quatre fois avec un délai qui double (30 s, 1 min, 2 min...) ; dbt réessaie deux fois. La source est un serveur public situé à Prague : une coupure réseau en pleine extraction ne doit pas faire échouer tout le pipeline.

## 4. Choix technologiques

**Google Cloud plutôt qu'AWS.** BigQuery n'a pas de serveur à gérer et l'essai gratuit couvre largement notre volume. dbt et Looker Studio s'y branchent sans effort.

**Kestra plutôt qu'Airflow.** Un flux Kestra est un fichier YAML lisible par quelqu'un qui n'écrit pas de Python. Le serveur tient dans un seul conteneur, avec Postgres à côté. Airflow demande un scheduler, un webserver et des workers séparés, ce qui pèse lourd sur un ordinateur portable d'étudiant.

**Une image Docker unique pour le pipeline.** L'ingestion Python et le projet dbt sont dans la même image, `mbongo-pipeline`. Kestra la lance pour chaque tâche. Le code qui tourne dans Kestra est donc exactement celui qu'on teste à la main avec `make run-local`.

**Parquet.** Le format est colonnaire, compressé et typé. Une date reste une date entre Python et BigQuery, sans conversion à refaire.

**Batch mensuel plutôt que streaming.** Une banque arrête ses comptes chaque mois et le comité de crédit se réunit au même rythme. Un flux Kafka aurait été plus impressionnant en démo, mais il n'aurait pas répondu mieux à la question posée.

**Streamlit.** Le tableau de bord est du code Python versionné dans le dépôt, donc relu, testé et reproductible. Looker Studio reste possible : il suffit de le brancher sur `mbongo_marts`.

## 5. Modèle de données et optimisation BigQuery

### Trois datasets

| Dataset | Contenu | Matérialisation |
|---|---|---|
| `mbongo_raw` | tables telles que chargées depuis le lac | tables |
| `mbongo_staging` | `stg_*` (nettoyage, typage, traduction des codes tchèques) et `int_account_holders` | vues |
| `mbongo_marts` | faits, dimensions, agrégats, modèle ML | tables |

### Schéma en étoile

```mermaid
erDiagram
    dim_date ||--o{ fact_transactions : date_key
    dim_account ||--o{ fact_transactions : account_id
    dim_district ||--o{ fact_transactions : branch_district_id
    dim_client ||--o{ fact_transactions : client_id
    dim_date ||--o{ fact_loans : date_key
    dim_account ||--o{ fact_loans : account_id
    dim_district ||--o{ fact_loans : branch_district_id
    dim_client ||--o{ dim_account : owner_client_id
```

Les codes de la banque sont en tchèque (`PRIJEM`, `VYBER KARTOU`, `SANKC. UROK`...). La couche staging les remplace par des libellés français : `credit`, `retrait_carte`, `penalite_solde_negatif`. Un analyste de Kinshasa n'a pas à apprendre le tchèque pour lire le tableau de bord.

`fact_loans` contient aussi le comportement du compte **avant** la date du prêt : solde moyen, solde minimum, nombre de découverts, total des entrées et des sorties. On ne prend rien après l'octroi, sinon le modèle de risque « connaîtrait l'avenir ». La documentation du jeu signale ce piège : en ignorant la date du prêt, un simple test sur le solde minimum sépare parfaitement les bons et les mauvais dossiers, ce qui ne veut rien dire.

### Partitionnement et clustering, et pourquoi

| Table | Partition | Clustering | Raison |
|---|---|---|---|
| `mbongo_raw.trans` | mois, sur `date` | `account_id` | le chargement remplace un mois à la fois ; la partition rend l'effacement du mois peu coûteux |
| `fact_transactions` | mois, sur `trans_date` | `branch_district_id`, `operation_type`, `account_id` | toutes les questions métier commencent par une période, puis une zone, puis un type d'opération |
| `mart_monthly_activity` | année, sur `month_start` | `region`, `operation_type` | table d'agrégats lue par le tableau de bord, avec les mêmes filtres |
| `fact_loans` | aucune | `branch_district_id`, `status_code` | 682 lignes : une partition coûterait plus qu'elle ne rapporterait |

Pourquoi le mois et pas le jour ? Avec six ans de données, une partition journalière donnerait près de 2 200 partitions d'environ 480 lignes chacune. BigQuery déconseille les partitions aussi petites, et personne n'analyse le crédit à la journée. Au mois, on obtient 72 partitions d'environ 15 000 lignes.

L'ordre du clustering suit l'ordre des filtres dans le tableau de bord. Une requête sur « Prague, retraits par carte, 1997 » ne lit alors qu'une partie des blocs. Pour le vérifier, il suffit de lancer la même requête avec et sans filtre de période, puis de comparer les « octets traités » dans la console BigQuery. Nous avons placé les deux captures dans `docs/`.

`fact_transactions` est **incrémentale** (`insert_overwrite`). Lors d'un passage mensuel, dbt ne recalcule que les mois touchés par la dernière ingestion, au lieu de reconstruire le million de lignes.

## 6. Qualité des données

`dbt build` exécute **57 tests** après la construction de chaque modèle. Si un test bloquant échoue, la suite du pipeline s'arrête et Kestra marque l'exécution en échec.

- **unique / not_null** sur toutes les clés (transaction, compte, client, prêt, carte, district, date) ;
- **relationships** entre chaque fait et ses dimensions, et entre les tables de staging ;
- **accepted_values** sur les codes métier (sens de l'opération, statut de prêt, type de carte, fréquence des relevés, genre) ;
- **tests maison** dans `dbt/tests/` :
  - aucune transaction hors de la période 1993 à 1998 ;
  - aucun montant brut négatif (le signe est porté par `signed_amount`) ;
  - aucun prêt accordé avant l'ouverture du compte ;
  - mensualité multipliée par la durée égale au montant prêté, à 1 % près (en avertissement seulement, car c'est une règle métier et non une contrainte technique).

Le lignage est généré par `make dbt-docs` et s'ouvre sur `http://localhost:8081`. Le tableau de bord y figure comme *exposure*, ce qui permet de voir de quelles tables il dépend.

## 7. Tableau de bord

Le tableau de bord se lance avec `make dashboard` et s'ouvre sur `http://localhost:8501`. Il présente :

- une rangée de filtres : période, régions, types d'opération ;
- quatre chiffres clés : transactions, montant total, flux net, taux de défaut ;
- **une vue dans le temps** : entrées et sorties d'argent par mois, avec infobulle ;
- **deux vues par catégorie** : montant par type d'opération et taux de défaut par région ;
- les dix districts les plus exposés, avec leur chômage et leur salaire moyen ;
- les prêts en cours à surveiller, notés par le modèle BigQuery ML ;
- le tableau des données agrégées, pour qui préfère les chiffres aux graphiques.

### Ce que disent les données

Ces chiffres sortent de notre pipeline, exécuté sur l'ensemble des 1 056 320 transactions.

**La banque grandit vite.** On compte 28 205 transactions en 1993 et 322 277 en 1998, soit environ onze fois plus. Les montants suivent : de 204 millions à 1,9 milliard de couronnes par an.

**L'espèce domine.** Les retraits au guichet représentent 434 918 opérations pour 2,34 milliards de CZK, loin devant les virements. Les retraits par carte restent marginaux (8 036 opérations). C'est un profil qu'on retrouve à Kinshasa, où le cash reste roi.

**Le risque n'est pas réparti de la même façon partout.** Sur 682 prêts, 76 sont en défaut (11,1 %). La Bohême de l'Ouest (15,8 %) et la Moravie du Nord (15,4 %) sont les plus exposées. La Bohême du Nord est presque épargnée : 1 défaut sur 61 prêts.

**Le compte prévient avant le prêt.** Les clients en retard de paiement (statut D) avaient, avant l'octroi de leur prêt, un solde minimum moyen de -1 157 CZK et 2,6 découverts en moyenne. Chez les bons payeurs en cours (statut C), ce solde minimum est positif (+851 CZK) et il n'y a aucun découvert. C'est précisément le signal que le modèle BigQuery ML exploite.

Pour une URL publique, le même code se déploie sur Streamlit Community Cloud (voir l'étape 8.7).

## 8. Reproduire le projet pas à pas

Prévu pour Linux (Ubuntu) ou Windows avec WSL2. Le premier chargement complet prend un certain temps, car il lit plus d'un million de lignes à distance.

### 8.1 Prérequis

- Docker et Docker Compose v2
- Terraform 1.5 ou plus récent
- `make`, `git`, `curl`
- Un compte Google Cloud **avec facturation activée** (l'essai gratuit de 300 $ suffit). Le mode « bac à sable » de BigQuery sans facturation refuse les requêtes `DELETE` utilisées pour l'idempotence.

### 8.2 Compte de service

1. Dans la console GCP, créez un projet, puis **IAM > Comptes de service > Créer**, avec le nom `mbongo-pipeline`.
2. Donnez-lui les rôles listés dans `config/service_account_roles.txt`.
3. Créez une clé JSON et enregistrez-la sous `keys/gcp-sa.json`. Le dossier `keys/` est ignoré par git.

### 8.3 Configuration

```bash
git clone https://github.com/Kevinpini26/mbongo-data-platform.git
cd mbongo-data-platform
cp .env.example .env
```

Dans `.env`, renseignez `GCP_PROJECT_ID`, `GCS_BUCKET` (un nom unique au monde) et `SOURCE_DB_PASSWORD`. Le mot de passe du compte invité est publié sur la page du jeu de données : https://relational.fel.cvut.cz/dataset/Financial

Vérifiez ensuite que tout est en place :

```bash
make check
```

### 8.4 Infrastructure

```bash
make infra-plan   # pour voir ce qui sera créé
make infra        # bucket GCS + datasets mbongo_raw, mbongo_staging, mbongo_marts
```

### 8.5 Orchestrateur et premier chargement

```bash
make up           # construit l'image du pipeline, démarre Postgres et Kestra
make run          # lance le flux mbongo_backfill
```

Ouvrez http://localhost:8080 (identifiants `KESTRA_USER` / `KESTRA_PASSWORD` du `.env`), menu **Executions**, pour suivre les tâches en direct. `make up` envoie aussi les flux du dossier `orchestration/flows/` à Kestra. Après une modification d'un flux, `make flows` le redéploie.

Une seule commande enchaîne tout : `make all`.

Si Kestra pose problème, `make run-local` exécute exactement le même pipeline directement avec Docker.

### 8.6 Tests et documentation dbt

```bash
make dbt-test     # tests de qualité seuls
make dbt-docs     # lignage sur http://localhost:8081
```

### 8.7 Tableau de bord

En local :

```bash
make dashboard    # http://localhost:8501
```

En ligne (Streamlit Community Cloud) :

1. Créez un second compte de service en lecture seule (rôles en bas de `config/service_account_roles.txt`).
2. Sur share.streamlit.io, créez une application pointant vers `dashboard/app.py`.
3. Dans **Settings > Secrets**, collez le contenu de `dashboard/.streamlit/secrets.toml.example`, rempli avec la clé du compte lecteur.

### 8.8 Tout supprimer

```bash
make down
make infra-destroy
```

### Commandes disponibles

`make help` affiche la liste. Les principales : `check`, `infra`, `up`, `run`, `run-local`, `dbt-build`, `dbt-test`, `dbt-docs`, `ml`, `dashboard`, `test`, `lint`, `down`, `infra-destroy`.

### Comment nous avons testé le pipeline

Le script `tests_e2e/run_local_pipeline.py` fait tourner toute la chaîne sur les fichiers d'origine de la banque, sans compte cloud. Cloud Storage est remplacé par un dossier local, et BigQuery par DuckDB : le SQL des modèles est traduit à la volée avec sqlglot.

Il vérifie que :
- les 72 fichiers Parquet mensuels ont exactement le même schéma ;
- relancer un mois ne crée aucun doublon ;
- les 17 modèles dbt se construisent ;
- les 57 tests passent.

GitHub Actions le relance à chaque push. Un second workflow construit l'image Docker, démarre Kestra avec Docker Compose et contrôle que les deux flux sont bien chargés.

```bash
git clone --depth 1 https://github.com/ldaniel/R_Bank_Berka /tmp/berka
pip install -r ingestion/requirements.txt -r tests_e2e/requirements.txt
python tests_e2e/run_local_pipeline.py --data /tmp/berka/data
```

## 9. Sécurité

- Aucune clé ni aucun mot de passe dans le dépôt. `.env`, `.env.kestra`, `keys/`, `terraform.tfvars` et `secrets.toml` sont dans `.gitignore`.
- `.env.example` ne contient que des valeurs d'exemple.
- Dans Kestra, la clé GCP et le mot de passe de la base passent par le mécanisme de secrets (`SECRET_*`), jamais en clair dans les flux YAML.
- Dans le conteneur, la clé est écrite dans un fichier temporaire lisible par son seul propriétaire, et l'image tourne avec un utilisateur non administrateur.
- Le bucket refuse tout accès public (`public_access_prevention = enforced`).
- Le tableau de bord en ligne utilise un compte séparé, en lecture seule sur les marts.
- GitHub Actions lance Gitleaks à chaque push pour détecter un secret oublié.

## 10. Bonus

| Élément | Où |
|---|---|
| CI/CD GitHub Actions : ruff, pytest, `dbt parse`, `terraform validate`, pipeline de bout en bout, démarrage réel de Kestra, Gitleaks | `.github/workflows/` |
| 13 tests unitaires pytest, plus un test de bout en bout sur les vraies données (DuckDB) | `ingestion/tests/`, `tests_e2e/` |
| Makefile qui couvre tout le cycle de vie | `Makefile` |
| Modèle de prédiction BigQuery ML : régression logistique sur le risque de défaut | `ml/`, tâche `train_risk_model` du flux |

Le modèle apprend sur les prêts terminés (remboursés ou impayés), avec des poids de classe automatiques, car les prêts en défaut ne représentent qu'environ un prêt sur neuf. Il note ensuite les prêts encore en cours. Les métriques (précision, rappel, AUC) s'affichent dans les journaux Kestra de la tâche `bqml`.

## 11. Limites et suites possibles

Les données datent des années 1990 et viennent d'une banque européenne. Les comportements d'une clientèle de Kinshasa, où le mobile money pèse lourd, seront différents. Le modèle de risque n'apprend que sur quelques centaines de prêts terminés : il sert à illustrer la démarche, pas à décider d'un crédit.

Pour la suite, nous voyons trois pistes :

1. brancher une seconde source de type mobile money (Airtel Money, M-Pesa, Orange Money) et la rapprocher des comptes ;
2. ajouter une table des taux de change publiés par la Banque Centrale du Congo pour afficher les montants en francs congolais et en dollars ;
3. passer l'ingestion des transactions en flux continu (Redpanda) le jour où la source le permettra.

## 12. Équipe, sources et attribution

**Groupe Banque**, Master Big Data Analytics, UPC 2026

| Membre | Rôle principal |
|---|---|
| PINI MPANZA Kevin | architecture, ingestion, orchestration Kestra |
| OTSHUDI EDIKA Dieu le Veut | infrastructure Terraform, dbt et qualité des données |
| NIMI KUMBU Tychique | tableau de bord, documentation et vidéo |

**Données**

- Berka, P. (1999). *Guide to the Financial Data Set*. PKDD'99 Discovery Challenge.
- Motl, J. et Schulte, O. (2015). *The CTU Prague Relational Learning Repository*. arXiv:1511.03086. Base hébergée sur https://relational.fel.cvut.cz/dataset/Financial

**Code.** Tout le code de ce dépôt a été écrit pour ce projet. Les modèles de configuration suivent la documentation officielle de chaque outil (Kestra, dbt-bigquery, fournisseur Google de Terraform, Streamlit), citée ci-dessous. Le projet exemple du cours (NYC Taxi) nous a servi de repère pour la structure du dépôt, sans reprise de code.

- Kestra : https://kestra.io/docs
- dbt BigQuery : https://docs.getdbt.com/reference/resource-configs/bigquery-configs
- Terraform Google Provider : https://registry.terraform.io/providers/hashicorp/google/latest/docs
- Streamlit : https://docs.streamlit.io
