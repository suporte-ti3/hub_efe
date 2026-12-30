import re

from django.db import migrations, models

import core.validators


def normalizar_cnpjs(apps, schema_editor):
    Empresa = apps.get_model("core", "Empresa")
    encontrados = {}
    for empresa in Empresa.objects.exclude(cnpj="").iterator():
        normalizado = re.sub(r"\D", "", empresa.cnpj or "")
        if normalizado in encontrados:
            raise RuntimeError(
                f"CNPJ duplicado nas empresas {encontrados[normalizado]} e {empresa.pk}: {normalizado}"
            )
        encontrados[normalizado] = empresa.pk
        empresa.cnpj = normalizado
        empresa.save(update_fields=["cnpj"])


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0003_empresa_multiplos_consultores"),
    ]

    operations = [
        migrations.RunPython(normalizar_cnpjs, migrations.RunPython.noop),
        migrations.RemoveField(
            model_name="empresa",
            name="melhor_horario",
        ),
        migrations.AlterField(
            model_name="empresa",
            name="cidade",
            field=models.CharField(max_length=120),
        ),
        migrations.AlterField(
            model_name="empresa",
            name="cnpj",
            field=models.CharField(max_length=20, validators=[core.validators.validar_cnpj]),
        ),
        migrations.AlterField(
            model_name="empresa",
            name="email",
            field=models.EmailField(max_length=254),
        ),
        migrations.AlterField(
            model_name="empresa",
            name="estado",
            field=models.CharField(max_length=2),
        ),
        migrations.AlterField(
            model_name="empresa",
            name="responsavel",
            field=models.CharField(max_length=120),
        ),
        migrations.AlterField(
            model_name="empresa",
            name="telefone",
            field=models.CharField(max_length=40),
        ),
        migrations.AddConstraint(
            model_name="empresa",
            constraint=models.UniqueConstraint(
                condition=~models.Q(cnpj=""),
                fields=("cnpj",),
                name="empresa_cnpj_unico_quando_informado",
            ),
        ),
    ]
