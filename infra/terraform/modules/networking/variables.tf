variable "name_prefix" {
  type        = string
  description = "Resource naming prefix (e.g. smartqueue-dev)"
}

variable "vpc_cidr" {
  type        = string
  default     = "10.0.0.0/16"
  description = "CIDR block for the VPC"
}

variable "enable_nat_gateway" {
  type        = bool
  default     = true
  description = "Whether to provision a NAT Gateway for private ECS subnets"
}

variable "alb_ingress_cidrs" {
  type        = list(string)
  default     = ["0.0.0.0/0"]
  description = "CIDR blocks allowed to reach the ALB"
}

variable "tags" {
  type        = map(string)
  default     = {}
  description = "Common tags applied to all resources"
}
