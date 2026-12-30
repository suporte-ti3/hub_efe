from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0005_contas_confirmadas_e_papeis_exclusivos"),
    ]

    operations = [
        migrations.RemoveField(
            model_name="profile",
            name="email_confirmado_em",
        ),
    ]
