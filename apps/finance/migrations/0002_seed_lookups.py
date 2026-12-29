from django.db import migrations

METHODS = ["نقداً", "شيك", "تحويل بنكي", "دفع إلكتروني"]
CATEGORIES = ["الكراء", "الكهرباء", "الإنترنت", "الهاتف", "اللوازم المكتبية", "التنقل",
              "المصاريف القضائية", "مصاريف الملفات", "أجور الموظفين", "مصاريف أخرى"]


def seed(apps, schema_editor):
    Method = apps.get_model("finance", "PaymentMethod")
    Category = apps.get_model("finance", "ExpenseCategory")
    for i, n in enumerate(METHODS):
        Method.objects.get_or_create(name=n, defaults={"sort_order": i})
    for i, n in enumerate(CATEGORIES):
        Category.objects.get_or_create(name=n, defaults={"sort_order": i})


class Migration(migrations.Migration):
    dependencies = [("finance", "0001_initial")]
    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
