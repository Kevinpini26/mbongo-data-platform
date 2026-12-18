# Infrastructure de la plateforme Mbongo :
# un bucket GCS pour le Data Lake et trois datasets BigQuery.

locals {
  labels = {
    projet  = "mbongo"
    cours   = "big-data-upc"
    secteur = "banque"
  }
}

# Les API nécessaires. disable_on_destroy = false évite de couper l'API
# pour d'autres projets du même compte au moment du destroy.
resource "google_project_service" "apis" {
  for_each = toset([
    "storage.googleapis.com",
    "bigquery.googleapis.com",
  ])
  project            = var.project_id
  service            = each.value
  disable_on_destroy = false
}

# ---------- Data Lake (couche Bronze) ----------
resource "google_storage_bucket" "data_lake" {
  name                        = var.bucket_name
  location                    = var.location
  storage_class               = "STANDARD"
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
  force_destroy               = var.force_destroy
  labels                      = local.labels

  versioning {
    enabled = true
  }

  # Les anciennes versions d'un fichier écrasé (relance d'un mois) partent après 30 jours.
  lifecycle_rule {
    condition {
      days_since_noncurrent_time = 30
    }
    action {
      type = "Delete"
    }
  }

  # Les fichiers Bronze vieux de 90 jours passent en stockage moins cher.
  lifecycle_rule {
    condition {
      age = 90
    }
    action {
      type          = "SetStorageClass"
      storage_class = "NEARLINE"
    }
  }

  depends_on = [google_project_service.apis]
}

# ---------- Data Warehouse ----------
resource "google_bigquery_dataset" "raw" {
  dataset_id                 = var.dataset_raw
  friendly_name              = "Mbongo - brut"
  description                = "Tables brutes chargées depuis le Data Lake (Parquet)."
  location                   = var.location
  delete_contents_on_destroy = var.force_destroy
  labels                     = local.labels
  depends_on                 = [google_project_service.apis]
}

resource "google_bigquery_dataset" "staging" {
  dataset_id                 = var.dataset_staging
  friendly_name              = "Mbongo - staging"
  description                = "Vues dbt de nettoyage et de typage (stg_, int_)."
  location                   = var.location
  delete_contents_on_destroy = var.force_destroy
  labels                     = local.labels
  depends_on                 = [google_project_service.apis]
}

resource "google_bigquery_dataset" "marts" {
  dataset_id                 = var.dataset_marts
  friendly_name              = "Mbongo - marts"
  description                = "Schéma en étoile : faits, dimensions et agrégats pour la BI."
  location                   = var.location
  delete_contents_on_destroy = var.force_destroy
  labels                     = local.labels
  depends_on                 = [google_project_service.apis]
}
