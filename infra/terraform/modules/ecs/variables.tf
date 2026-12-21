variable "name_prefix" { type = string }
variable "environment" { type = string }
variable "aws_region" { type = string }
variable "service_subnet_ids" { type = list(string) }
variable "ecs_security_group_id" { type = string }
variable "assign_public_ip" {
  type    = bool
  default = false
}

variable "frontend_image" { type = string }
variable "backend_image" { type = string }
variable "image_tag" {
  type    = string
  default = "latest"
}

variable "frontend_target_group_arn" { type = string }
variable "backend_target_group_arn" { type = string }

variable "db_name" { type = string }
variable "db_username" { type = string }
variable "db_address" { type = string }
variable "db_port" { type = number }

variable "redis_endpoint" { type = string }
variable "redis_port" { type = number }
variable "redis_scheme" {
  type    = string
  default = "redis"
}

variable "s3_bucket_name" { type = string }
variable "s3_bucket_arn" { type = string }

variable "django_secret_key_arn" { type = string }
variable "db_password_arn" { type = string }
variable "sms_credentials_arn" { type = string }

variable "allowed_hosts" { type = string }
variable "cors_allowed_origins" { type = string }
variable "csrf_trusted_origins" { type = string }

variable "email_backend" {
  type    = string
  default = "django.core.mail.backends.smtp.EmailBackend"
}

variable "default_from_email" {
  type    = string
  default = "noreply@example.com"
}

variable "sms_provider" {
  type    = string
  default = "sns"
}

variable "enable_container_insights" {
  type    = bool
  default = false
}

variable "log_retention_days" {
  type    = number
  default = 7
}

variable "frontend_cpu" {
  type    = number
  default = 256
}
variable "frontend_memory" {
  type    = number
  default = 512
}
variable "frontend_desired_count" {
  type    = number
  default = 1
}

variable "api_cpu" {
  type    = number
  default = 256
}
variable "api_memory" {
  type    = number
  default = 512
}
variable "api_desired_count" {
  type    = number
  default = 1
}

variable "worker_cpu" {
  type    = number
  default = 256
}
variable "worker_memory" {
  type    = number
  default = 512
}
variable "worker_desired_count" {
  type    = number
  default = 1
}

variable "beat_cpu" {
  type    = number
  default = 256
}
variable "beat_memory" {
  type    = number
  default = 512
}
variable "beat_desired_count" {
  type    = number
  default = 1
}

variable "tags" {
  type    = map(string)
  default = {}
}
