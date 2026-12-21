output "django_secret_key_arn" {
  value = aws_secretsmanager_secret.django_secret_key.arn
}

output "db_password_arn" {
  value = aws_secretsmanager_secret.db_password.arn
}

output "db_password_value" {
  value     = random_password.db_password.result
  sensitive = true
}

output "sms_credentials_arn" {
  value = aws_secretsmanager_secret.sms_credentials.arn
}
