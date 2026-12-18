output "bucket_name" {
  description = "Bucket du Data Lake"
  value       = google_storage_bucket.data_lake.name
}

output "bucket_url" {
  value = google_storage_bucket.data_lake.url
}

output "datasets" {
  description = "Datasets BigQuery créés"
  value = {
    raw     = google_bigquery_dataset.raw.dataset_id
    staging = google_bigquery_dataset.staging.dataset_id
    marts   = google_bigquery_dataset.marts.dataset_id
  }
}
