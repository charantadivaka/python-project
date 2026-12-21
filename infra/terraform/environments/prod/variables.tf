variable "project_name" {
  type    = string
  default = "smartqueue"
}

variable "aws_region" {
  type    = string
  default = "us-east-1"
}

variable "image_tag" {
  type        = string
  description = "Immutable release tag (e.g. git SHA) deployed to prod"
}

variable "acm_certificate_arn" {
  type        = string
  description = "ACM TLS certificate ARN for HTTPS listener on ALB"
}

variable "allowed_hosts" {
  type        = string
  description = "Comma-separated production domain(s) for Django ALLOWED_HOSTS"
}

variable "cors_allowed_origins" {
  type        = string
  description = "Comma-separated HTTPS origins for CORS"
}

variable "csrf_trusted_origins" {
  type        = string
  description = "Comma-separated HTTPS origins for CSRF"
}

variable "default_from_email" {
  type        = string
  description = "Verified Amazon SES sender email address"
}

variable "desired_api_count" {
  type    = number
  default = 2
}

variable "desired_frontend_count" {
  type    = number
  default = 2
}

variable "desired_worker_count" {
  type    = number
  default = 2
}
