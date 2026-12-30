from django.conf import settings
from django.db import migrations, models


def copiar_consultores(apps, schema_editor):
    Empresa = apps.get_model("core", "Empresa")
    for empresa in Empresa.objects.exclude(consultor_id=None).iterator():
        empresa.consultores.add(empresa.consultor_id)


def restaurar_consultor_principal(apps, schema_editor):
    Empresa = apps.get_model("core", "Empresa")
    for empresa in Empresa.objects.prefetch_related("consultores").iterator(chunk_size=100):
        consultor = empresa.consultores.first()
        if consultor:
            empresa.consultor_id = consultor.pk
            empresa.save(update_fields=["consultor"])


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0002_delete_documento"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField(
            model_name="empresa",
            name="consultores",
            field=models.ManyToManyField(blank=True, related_name="carteira", to=settings.AUTH_USER_MODEL),
        ),
        migrations.RunPython(copiar_consultores, restaurar_consultor_principal),
        migrations.RemoveField(
            model_name="empresa",
            name="consultor",
        ),
    ]
