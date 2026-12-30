from __future__ import annotations

import pandas as pd


def normalizar_documento(serie: pd.Series) -> pd.Series:
    """Mantém somente os dígitos de CNPJ/CPF para permitir cruzamentos."""
    normalizada = serie.astype("string").str.replace(r"\D", "", regex=True)
    return normalizada.mask(normalizada.eq(""), pd.NA)


def substituir_texto_vazio_por_na(serie: pd.Series) -> pd.Series:
    """Converte textos vazios em NA antes da aplicação de fallbacks."""
    texto = serie.astype("string").str.strip()
    return texto.mask(texto.eq(""), pd.NA)
