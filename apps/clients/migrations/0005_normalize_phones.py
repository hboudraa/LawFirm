import re

from django.db import migrations

FIELDS = ("phone_landline", "mobile_1", "mobile_2", "mobile_3")


def normalize(apps, schema_editor):
    Client = apps.get_model("clients", "Client")
    for c in Client.objects.all():
        changed = False
        for f in FIELDS:
            new = re.sub(r"[\s.\-()]", "", getattr(c, f) or "")
            if new != getattr(c, f):
                setattr(c, f, new)
                changed = True
        if changed:
            c.save(update_fields=list(FIELDS))


class Migration(migrations.Migration):
    dependencies = [("clients", "0004_client_geo_choices")]
    operations = [migrations.RunPython(normalize, migrations.RunPython.noop)]
