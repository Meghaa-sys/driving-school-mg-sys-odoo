from django.db import migrations


AUDIT_TABLES = (
    "accounts_accountauditevent",
    "backoffice_financeevent",
    "enquiries_enquirystatuschange",
    "enquiries_enquiryconversion",
    "training_guardianlinkevent",
    "scheduling_bookingevent",
    "scheduling_entitlemententry",
    "scheduling_assessment",
)


def install_guards(apps, schema_editor):
    if schema_editor.connection.vendor != "postgresql":
        return
    schema_editor.execute("""
        CREATE FUNCTION firstgear_reject_audit_mutation() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'FirstGear audit entries are append-only' USING ERRCODE = '23000';
        END;
        $$
    """)
    for table in AUDIT_TABLES:
        schema_editor.execute(f"""
            CREATE TRIGGER firstgear_append_only_audit
            BEFORE UPDATE OR DELETE ON {schema_editor.quote_name(table)}
            FOR EACH ROW EXECUTE FUNCTION firstgear_reject_audit_mutation()
        """)


def remove_guards(apps, schema_editor):
    if schema_editor.connection.vendor != "postgresql":
        return
    for table in AUDIT_TABLES:
        schema_editor.execute(
            f"DROP TRIGGER firstgear_append_only_audit ON {schema_editor.quote_name(table)}"
        )
    schema_editor.execute("DROP FUNCTION firstgear_reject_audit_mutation()")


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0003_accountauditevent_actor"),
        ("backoffice", "0002_notification"),
        ("enquiries", "0002_alter_enquiry_status_and_more"),
    ]

    operations = [migrations.RunPython(install_guards, remove_guards)]
