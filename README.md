# Smart Appointment & Queue Management Platform

A multi-branch appointment scheduling and real-time queue management platform built from scratch with **React, Django REST Framework, PostgreSQL, Redis, Celery, Docker, Terraform, and AWS ECS Fargate**.

## Core Capabilities

- **Online Appointment Booking**: Authenticated customer booking across branches, services, and providers with timezone-accurate slot generation.
- **Zero Double-Bookings**: Defense-in-depth concurrency protection combining Redis short-lived slot holds, PostgreSQL `SELECT FOR UPDATE`, and database-level `EXCLUDE USING gist` overlap constraints.
- **Live Queue Tracking**: Unified scheduled check-in + walk-in queues, WebSocket updates via Django Channels, lobby display mode, and dynamic EMA wait-time estimation.
- **Automatic Reminders**: Idempotent Email (Amazon SES) and SMS (AWS SNS / Twilio) reminders via Celery & Celery Beat.
- **Cancellation & Rescheduling**: Policy-enforced self-service cancellation and atomic rescheduling.
- **Admin Dashboards, Analytics & Audit Trail**: Utilization, no-show rates, peak-hour demand, CSV export/S3 archival, scoped rate limiting, and immutable audit logs.

## Repository Structure

```text
.
├── backend/          # Django REST Framework + Channels ASGI + Celery workers
├── frontend/         # React + TypeScript + Vite + Tailwind CSS SPA
├── infra/
│   └── terraform/    # Modular AWS infrastructure (planned in Phase 6)
├── .env.example      # Environment variable contract
└── docker-compose.yml
```

## Quick Start (Local Development)

1. Copy `.env.example` to `.env` and adjust values if needed:
   ```bash
   cp .env.example .env
   ```
2. Start the full 6-service stack (PostgreSQL, Redis, ASGI backend, Celery worker, Celery beat, Vite frontend):
   ```bash
   docker compose up --build
   ```
3. Run migrations and seed demo branches, services, providers, and sample accounts:
   ```bash
   docker compose exec backend python manage.py migrate
   docker compose exec backend python manage.py seed_demo_data
   ```
4. Access the application:
   - Frontend SPA: `http://localhost:5173` (`/book`, `/queue`, `/my-appointments`, `/display/:locationSlug`, `/staff`, `/admin`)
   - Health check: `http://localhost:8000/api/v1/health/`

## Verification Commands

- **Backend checks & tests**:
  ```bash
  backend/.venv/Scripts/ruff check backend
  backend/.venv/Scripts/python manage.py check --settings=config.settings.local
  cd backend && pytest
  ```
- **Frontend checks & tests**:
  ```bash
  cd frontend && npm run lint && npm run build && npm test
  ```
