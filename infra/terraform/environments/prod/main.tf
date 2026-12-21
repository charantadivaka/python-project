data "aws_caller_identity" "current" {}

locals {
  env         = "prod"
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
  vpc_cidr           = "10.20.0.0/16"
  enable_nat_gateway = true
  tags               = local.common_tags
}

module "ecr" {
  source = "../../modules/ecr"

  name_prefix  = local.name_prefix
  force_delete = false
  tags         = local.common_tags
}

module "s3" {
  source = "../../modules/s3"

  bucket_name          = "${local.name_prefix}-${data.aws_caller_identity.current.account_id}-media"
  force_destroy        = false
  enable_versioning    = true
  cors_allowed_origins = split(",", var.cors_allowed_origins)
  tags                 = local.common_tags
}

module "secrets" {
  source = "../../modules/secrets"

  name_prefix             = local.name_prefix
  recovery_window_in_days = 30
  tags                    = local.common_tags
}

module "rds" {
  source = "../../modules/rds"

  name_prefix             = local.name_prefix
  subnet_ids              = module.networking.private_data_subnet_ids
  security_group_ids      = [module.networking.rds_security_group_id]
  instance_class          = "db.t4g.small"
  allocated_storage       = 30
  max_allocated_storage   = 100
  db_password             = module.secrets.db_password_value
  multi_az                = true
  backup_retention_period = 7
  skip_final_snapshot     = false
  deletion_protection     = true
  tags                    = local.common_tags
}

module "elasticache" {
  source = "../../modules/elasticache"

  name_prefix                = local.name_prefix
  subnet_ids                 = module.networking.private_data_subnet_ids
  security_group_ids         = [module.networking.redis_security_group_id]
  node_type                  = "cache.t4g.small"
  num_cache_clusters         = 2
  transit_encryption_enabled = true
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

  name_prefix           = local.name_prefix
  environment           = local.env
  aws_region            = var.aws_region
  service_subnet_ids    = module.networking.private_app_subnet_ids
  ecs_security_group_id = module.networking.ecs_security_group_id
  assign_public_ip      = false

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

  allowed_hosts        = var.allowed_hosts
  cors_allowed_origins = var.cors_allowed_origins
  csrf_trusted_origins = var.csrf_trusted_origins
  default_from_email   = var.default_from_email

  enable_container_insights = true
  log_retention_days        = 30

  frontend_cpu           = 256
  frontend_memory        = 512
  frontend_desired_count = var.desired_frontend_count
  api_cpu                = 512
  api_memory             = 1024
  api_desired_count      = var.desired_api_count
  worker_cpu             = 512
  worker_memory          = 1024
  worker_desired_count   = var.desired_worker_count
  beat_cpu               = 256
  beat_memory            = 512
  beat_desired_count     = 1

  tags = local.common_tags
}
