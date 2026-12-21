variable "project_name" {
  type    = string
  default = "smartqueue"
}

variable "aws_region" {
  type    = string
  default = "us-east-1"
}

variable "image_tag" {
  type    = string
  default = "latest"
}

variable "acm_certificate_arn" {
  type    = string
  default = ""
}

variable "allowed_hosts" {
  type    = string
  default = "*"
}

variable "cors_allowed_origins" {
  type    = string
  default = "http://localhost:5173"
}

variable "csrf_trusted_origins" {
  type    = string
  default = "http://localhost:5173"
}

variable "default_from_email" {
  type    = string
  default = "noreply@example.com"
}

variable "enable_nat_gateway" {
  type        = bool
  default     = false
  description = "Disabled in dev by default to avoid ~$32/mo NAT Gateway charge"
}

variable "desired_service_count" {
  type        = number
  default     = 0
  description = "Set to 0 for initial infra bootstrap before pushing ECR images, then 1"
}
