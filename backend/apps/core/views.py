"""Core views including the service health check endpoint."""
import logging

import redis
from django.conf import settings
from django.db import DatabaseError, connection
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

logger = logging.getLogger(__name__)


class HealthCheckView(APIView):
    """Verify PostgreSQL and Redis availability for Docker and AWS ALB health checks."""

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = []

    def get(self, request: Request) -> Response:
        checks = {
            "database": "ok",
            "redis": "ok",
        }
        healthy = True

        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
                cursor.fetchone()
        except DatabaseError as exc:
            logger.exception("Database health check failed: %s", exc)
            checks["database"] = "error"
            healthy = False

        try:
            client = redis.from_url(
                settings.REDIS_URL,
                socket_connect_timeout=2,
                socket_timeout=2,
            )
            try:
                if not client.ping():
                    raise redis.RedisError("Redis PING returned falsy")
            finally:
                client.close()
        except redis.RedisError as exc:
            logger.exception("Redis health check failed: %s", exc)
            checks["redis"] = "error"
            healthy = False

        http_status = (
            status.HTTP_200_OK if healthy else status.HTTP_503_SERVICE_UNAVAILABLE
        )
        return Response(
            {
                "status": "ok" if healthy else "degraded",
                "environment": settings.ENVIRONMENT,
                "checks": checks,
            },
            status=http_status,
        )
