
import os
import shutil
import unicodedata

from pathlib import Path
from datetime import datetime

import config as c


class FileOrganizer:
    """
    Classe responsável pelas regras de organização
    e movimentação dos arquivos.
    """

    def __init__(self, directory, folder_name, progress_callback=None):
        self.directory = Path(directory)
        self.folder_name = folder_name.strip()
        self.progress_callback = progress_callback

        self.created_folders = set()
        self.errors = []

        if not self.directory.exists() or not self.directory.is_dir():
            raise ValueError("O diretório informado não é válido.")

        if not self.folder_name:
            raise ValueError("Informe um nome para as subpastas.")

    # ==========================================
    # FUNÇÕES AUXILIARES
    # ==========================================

    def _get_files(self):
        """Retorna somente os arquivos do diretório selecionado."""

        return [
            Path(entry.path)
            for entry in os.scandir(self.directory)
            if entry.is_file(follow_symlinks=False)
        ]

    def _get_folder(self, name):
        """Cria uma subpasta sem sobrescrever diretórios existentes."""

        folder = self.directory / name

        if folder not in self.created_folders:
            if folder.exists():
                raise FileExistsError(
                    f"A pasta '{name}' já existe."
                )

            folder.mkdir()
            self.created_folders.add(folder)

        return folder

    def _move_file(self, file, folder):
        """Move um arquivo sem sobrescrever outro arquivo."""

        destination = folder / file.name

        if destination.exists():
            raise FileExistsError(
                f"Já existe um arquivo chamado '{file.name}'."
            )

        shutil.move(str(file), str(destination))

    def _notify_progress(self, processed, total, filename):
        """Notifica a interface sobre o andamento."""

        if self.progress_callback:
            self.progress_callback(processed, total, filename)

    def _get_result(self, total, processed):
        """Retorna um resumo do processamento."""

        return {
            "found": total,
            "processed": processed,
            "errors": self.errors,
            "folders": [
                folder.name
                for folder in self.created_folders
            ],
            "folders_created": len(self.created_folders)
        }

    def _get_folder_name(self, index):
        """Gera nomes numerados para as subpastas."""

        return f"{self.folder_name}({index})"

    # ==========================================
    # 1. SEPARAÇÃO POR QUANTIDADE
    # ==========================================

    def by_quantity(self, quantity):
        """
        Distribui os arquivos em subpastas com
        uma quantidade máxima de arquivos.
        """

        if quantity <= 0:
            raise ValueError("A quantidade deve ser maior que zero.")

        files = self._get_files()

        total = len(files)
        processed = 0

        for index, file in enumerate(files):

            folder_number = (index // quantity) + 1
            folder = self._get_folder(
                self._get_folder_name(folder_number)
            )

            try:
                self._move_file(file, folder)
                processed += 1

            except Exception as error:
                self.errors.append({
                    "file": file.name,
                    "error": str(error)
                })

            self._notify_progress(processed, total, file.name)

        return self._get_result(total, processed)

    # ==========================================
    # 2. SEPARAÇÃO POR TAMANHO
    # ==========================================

    def by_size(self, max_size, unit="MB"):
        """
        Distribui os arquivos respeitando o limite
        máximo de tamanho por subpasta.

        Arquivos maiores que o limite ficam sozinhos.
        """

        if max_size <= 0:
            raise ValueError("O tamanho deve ser maior que zero.")

        unit = unit.upper()

        if unit not in c.SIZE_UNITS:
            raise ValueError("Unidade de tamanho inválida.")

        max_size_bytes = max_size * c.SIZE_UNITS[unit]

        files = self._get_files()

        total = len(files)
        processed = 0

        folder_number = 1
        current_size = 0
        current_folder = None

        for file in files:

            try:
                file_size = file.stat().st_size

                # Arquivo individual maior que o limite
                if file_size > max_size_bytes:

                    folder = self._get_folder(
                        self._get_folder_name(folder_number)
                    )

                    self._move_file(file, folder)

                    processed += 1
                    folder_number += 1
                    current_folder = None
                    current_size = 0

                else:

                    # Verifica se precisa iniciar outra pasta
                    if (
                        current_folder is None
                        or current_size + file_size > max_size_bytes
                    ):

                        current_folder = self._get_folder(
                            self._get_folder_name(folder_number)
                        )

                        folder_number += 1
                        current_size = 0

                    self._move_file(file, current_folder)

                    current_size += file_size
                    processed += 1

            except Exception as error:
                self.errors.append({
                    "file": file.name,
                    "error": str(error)
                })

            self._notify_progress(processed, total, file.name)

        return self._get_result(total, processed)

    # ==========================================
    # 3. SEPARAÇÃO POR DATA DE CRIAÇÃO
    # ==========================================

    def by_date(self, period="month"):
        """
        Agrupa os arquivos pela data de criação.

        period:
            month = MM.AAAA
            year  = AAAA
        """

        if period not in ("month", "year"):
            raise ValueError("Período de data inválido.")

        files = self._get_files()

        total = len(files)
        processed = 0

        for file in files:

            try:
                creation_time = file.stat().st_ctime

                creation_date = datetime.fromtimestamp(
                    creation_time
                )

                if period == "month":
                    date_suffix = creation_date.strftime("%m.%Y")

                else:
                    date_suffix = creation_date.strftime("%Y")

                folder_name = f"{self.folder_name}_{date_suffix}"

                folder = self._get_folder(folder_name)

                self._move_file(file, folder)

                processed += 1

            except Exception as error:
                self.errors.append({
                    "file": file.name,
                    "error": str(error)
                })

            self._notify_progress(processed, total, file.name)

        return self._get_result(total, processed)

    # ==========================================
    # 4. SEPARAÇÃO POR EXTENSÃO
    # ==========================================

    def by_extension(self):
        """
        Agrupa os arquivos conforme suas extensões.
        """

        files = self._get_files()

        total = len(files)
        processed = 0

        for file in files:

            try:
                extension = file.suffix.lstrip(".").upper()

                if not extension:
                    extension = c.DEFAULT_EXTENSION

                folder_name = f"{self.folder_name}_{extension}"

                folder = self._get_folder(folder_name)

                self._move_file(file, folder)

                processed += 1

            except Exception as error:
                self.errors.append({
                    "file": file.name,
                    "error": str(error)
                })

            self._notify_progress(processed, total, file.name)

        return self._get_result(total, processed)

    # ==========================================
    # 5. SEPARAÇÃO POR ORDEM ALFABÉTICA
    # ==========================================

    def by_alphabetical(self):
        """
        Agrupa os arquivos pela primeira letra
        de seus nomes.
        """

        files = self._get_files()

        total = len(files)
        processed = 0

        for file in files:

            try:
                first_character = file.stem[0].upper()

                # Normaliza caracteres acentuados
                normalized = unicodedata.normalize(
                    "NFKD", first_character
                )

                letter = "".join(
                    char for char in normalized
                    if not unicodedata.combining(char)
                )

                # Aceita somente letras de A até Z
                if not letter or not ("A" <= letter[0] <= "Z"):
                    letter = "OUTROS"
                else:
                    letter = letter[0]

                folder = self._get_folder(letter)

                self._move_file(file, folder)

                processed += 1

            except Exception as error:
                self.errors.append({
                    "file": file.name,
                    "error": str(error)
                })

            self._notify_progress(processed, total, file.name)

        return self._get_result(total, processed)
