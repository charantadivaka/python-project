# Smart Appointment & Queue Management Platform

A multi-branch appointment scheduling and real-time queue management platform built from scratch with **React, Django REST Framework, PostgreSQL, Redis, Celery, Docker, Terraform, and AWS ECS Fargate**.

## Core Capabilities

- **Online Appointment Booking**: Authenticated customer booking across branches, services, and providers with timezone-accurate slot generation.
- **Zero Double-Bookings**: Defense-in-depth concurrency protection combining Redis short-lived slot holds, PostgreSQL `SELECT FOR UPDATE`, and database-level `EXCLUDE USING gist` overlap constraints.
- **Live Queue Tracking**: Unified scheduled check-in + walk-in queues, WebSocket updates via Django Channels, lobby display mode, and dynamic EMA wait-time estimation.
- **Automatic Reminders**: Idempotent Email (Amazon SES) and SMS (AWS SNS / Twilio) reminders via Celery & Celery Beat.
- **Cancellation & Rescheduling**: Policy-enforced self-service cancellation and atomic rescheduling.
- **Admin Dashboards & Analytics**: Utilization, no-show rates, peak-hour metrics, and wait-time analytics.

## Repository Structure

```text
.
├── backend/          # Django REST Framework + Channels ASGI + Celery workers
├── frontend/         # React + TypeScript + Vite + Tailwind CSS SPA
├── infra/
│   └── terraform/    # Modular AWS infrastructure (ECS Fargate, RDS, ElastiCache, S3, ALB)
├── .env.example      # Environment variable contract
└── docker-compose.yml
```

## Quick Start (Local Development)

1. Copy `.env.example` to `.env` and adjust values if needed:
   ```bash
   cp .env.example .env
   ```
2. Start the full stack (available once Phase 0 Task 0.6 is completed):
   ```bash
   docker compose up --build
   ```
