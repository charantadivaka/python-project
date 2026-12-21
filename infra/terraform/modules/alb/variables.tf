variable "name_prefix" {
  type = string
}

variable "vpc_id" {
  type = string
}

variable "public_subnet_ids" {
  type = list(string)
}

variable "alb_security_group_id" {
  type = string
}

variable "acm_certificate_arn" {
  type        = string
  default     = ""
  description = "Optional ACM certificate ARN to enable HTTPS (443) and HTTP->HTTPS redirect"
}

variable "tags" {
  type    = map(string)
  default = {}
}
