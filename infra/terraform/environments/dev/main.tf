data "aws_caller_identity" "current" {}

locals {
  env         = "dev"
  name_prefix = "${var.project_name}-${local.env}"
  common_tags = {
    Project     = var.project_name
    Environment = local.env
    ManagedBy   = "terraform"
  }
}

module "networking" {
  source = "../../modules/networking"

  name_prefix        = local.name_prefix
  vpc_cidr           = "10.10.0.0/16"
  enable_nat_gateway = var.enable_nat_gateway
  tags               = local.common_tags
}

module "ecr" {
  source = "../../modules/ecr"

  name_prefix  = local.name_prefix
  force_delete = true
  tags         = local.common_tags
}

module "s3" {
  source = "../../modules/s3"

  bucket_name       = "${local.name_prefix}-${data.aws_caller_identity.current.account_id}-media"
  force_destroy     = true
  enable_versioning = false
  tags              = local.common_tags
}

module "secrets" {
  source = "../../modules/secrets"

  name_prefix             = local.name_prefix
  recovery_window_in_days = 0
  tags                    = local.common_tags
}

module "rds" {
  source = "../../modules/rds"

  name_prefix           = local.name_prefix
  subnet_ids            = module.networking.private_data_subnet_ids
  security_group_ids    = [module.networking.rds_security_group_id]
  instance_class        = "db.t4g.micro"
  allocated_storage     = 20
  max_allocated_storage = 40
  db_password           = module.secrets.db_password_value
  multi_az              = false
  backup_retention_period = 1
  skip_final_snapshot   = true
  deletion_protection   = false
  tags                  = local.common_tags
}

module "elasticache" {
  source = "../../modules/elasticache"

  name_prefix                = local.name_prefix
  subnet_ids                 = module.networking.private_data_subnet_ids
  security_group_ids         = [module.networking.redis_security_group_id]
  node_type                  = "cache.t4g.micro"
  num_cache_clusters         = 1
  transit_encryption_enabled = false
  tags                       = local.common_tags
}

module "alb" {
  source = "../../modules/alb"

  name_prefix           = local.name_prefix
  vpc_id                = module.networking.vpc_id
  public_subnet_ids     = module.networking.public_subnet_ids
  alb_security_group_id = module.networking.alb_security_group_id
  acm_certificate_arn   = var.acm_certificate_arn
  tags                  = local.common_tags
}

module "ecs" {
  source = "../../modules/ecs"

  name_prefix    = local.name_prefix
  environment    = local.env
  aws_region     = var.aws_region
  ecs_security_group_id = module.networking.ecs_security_group_id

  # In dev without NAT Gateway, ECS tasks run in public subnets with SG allowing ALB-only ingress
  service_subnet_ids = var.enable_nat_gateway ? module.networking.private_app_subnet_ids : module.networking.public_subnet_ids
  assign_public_ip   = !var.enable_nat_gateway

  frontend_image = module.ecr.frontend_repository_url
  backend_image  = module.ecr.backend_repository_url
  image_tag      = var.image_tag

  frontend_target_group_arn = module.alb.frontend_target_group_arn
  backend_target_group_arn  = module.alb.backend_target_group_arn

  db_name     = module.rds.db_name
  db_username = module.rds.username
  db_address  = module.rds.address
  db_port     = module.rds.port

  redis_endpoint = module.elasticache.primary_endpoint_address
  redis_port     = module.elasticache.port
  redis_scheme   = module.elasticache.redis_scheme

  s3_bucket_name = module.s3.bucket_name
  s3_bucket_arn  = module.s3.bucket_arn

  django_secret_key_arn = module.secrets.django_secret_key_arn
  db_password_arn       = module.secrets.db_password_arn
  sms_credentials_arn   = module.secrets.sms_credentials_arn

  allowed_hosts        = var.allowed_hosts == "*" ? module.alb.alb_dns_name : var.allowed_hosts
  cors_allowed_origins = var.cors_allowed_origins
  csrf_trusted_origins = var.csrf_trusted_origins
  default_from_email   = var.default_from_email

  enable_container_insights = false
  log_retention_days        = 7

  frontend_desired_count = var.desired_service_count
  api_desired_count      = var.desired_service_count
  worker_desired_count   = var.desired_service_count
  beat_desired_count     = var.desired_service_count

  tags = local.common_tags
}
