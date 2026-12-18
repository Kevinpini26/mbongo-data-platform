variable "project_id" {
  description = "Identifiant du projet Google Cloud"
  type        = string
}

variable "credentials_file" {
  description = "Chemin vers la clé JSON du compte de service (jamais versionnée)"
  type        = string
  default     = "../keys/gcp-sa.json"
}

variable "region" {
  description = "Région des ressources régionales"
  type        = string
  default     = "europe-west1"
}

variable "location" {
  description = "Emplacement du bucket et des datasets BigQuery (multi-région)"
  type        = string
  default     = "EU"
}

variable "bucket_name" {
  description = "Nom du bucket du Data Lake (unique au monde)"
  type        = string
}

variable "dataset_raw" {
  description = "Dataset des tables brutes chargées depuis le lac"
  type        = string
  default     = "mbongo_raw"
}

variable "dataset_staging" {
  description = "Dataset des vues de staging dbt"
  type        = string
  default     = "mbongo_staging"
}

variable "dataset_marts" {
  description = "Dataset des tables de faits, dimensions et agrégats"
  type        = string
  default     = "mbongo_marts"
}

variable "force_destroy" {
  description = "Autorise terraform destroy même si le bucket contient des fichiers"
  type        = bool
  default     = true
}
