output "alb_url" {
  value = "http://${module.alb.alb_dns_name}"
}

output "ecr_backend_repository_url" {
  value = module.ecr.backend_repository_url
}

output "ecr_frontend_repository_url" {
  value = module.ecr.frontend_repository_url
}

output "s3_media_bucket" {
  value = module.s3.bucket_name
}

output "rds_endpoint" {
  value = module.rds.endpoint
}

output "ecs_cluster_name" {
  value = module.ecs.cluster_name
}
