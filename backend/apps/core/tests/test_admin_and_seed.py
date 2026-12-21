"""Tests for Django Admin registrations and idempotent seed_demo_data command."""
import pytest
from django.contrib import admin
from django.core.management import call_command

from apps.accounts.models import User
from apps.organizations.models import Location, Service
from apps.scheduling.models import AvailabilityRule, Provider, TimeOff


def test_core_models_registered_in_django_admin() -> None:
    """Ensure all Phase 1 models are registered in Django Admin."""
    admin.autodiscover()
    registry = admin.site._registry
    for model in (User, Location, Service, Provider, AvailabilityRule, TimeOff):
        assert model in registry


@pytest.mark.django_db
def test_seed_demo_data_is_idempotent() -> None:
    """Running seed_demo_data twice produces identical record counts."""
    call_command("seed_demo_data")
    first_counts = (
        User.objects.count(),
        Location.objects.count(),
        Service.objects.count(),
        Provider.objects.count(),
        AvailabilityRule.objects.count(),
    )

    call_command("seed_demo_data")
    second_counts = (
        User.objects.count(),
        Location.objects.count(),
        Service.objects.count(),
        Provider.objects.count(),
        AvailabilityRule.objects.count(),
    )

    assert first_counts == (6, 2, 5, 3, 15)
    assert second_counts == first_counts
