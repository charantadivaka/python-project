"""Idempotent management command to seed demo branches, services, providers, and users."""
from datetime import time
from decimal import Decimal
from typing import Any

from django.core.management.base import BaseCommand
from django.db import transaction

from apps.accounts.models import User
from apps.organizations.models import Location, Service
from apps.scheduling.models import AvailabilityRule, Provider


class Command(BaseCommand):
    """Populate initial demo data without creating duplicates across repeated runs."""

    help = "Seed idempotent demo branches, services, providers, schedules, and users."

    def add_arguments(self, parser) -> None:
        parser.add_argument(
            "--password",
            default="DemoPass123!",
            help="Password assigned to newly created demo accounts.",
        )

    @transaction.atomic
    def handle(self, *args: Any, **options: Any) -> None:
        demo_password: str = options["password"]

        users_spec = [
            {
                "email": "admin@smartqueue.local",
                "full_name": "Organization Admin",
                "phone_number": "+15550100000",
                "role": User.Role.ADMIN,
                "timezone": "America/New_York",
                "is_staff": True,
                "is_superuser": True,
            },
            {
                "email": "staff@smartqueue.local",
                "full_name": "Front Desk Staff",
                "phone_number": "+15550100002",
                "role": User.Role.STAFF,
                "timezone": "America/New_York",
            },
            {
                "email": "dr.maya@smartqueue.local",
                "full_name": "Dr. Maya Lin",
                "phone_number": "+15550100003",
                "role": User.Role.PROVIDER,
                "timezone": "America/New_York",
            },
            {
                "email": "dr.alex@smartqueue.local",
                "full_name": "Dr. Alex Rivera",
                "phone_number": "+15550100004",
                "role": User.Role.PROVIDER,
                "timezone": "America/New_York",
            },
            {
                "email": "dr.sam@smartqueue.local",
                "full_name": "Dr. Sam Patel",
                "phone_number": "+15550100005",
                "role": User.Role.PROVIDER,
                "timezone": "America/Chicago",
            },
            {
                "email": "customer@smartqueue.local",
                "full_name": "Demo Customer",
                "phone_number": "+15550100001",
                "role": User.Role.CUSTOMER,
                "timezone": "America/New_York",
            },
        ]

        users: dict[str, User] = {}
        for spec in users_spec:
            email = spec["email"]
            user, created = User.objects.get_or_create(
                email=email,
                defaults=spec,
            )
            if created:
                user.set_password(demo_password)
                user.save(update_fields=["password"])
            users[email] = user

        downtown, _ = Location.objects.update_or_create(
            slug="downtown",
            defaults={
                "name": "Downtown Clinic",
                "address": "120 Main St, Suite 400, New York, NY 10001",
                "phone_number": "+15550101000",
                "timezone": "America/New_York",
                "checkin_window_minutes": 30,
                "max_walkin_queue_size": 60,
                "is_active": True,
            },
        )
        uptown, _ = Location.objects.update_or_create(
            slug="uptown",
            defaults={
                "name": "Uptown Wellness Hub",
                "address": "450 Oak Ave, Chicago, IL 60611",
                "phone_number": "+15550102000",
                "timezone": "America/Chicago",
                "checkin_window_minutes": 30,
                "max_walkin_queue_size": 40,
                "is_active": True,
            },
        )

        services_spec = [
            (
                downtown,
                "General Consultation",
                {
                    "description": "Standard 30-minute consultation with a specialist.",
                    "duration_minutes": 30,
                    "buffer_before_minutes": 0,
                    "buffer_after_minutes": 5,
                    "queue_prefix": "A",
                    "price": Decimal("50.00"),
                },
            ),
            (
                downtown,
                "Quick Follow-Up",
                {
                    "description": "Brief 15-minute follow-up visit.",
                    "duration_minutes": 15,
                    "buffer_before_minutes": 0,
                    "buffer_after_minutes": 0,
                    "queue_prefix": "B",
                    "price": Decimal("25.00"),
                },
            ),
            (
                downtown,
                "Diagnostic Review",
                {
                    "description": "Comprehensive 45-minute diagnostic review.",
                    "duration_minutes": 45,
                    "buffer_before_minutes": 5,
                    "buffer_after_minutes": 5,
                    "queue_prefix": "C",
                    "price": Decimal("85.00"),
                },
            ),
            (
                uptown,
                "Wellness Checkup",
                {
                    "description": "Complete 30-minute wellness evaluation.",
                    "duration_minutes": 30,
                    "buffer_before_minutes": 0,
                    "buffer_after_minutes": 5,
                    "queue_prefix": "W",
                    "price": Decimal("45.00"),
                },
            ),
            (
                uptown,
                "Express Screening",
                {
                    "description": "Fast 15-minute walk-in or scheduled screening.",
                    "duration_minutes": 15,
                    "buffer_before_minutes": 0,
                    "buffer_after_minutes": 0,
                    "queue_prefix": "E",
                    "price": Decimal("20.00"),
                },
            ),
        ]

        services: dict[tuple[str, str], Service] = {}
        for location, svc_name, defaults in services_spec:
            service, _ = Service.objects.update_or_create(
                location=location,
                name=svc_name,
                defaults={**defaults, "is_walkin_enabled": True, "is_active": True},
            )
            services[(location.slug, svc_name)] = service

        providers_spec = [
            (
                users["dr.maya@smartqueue.local"],
                downtown,
                "Dr. Maya Lin",
                [
                    services[("downtown", "General Consultation")],
                    services[("downtown", "Quick Follow-Up")],
                ],
                time(9, 0),
                time(17, 0),
            ),
            (
                users["dr.alex@smartqueue.local"],
                downtown,
                "Dr. Alex Rivera",
                [
                    services[("downtown", "General Consultation")],
                    services[("downtown", "Diagnostic Review")],
                ],
                time(10, 0),
                time(18, 0),
            ),
            (
                users["dr.sam@smartqueue.local"],
                uptown,
                "Dr. Sam Patel",
                [
                    services[("uptown", "Wellness Checkup")],
                    services[("uptown", "Express Screening")],
                ],
                time(8, 30),
                time(16, 30),
            ),
        ]

        weekdays = [
            AvailabilityRule.DayOfWeek.MONDAY,
            AvailabilityRule.DayOfWeek.TUESDAY,
            AvailabilityRule.DayOfWeek.WEDNESDAY,
            AvailabilityRule.DayOfWeek.THURSDAY,
            AvailabilityRule.DayOfWeek.FRIDAY,
        ]

        for user, location, display_name, svc_list, start_t, end_t in providers_spec:
            provider, _ = Provider.objects.update_or_create(
                user=user,
                defaults={
                    "location": location,
                    "display_name": display_name,
                    "is_accepting_walkins": True,
                    "is_active": True,
                },
            )
            provider.services.set(svc_list)

            for day in weekdays:
                AvailabilityRule.objects.get_or_create(
                    provider=provider,
                    day_of_week=day,
                    start_time=start_t,
                    end_time=end_t,
                    defaults={"is_active": True},
                )

        self.stdout.write(
            self.style.SUCCESS(
                f"Seeded {Location.objects.count()} locations, "
                f"{Service.objects.count()} services, "
                f"{Provider.objects.count()} providers, and "
                f"{User.objects.count()} users."
            )
        )
