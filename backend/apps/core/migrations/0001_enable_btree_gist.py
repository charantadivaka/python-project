"""Enable PostgreSQL btree_gist extension for appointment exclusion constraints."""
from django.contrib.postgres.operations import BtreeGistExtension
from django.db import migrations


class Migration(migrations.Migration):
    """Install btree_gist extension before scheduling/appointment tables."""

    initial = True
    dependencies = []

    operations = [
        BtreeGistExtension(),
    ]
