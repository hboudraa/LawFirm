from django.db import migrations

CASE_TYPES = ["قضايا مدنية", "قضايا جزائية", "قضايا تجارية", "قضايا عقارية", "قضايا أسرية",
              "قضايا إدارية", "قضايا اجتماعية", "قضايا استعجالية", "قضايا أخرى"]
STAGES = ["قضية مسجلة", "قضية مؤجلة", "قضية مفصولة", "قضية محفوظة", "قضية مطعون فيها"]


def seed(apps, schema_editor):
    CaseType = apps.get_model("cases", "CaseType")
    CaseStage = apps.get_model("cases", "CaseStage")
    for i, name in enumerate(CASE_TYPES):
        CaseType.objects.get_or_create(name=name, defaults={"sort_order": i})
    for i, name in enumerate(STAGES):
        CaseStage.objects.get_or_create(name=name, defaults={"sort_order": i})


class Migration(migrations.Migration):
    dependencies = [("cases", "0001_initial")]
    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
