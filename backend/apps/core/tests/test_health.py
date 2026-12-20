"""Tests for core health check, ASGI app, and Celery wiring."""
from unittest.mock import MagicMock, patch

from django.db import DatabaseError
from django.urls import reverse
from redis import RedisError
from rest_framework import status
from rest_framework.test import APIClient

from config import celery_app
from config.asgi import application


def test_health_check_returns_200_when_db_and_redis_are_ok() -> None:
    """Health endpoint returns 200 OK when both PostgreSQL and Redis respond."""
    mock_cursor = MagicMock()
    mock_cursor.__enter__.return_value = mock_cursor
    mock_redis = MagicMock()
    mock_redis.ping.return_value = True

    with (
        patch("apps.core.views.connection.cursor", return_value=mock_cursor),
        patch("apps.core.views.redis.from_url", return_value=mock_redis),
    ):
        response = APIClient().get(reverse("health-check"))

    assert response.status_code == status.HTTP_200_OK
    assert response.json()["status"] == "ok"
    assert response.json()["checks"] == {"database": "ok", "redis": "ok"}
    mock_cursor.execute.assert_called_once_with("SELECT 1")
    mock_redis.ping.assert_called_once()
    mock_redis.close.assert_called_once()


def test_health_check_returns_503_when_database_fails() -> None:
    """Health endpoint returns 503 if PostgreSQL query raises DatabaseError."""
    mock_redis = MagicMock()
    mock_redis.ping.return_value = True

    with (
        patch(
            "apps.core.views.connection.cursor",
            side_effect=DatabaseError("connection refused"),
        ),
        patch("apps.core.views.redis.from_url", return_value=mock_redis),
    ):
        response = APIClient().get(reverse("health-check"))

    assert response.status_code == status.HTTP_503_SERVICE_UNAVAILABLE
    assert response.json()["status"] == "degraded"
    assert response.json()["checks"] == {"database": "error", "redis": "ok"}


def test_health_check_returns_503_when_redis_fails() -> None:
    """Health endpoint returns 503 if Redis ping raises RedisError."""
    mock_cursor = MagicMock()
    mock_cursor.__enter__.return_value = mock_cursor
    mock_redis = MagicMock()
    mock_redis.ping.side_effect = RedisError("redis unreachable")

    with (
        patch("apps.core.views.connection.cursor", return_value=mock_cursor),
        patch("apps.core.views.redis.from_url", return_value=mock_redis),
    ):
        response = APIClient().get(reverse("health-check"))

    assert response.status_code == status.HTTP_503_SERVICE_UNAVAILABLE
    assert response.json()["status"] == "degraded"
    assert response.json()["checks"] == {"database": "ok", "redis": "error"}
    mock_redis.close.assert_called_once()


def test_celery_and_asgi_applications_are_configured() -> None:
    """Celery app and Channels ASGI router load without configuration errors."""
    assert celery_app.main == "config"
    assert application is not None
