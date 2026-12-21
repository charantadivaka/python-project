# Terraform Infrastructure (AWS ECS Fargate)

Modular Terraform definitions for provisioning the **Smart Appointment & Queue Management Platform** on AWS in isolated `dev` and `prod` environments.

## Module Structure

- `modules/networking`: VPC (2 AZs: public, private-app, private-data subnets), IGW, optional NAT Gateway, and least-privilege Security Groups (`alb -> ecs -> rds/redis`).
- `modules/ecr`: `backend` and `frontend` ECR repositories with `scan_on_push` and image retention lifecycle policies.
- `modules/s3`: Private encrypted S3 bucket for uploaded media, QR assets, and analytics exports.
- `modules/secrets`: AWS Secrets Manager entries for `DJANGO_SECRET_KEY`, `POSTGRES_PASSWORD` (auto-generated), and SMS credentials.
- `modules/rds`: Amazon RDS PostgreSQL 16 (encrypted `gp3`, private subnets).
- `modules/elasticache`: Amazon ElastiCache Redis 7.1 (Celery broker, Channels pub/sub, caching).
- `modules/alb`: Application Load Balancer (`idle_timeout = 180s` for WebSockets), path routing (`/api/*`, `/ws/*`, `/admin/*` -> backend; `/*` -> frontend), HTTP->HTTPS redirect when `acm_certificate_arn` is set.
- `modules/ecs`: ECS Fargate cluster, CloudWatch log groups, IAM execution & task roles, and 4 services (`frontend`, `api`, `worker`, `beat`).

## `dev` vs `prod` Differences

| Setting | `environments/dev` | `environments/prod` |
| :--- | :--- | :--- |
| NAT Gateway | Disabled (`enable_nat_gateway = false`, saves ~$32/mo) | Enabled (`enable_nat_gateway = true`, private app subnets) |
| RDS PostgreSQL | `db.t4g.micro`, Single-AZ, 1-day backup | `db.t4g.small`, Multi-AZ, 7-day backup, deletion protection |
| ElastiCache Redis | `cache.t4g.micro`, 1 node | `cache.t4g.small`, 2 nodes, in-transit TLS (`rediss://`) |
| ECS Tasks | `0.25 vCPU / 512 MB` (scaled to 0 until images pushed) | `frontend`/`beat` 0.25 vCPU, `api`/`worker` 0.5 vCPU / 1 GB, HA counts |
| CloudWatch Logs | 7-day retention, Container Insights off | 30-day retention, Container Insights on |

---

## Cost Approval Gate (Read Before Provisioning)

> **Important:** Do **not** run `terraform apply` until you have reviewed the expected monthly AWS costs below and explicitly approved provisioning.

### Approximate Monthly Estimates (`us-east-1`, 24/7 uptime)

**`dev` environment (minimal footprint, 1 running task per service):**
- ECS Fargate (4 small tasks @ 0.25 vCPU / 0.5 GB): ~$35–$40/mo *(or ~$0 when `desired_service_count = 0`)*
- Application Load Balancer: ~$18–$22/mo
- RDS PostgreSQL (`db.t4g.micro`, 20 GB gp3): ~$13–$16/mo
- ElastiCache Redis (`cache.t4g.micro`, 1 node): ~$12–$14/mo
- Secrets Manager (3 secrets) + S3 + CloudWatch Logs: ~$2–$5/mo
- NAT Gateway: **$0/mo** (`enable_nat_gateway = false`)
- **Estimated `dev` total (always-on)**: **~$80–$97/mo** (remember to run `terraform destroy` when not actively testing!)

**`prod` environment (HA Multi-AZ baseline):**
- NAT Gateway + data transfer: ~$35–$45/mo
- ECS Fargate (`frontend` x2, `api` x2, `worker` x2, `beat` x1): ~$120–$145/mo
- ALB: ~$20–$30/mo
- RDS PostgreSQL (`db.t4g.small`, Multi-AZ, 30 GB): ~$50–$60/mo
- ElastiCache Redis (`cache.t4g.small`, 2 nodes): ~$45–$55/mo
- Secrets Manager + S3 + CloudWatch + SES/SNS: ~$10–$25/mo
- **Estimated `prod` total**: **~$280–$360/mo**

---

## Deployment Procedure (`dev` Example)

1. **Prepare variables**:
   ```bash
   cd infra/terraform/environments/dev
   cp terraform.tfvars.example terraform.tfvars
   ```
2. **Initialize and inspect plan (no resources created)**:
   ```bash
   terraform init
   terraform plan -out=tfplan
   ```
3. **Approve costs and apply bootstrap (`desired_service_count = 0`)**:
   ```bash
   terraform apply tfplan
   ```
4. **Build and push Docker images to ECR**:
   ```bash
   aws ecr get-login-password --region us-east-1 | docker login --username AWS --password-stdin <ACCOUNT_ID>.dkr.ecr.us-east-1.amazonaws.com
   docker build --target prod -t <ECR_BACKEND_URL>:latest ../../../../backend
   docker push <ECR_BACKEND_URL>:latest
   docker build --target prod -t <ECR_FRONTEND_URL>:latest ../../../../frontend
   docker push <ECR_FRONTEND_URL>:latest
   ```
5. **Run database migrations as a one-off ECS Fargate task**:
   ```bash
   aws ecs run-task \
     --cluster smartqueue-dev-cluster \
     --launch-type FARGATE \
     --task-definition smartqueue-dev-api \
     --network-configuration "awsvpcConfiguration={subnets=[<SUBNET_IDS>],securityGroups=[<ECS_SG_ID>],assignPublicIp=ENABLED}" \
     --overrides '{"containerOverrides":[{"name":"api","command":["python","manage.py","migrate","--noinput"]}]}'
   ```
6. **Start ECS services**:
   Update `desired_service_count = 1` in `terraform.tfvars` and run `terraform apply`.
7. **Verify**:
   - Visit `http://<alb_dns_name>/api/v1/health/` (`200 OK`) and `http://<alb_dns_name>/`.
   - Inspect CloudWatch log groups under `/ecs/smartqueue-dev/*`.

## Cleanup / Teardown Procedure

To avoid ongoing AWS charges in `dev`:

```bash
cd infra/terraform/environments/dev
terraform destroy
```

For `prod`, `deletion_protection = true` and `force_destroy = false` guard RDS and S3 against accidental deletion; disable those flags deliberately via `terraform apply` before running `terraform destroy`.
