from django.conf import settings
from django.db import migrations, models
from django.utils import timezone


def preparar_contas_existentes(apps, schema_editor):
    User = apps.get_model("auth", "User")
    Profile = apps.get_model("core", "Profile")
    UserRole = apps.get_model("core", "UserRole")
    master_email = getattr(settings, "MASTER_ADMIN_EMAIL", "admin@efe.com.br").lower()

    vistos = {}
    for user in User.objects.all().iterator():
        email = (user.email or "").strip().lower()
        if email:
            if email in vistos:
                raise RuntimeError(f"E-mail duplicado nos usuários {vistos[email]} e {user.pk}: {email}")
            vistos[email] = user.pk
            user.email = email
            if user.username.lower() == email:
                user.username = email
            user.save(update_fields=["email", "username"])
        Profile.objects.filter(user_id=user.pk).update(email=email, email_confirmado_em=timezone.now())

    for user_id in UserRole.objects.filter(role="admin").values_list("user_id", flat=True):
        UserRole.objects.filter(user_id=user_id).exclude(role="admin").delete()
    for user_id in UserRole.objects.filter(role="consultor").values_list("user_id", flat=True):
        UserRole.objects.filter(user_id=user_id, role="cliente").delete()

    master = User.objects.filter(email__iexact=master_email).first()
    if master:
        master.is_active = True
        master.is_staff = True
        master.is_superuser = True
        master.save(update_fields=["is_active", "is_staff", "is_superuser"])
        UserRole.objects.filter(user_id=master.pk).delete()
        UserRole.objects.create(user_id=master.pk, role="admin")


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0004_empresa_cadastro_obrigatorio"),
    ]

    operations = [
        migrations.AddField(
            model_name="profile",
            name="email_confirmado_em",
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.RunPython(preparar_contas_existentes, migrations.RunPython.noop),
        migrations.RunSQL(
            sql="CREATE UNIQUE INDEX auth_user_email_ci_unique ON auth_user (LOWER(email)) WHERE email <> '';",
            reverse_sql="DROP INDEX IF EXISTS auth_user_email_ci_unique;",
        ),
    ]
