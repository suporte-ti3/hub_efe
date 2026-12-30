from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from core.models import Empresa, Profile, Questionario, UserRole


class Command(BaseCommand):
    help = "Mantém apenas as três contas e a empresa oficial de demonstração."

    def add_arguments(self, parser):
        parser.add_argument("--confirmar", action="store_true")

    def handle(self, *args, **options):
        if not options["confirmar"]:
            raise CommandError("Use --confirmar para executar a limpeza destrutiva.")

        User = get_user_model()
        emails = ["admin@efe.com.br", "consultor@efe.com.br", "cliente@empresa.com.br"]
        if User.objects.filter(email__in=emails).count() != 3:
            raise CommandError("As três contas oficiais de demonstração não foram encontradas.")

        with transaction.atomic():
            admin = User.objects.get(email="admin@efe.com.br")
            consultor = User.objects.get(email="consultor@efe.com.br")
            cliente = User.objects.get(email="cliente@empresa.com.br")
            empresa = Empresa.objects.get(razao_social="Comercial Modelo LTDA")

            Empresa.objects.exclude(pk=empresa.pk).delete()
            User.objects.exclude(email__in=emails).delete()

            usuarios = [
                (admin, "Administrador Mestre EFE", UserRole.ADMIN),
                (consultor, "Consultor EFE", UserRole.CONSULTOR),
                (cliente, "Cliente Demonstração", UserRole.CLIENTE),
            ]
            for user, nome, papel in usuarios:
                user.username = user.email
                user.first_name = nome
                user.is_active = True
                user.save(update_fields=["username", "first_name", "is_active"])
                Profile.objects.update_or_create(
                    user=user,
                    defaults={"nome": nome, "email": user.email},
                )
                UserRole.objects.filter(user=user).delete()
                UserRole.objects.create(user=user, role=papel)

            admin.is_staff = True
            admin.is_superuser = True
            admin.save(update_fields=["is_staff", "is_superuser"])
            for user in (consultor, cliente):
                user.is_staff = False
                user.is_superuser = False
                user.save(update_fields=["is_staff", "is_superuser"])

            empresa.user = cliente
            empresa.cnpj = "11222333000181"
            empresa.telefone = "(11) 99999-9999"
            empresa.email = cliente.email
            empresa.cidade = "Campinas"
            empresa.estado = "SP"
            empresa.responsavel = cliente.profile.nome
            empresa.save()
            empresa.consultores.set([consultor])
            Questionario.objects.get_or_create(empresa=empresa)

        self.stdout.write(self.style.SUCCESS("Limpeza concluída com dados demonstrativos consistentes."))
