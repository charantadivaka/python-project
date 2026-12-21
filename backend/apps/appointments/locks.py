"""Redis-backed short-lived slot reservation holds with atomic Lua release."""
import json
import logging
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from uuid import UUID

import redis
from django.conf import settings

from apps.appointments.exceptions import SlotConflictError
from apps.scheduling.slot_engine import slot_hold_redis_key

logger = logging.getLogger(__name__)

# Atomic verify-and-delete Lua script: deletes key only if JSON payload contains matching token
_RELEASE_HOLD_LUA = """
local raw = redis.call('GET', KEYS[1])
if not raw then
  return 0
end
if string.find(raw, ARGV[1], 1, true) then
  return redis.call('DEL', KEYS[1])
end
return 0
"""


@dataclass(frozen=True)
class SlotHoldResult:
    """Metadata returned when a slot hold is acquired."""

    hold_token: str
    provider_id: str
    start_at: datetime
    end_at: datetime
    expires_at: datetime


def get_redis_client() -> redis.Redis:
    """Construct a short-timeout Redis client for slot hold operations."""
    return redis.from_url(
        settings.REDIS_URL,
        socket_connect_timeout=2,
        socket_timeout=2,
        decode_responses=True,
    )


def acquire_slot_hold(
    *,
    provider_id: UUID | str,
    start_at: datetime,
    end_at: datetime,
    user_id: UUID | str,
    ttl_seconds: int | None = None,
) -> SlotHoldResult:
    """Acquire or refresh a user's soft lock; raises SlotConflictError if held by another."""
    ttl = ttl_seconds or settings.SLOT_HOLD_TTL_SECONDS
    key = slot_hold_redis_key(provider_id, start_at)
    hold_token = secrets.token_urlsafe(24)
    now_utc = datetime.now(timezone.utc)
    expires_at = now_utc + timedelta(seconds=ttl)

    payload = json.dumps(
        {
            "token": hold_token,
            "user_id": str(user_id),
            "start": start_at.astimezone(timezone.utc).isoformat(),
            "end": end_at.astimezone(timezone.utc).isoformat(),
        }
    )

    try:
        client = get_redis_client()
        try:
            acquired = client.set(key, payload, nx=True, ex=ttl)
            if not acquired:
                raw_existing = client.get(key)
                if raw_existing:
                    existing = json.loads(raw_existing)
                    if existing.get("user_id") == str(user_id):
                        client.expire(key, ttl)
                        return SlotHoldResult(
                            hold_token=existing["token"],
                            provider_id=str(provider_id),
                            start_at=start_at,
                            end_at=end_at,
                            expires_at=expires_at,
                        )
                raise SlotConflictError(
                    "This slot is currently being reserved by another customer."
                )
        finally:
            client.close()
    except redis.RedisError as exc:
        logger.warning("Redis unavailable while acquiring slot hold: %s", exc)

    return SlotHoldResult(
        hold_token=hold_token,
        provider_id=str(provider_id),
        start_at=start_at,
        end_at=end_at,
        expires_at=expires_at,
    )


def verify_slot_hold_for_booking(
    *,
    provider_id: UUID | str,
    start_at: datetime,
    user_id: UUID | str,
    hold_token: str | None,
) -> None:
    """Verify either the caller owns the active hold or no other user holds the slot."""
    key = slot_hold_redis_key(provider_id, start_at)
    try:
        client = get_redis_client()
        try:
            raw_existing = client.get(key)
        finally:
            client.close()
    except redis.RedisError as exc:
        logger.warning("Redis unavailable during hold verification: %s", exc)
        return

    if not raw_existing:
        if hold_token:
            raise SlotConflictError(
                "Your slot reservation hold has expired. Please re-select a slot."
            )
        return

    existing = json.loads(raw_existing)
    if hold_token:
        if existing.get("token") != hold_token or existing.get("user_id") != str(user_id):
            raise SlotConflictError(
                "Slot hold token is invalid or held by another customer."
            )
    elif existing.get("user_id") != str(user_id):
        raise SlotConflictError(
            "This slot is currently being reserved by another customer."
        )


def release_slot_hold(
    *,
    provider_id: UUID | str,
    start_at: datetime,
    hold_token: str,
) -> bool:
    """Atomically release a Redis slot hold if the token still matches."""
    if not hold_token:
        return False
    key = slot_hold_redis_key(provider_id, start_at)
    try:
        client = get_redis_client()
        try:
            deleted = client.eval(_RELEASE_HOLD_LUA, 1, key, f'"token": "{hold_token}"')
            return bool(deleted)
        finally:
            client.close()
    except redis.RedisError as exc:
        logger.warning("Redis unavailable while releasing slot hold: %s", exc)
        return False
