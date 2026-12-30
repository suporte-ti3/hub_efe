"""Persistência JSON local, com gravação atômica e validação."""

import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import RLock

BASE_DIR = Path(__file__).resolve().parent.parent
PREFERENCES = Path(os.environ.get("LOCALAPPDATA") or Path.home() / ".local" / "share") / "Hub EFE" / "preferences.json"
KNOWLEDGE = BASE_DIR / "chatbot" / "knowledge.json"
LOCK = RLock()
OPTIONS = {
    "theme": ("gravitec", "solucoes", "presente", "contabilidade", "bpo"),
    "startSection": ("catalogo", "recentes", "uso", "duvidas", "suporte", "configuracoes"),
    "sidebar": ("expanded", "compact"),
    "density": ("comfortable", "compact"),
}


def read_json(path, default=None):
    """Lê o arquivo sem substituir dados inválidos silenciosamente."""
    with LOCK:
        if not path.exists() and default is not None:
            return default
        return json.loads(path.read_text(encoding="utf-8"))


def write_json(path, data):
    """Substitui o arquivo somente após concluir a gravação."""
    with LOCK:
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = None
        try:
            with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                    delete=False, suffix=".tmp") as stream:
                temporary = Path(stream.name)
                json.dump(data, stream, ensure_ascii=False, indent=4)
                stream.write("\n")
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, path)
        finally:
            if temporary is not None and temporary.exists():
                temporary.unlink()


def validate_preferences(data):
    if not isinstance(data, dict) or set(data) != set(OPTIONS):
        raise ValueError("Preferências inválidas.")
    if any(data[key] not in values for key, values in OPTIONS.items()):
        raise ValueError("Valor de preferência inválido.")


def validate_knowledge(data):
    def nonempty(value):
        return isinstance(value, str) and bool(value.strip())

    if not isinstance(data, dict):
        raise ValueError("Base inválida.")
    bot = data.get("bot", {})
    messages = bot.get("messages", {})
    if not nonempty(bot.get("name")) or not all(nonempty(messages.get(k)) for k in ("saudacao", "despedida")):
        raise ValueError("Mensagens do bot inválidas.")
    seen = {"root"}

    def visit(items):
        if not isinstance(items, list):
            raise ValueError("Categorias inválidas.")
        for item in items:
            identifier = item.get("id")
            if not nonempty(identifier) or identifier in seen or not nonempty(item.get("title")):
                raise ValueError("Identificador ou título inválido.")
            seen.add(identifier)
            if ("options" in item) == ("response" in item):
                raise ValueError("Tipo de conhecimento inválido.")
            if "options" in item:
                if not nonempty(item.get("message")):
                    raise ValueError("Mensagem inválida.")
                visit(item["options"])
            else:
                lines = item["response"]
                if not isinstance(lines, list) or not all(isinstance(line, str) for line in lines) or not nonempty("\n".join(lines)):
                    raise ValueError("Resposta inválida.")

    visit(data.get("system", {}).get("master_categories"))
