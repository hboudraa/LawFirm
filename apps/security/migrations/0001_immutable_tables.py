"""حماية على مستوى قاعدة البيانات (PostgreSQL): لا UPDATE ولا DELETE على السجلات التي يجب أن تبقى كما سُجّلت.

حتى لو اخترق أحدهم التطبيق أو فتح لوحة الإدارة أو اتصل بالقاعدة بحساب التطبيق، لا يستطيع تعديل
سجل النشاطات أو الدفعات أو عكسها أو أحداث القضايا أو حركات الوثائق. (مالك القاعدة يستطيع إسقاط المشغّل؛
هذه حماية ضد الأخطاء والتلاعب عبر التطبيق، وليست ضد مدير الخادم نفسه.)
"""
from django.db import migrations

TABLES = ["audit_auditlog", "finance_payment", "finance_paymentreversal", "cases_caseevent", "documents_documentmovement"]

FUNCTION = """
CREATE OR REPLACE FUNCTION anie_block_mutation() RETURNS trigger AS $$
BEGIN
    RAISE EXCEPTION 'السجل % محمي: لا تعديل ولا حذف (العملية %).', TG_TABLE_NAME, TG_OP
        USING ERRCODE = 'integrity_constraint_violation';
END;
$$ LANGUAGE plpgsql;
"""


def forwards(apps, schema_editor):
    conn = schema_editor.connection
    if conn.vendor != "postgresql":
        return
    existing = set(conn.introspection.table_names())
    with conn.cursor() as cur:
        cur.execute(FUNCTION)
        for table in TABLES:
            if table in existing:
                cur.execute(f"DROP TRIGGER IF EXISTS anie_immutable ON {table}")
                cur.execute(f"CREATE TRIGGER anie_immutable BEFORE UPDATE OR DELETE ON {table} "
                            f"FOR EACH ROW EXECUTE FUNCTION anie_block_mutation()")


def backwards(apps, schema_editor):
    conn = schema_editor.connection
    if conn.vendor != "postgresql":
        return
    existing = set(conn.introspection.table_names())
    with conn.cursor() as cur:
        for table in TABLES:
            if table in existing:
                cur.execute(f"DROP TRIGGER IF EXISTS anie_immutable ON {table}")
        cur.execute("DROP FUNCTION IF EXISTS anie_block_mutation()")


class Migration(migrations.Migration):
    dependencies = [
        ("audit", "__latest__"),
        ("finance", "__latest__"),
        ("cases", "__latest__"),
        ("documents", "__latest__"),
    ]
    operations = [migrations.RunPython(forwards, backwards)]
