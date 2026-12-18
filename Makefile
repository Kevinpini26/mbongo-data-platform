# Plateforme Mbongo : commandes du cycle de vie.
# Tapez `make help` pour la liste.

SHELL := /bin/bash
.DEFAULT_GOAL := help

ifneq (,$(wildcard .env))
include .env
export
endif

IMAGE        ?= mbongo-pipeline:latest
KESTRA_URL   ?= http://localhost:8080
SA_KEY       ?= $(or $(GCP_SA_KEY_FILE),keys/gcp-sa.json)
TF           := terraform -chdir=terraform
TF_VARS      := -var="project_id=$(GCP_PROJECT_ID)" -var="bucket_name=$(GCS_BUCKET)" \
                -var="location=$(GCP_LOCATION)" -var="region=$(GCP_REGION)" \
                -var="credentials_file=../$(SA_KEY)"
DOCKER_ENV   := --env-file .env -e GCP_SA_KEY_B64="$$(base64 -w0 $(SA_KEY))"

.PHONY: help check infra infra-plan infra-destroy build kestra-env up flows down logs \
        run run-local dbt-build dbt-test dbt-docs ml dashboard test lint all clean

help: ## Affiche cette aide
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | \
	  awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-15s\033[0m %s\n", $$1, $$2}'

check: ## Vérifie .env, la clé et les outils
	@test -f .env || (echo "Fichier .env absent : cp .env.example .env" && exit 1)
	@test -f $(SA_KEY) || (echo "Clé absente : $(SA_KEY)" && exit 1)
	@test -n "$(SOURCE_DB_PASSWORD)" || (echo "SOURCE_DB_PASSWORD vide dans .env" && exit 1)
	@command -v docker >/dev/null || (echo "Docker manquant" && exit 1)
	@command -v terraform >/dev/null || (echo "Terraform manquant" && exit 1)
	@echo "Configuration OK pour le projet $(GCP_PROJECT_ID)"

## ---------- Couche 1 : infrastructure ----------
infra-plan: check ## Montre ce que Terraform va créer
	$(TF) init -input=false
	$(TF) plan $(TF_VARS)

infra: check ## Crée le bucket GCS et les 3 datasets BigQuery
	$(TF) init -input=false
	$(TF) apply -auto-approve $(TF_VARS)

infra-destroy: ## Supprime toutes les ressources cloud du projet
	$(TF) destroy $(TF_VARS)

## ---------- Couche 2 : conteneurs et orchestration ----------
build: ## Construit l'image du pipeline (ingestion + dbt)
	docker build -t $(IMAGE) .

kestra-env: check ## Génère .env.kestra (variables ENV_ et secrets SECRET_ en base64)
	@{ \
	  for v in GCP_PROJECT_ID GCP_LOCATION GCS_BUCKET BQ_DATASET_RAW BQ_DATASET_STAGING \
	           BQ_DATASET_MARTS SOURCE_MODE SOURCE_DB_HOST SOURCE_DB_USER SOURCE_DB_NAME \
	           REPLAY_OFFSET_YEARS; do echo "ENV_$$v=$${!v}"; done; \
	  echo "SECRET_GCP_SA_KEY_B64=$$(base64 -w0 $(SA_KEY) | base64 -w0)"; \
	  echo "SECRET_SOURCE_DB_PASSWORD=$$(printf '%s' "$(SOURCE_DB_PASSWORD)" | base64 -w0)"; \
	} > .env.kestra
	@chmod 600 .env.kestra
	@echo ".env.kestra généré"

up: kestra-env build ## Démarre Kestra (http://localhost:8080) et y envoie les flux
	docker compose up -d postgres kestra
	@echo "Attente du démarrage de Kestra..."
	@until curl -s -o /dev/null $(KESTRA_URL); do sleep 5; done
	@sleep 15
	$(MAKE) flows
	@echo "Kestra prêt : $(KESTRA_URL)"

flows: ## (Re)déploie les flux Kestra depuis orchestration/flows
	./scripts/deploy_flows.sh

down: ## Arrête les services
	docker compose --profile dashboard down

logs: ## Journaux de Kestra
	docker compose logs -f kestra

run: ## Lance le flux complet mbongo_backfill dans Kestra
	@curl -sf -u "$(KESTRA_USER):$(KESTRA_PASSWORD)" -X POST \
	  "$(KESTRA_URL)/api/v1/executions/upc.mbongo/mbongo_backfill" -F train_ml=true \
	|| curl -sf -u "$(KESTRA_USER):$(KESTRA_PASSWORD)" -X POST \
	  "$(KESTRA_URL)/api/v1/main/executions/upc.mbongo/mbongo_backfill" -F train_ml=true
	@echo; echo "Exécution lancée : suivez-la dans $(KESTRA_URL)/ui/executions"

run-local: build ## Même pipeline sans Kestra (secours)
	docker run --rm $(DOCKER_ENV) $(IMAGE) python -m mbongo_ingest.run references
	docker run --rm $(DOCKER_ENV) $(IMAGE) python -m mbongo_ingest.run transactions
	docker run --rm $(DOCKER_ENV) $(IMAGE) sh -c "cd /app/dbt && dbt build --full-refresh"

## ---------- Couche 5 : dbt ----------
dbt-build: build ## dbt build (modèles + tests)
	docker run --rm $(DOCKER_ENV) $(IMAGE) sh -c "cd /app/dbt && dbt build"

dbt-test: build ## Lance seulement les tests de qualité dbt
	docker run --rm $(DOCKER_ENV) $(IMAGE) sh -c "cd /app/dbt && dbt test"

dbt-docs: build ## Documentation et graphe de lignage sur http://localhost:8081
	docker run --rm -p 8081:8081 $(DOCKER_ENV) $(IMAGE) \
	  sh -c "cd /app/dbt && dbt docs generate && dbt docs serve --port 8081 --host 0.0.0.0"

ml: build ## Bonus : modèle de risque BigQuery ML
	docker run --rm $(DOCKER_ENV) $(IMAGE) python /app/ml/run_bqml.py

## ---------- Couche 6 : BI ----------
dashboard: ## Tableau de bord sur http://localhost:8501
	docker compose --profile dashboard up -d --build dashboard
	@echo "Tableau de bord : http://localhost:8501"

## ---------- Qualité du code ----------
test: ## Tests unitaires Python
	cd ingestion && python -m pytest -q

lint: ## Ruff + terraform fmt + dbt parse
	ruff check . && ruff format --check .
	terraform -chdir=terraform fmt -check -recursive
	cd dbt && DBT_PROFILES_DIR=. dbt parse --target ci

all: infra up ## Tout en une commande : infra, Kestra, puis lancement du flux
	$(MAKE) run

clean: ## Supprime les fichiers générés localement
	rm -rf dbt/target dbt/logs .env.kestra ingestion/.pytest_cache
