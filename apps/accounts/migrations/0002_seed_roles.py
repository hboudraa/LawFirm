from django.db import migrations

from apps.accounts.role_defaults import ROLE_DEFAULTS


def seed(apps, schema_editor):
    Role = apps.get_model("accounts", "Role")
    RolePermission = apps.get_model("accounts", "RolePermission")
    for code, cfg in ROLE_DEFAULTS.items():
        role, created = Role.objects.get_or_create(
            code=code,
            defaults={
                "name": cfg["name"], "is_system": True,
                "is_full_access": cfg["full_access"], "scope_assigned_only": cfg["scope_assigned_only"],
            },
        )
        if created:
            RolePermission.objects.bulk_create(
                [RolePermission(role=role, codename=c) for c in sorted(cfg["perms"])]
            )


class Migration(migrations.Migration):
    dependencies = [("accounts", "0001_initial")]
    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
