import sqlite3
from datetime import datetime
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "Cria um backup consistente do banco SQLite e remove cópias antigas."

    def add_arguments(self, parser):
        parser.add_argument("--keep", type=int, default=14, help="Quantidade máxima de backups mantidos.")

    def handle(self, *args, **options):
        database = settings.DATABASES["default"]
        if database["ENGINE"] != "django.db.backends.sqlite3":
            raise CommandError("Este comando de backup é exclusivo para SQLite.")

        origem = Path(database["NAME"]).resolve()
        if not origem.is_file():
            raise CommandError(f"Banco não encontrado: {origem}")

        pasta = Path(settings.BASE_DIR, "backups")
        pasta.mkdir(parents=True, exist_ok=True)
        destino = pasta / f"db-{datetime.now():%Y%m%d-%H%M%S}.sqlite3"

        with sqlite3.connect(origem) as banco_origem, sqlite3.connect(destino) as banco_destino:
            banco_origem.backup(banco_destino)
            resultado = banco_destino.execute("PRAGMA integrity_check").fetchone()[0]
            if resultado != "ok":
                destino.unlink(missing_ok=True)
                raise CommandError(f"Falha na verificação do backup: {resultado}")

        backups = sorted(pasta.glob("db-*.sqlite3"), key=lambda item: item.stat().st_mtime, reverse=True)
        for antigo in backups[max(1, options["keep"]):]:
            antigo.unlink()

        self.stdout.write(self.style.SUCCESS(f"Backup criado e verificado: {destino}"))
