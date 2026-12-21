output "backend_repository_url" {
  value = aws_ecr_repository.this["backend"].repository_url
}

output "frontend_repository_url" {
  value = aws_ecr_repository.this["frontend"].repository_url
}
