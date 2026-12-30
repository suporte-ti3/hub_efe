import re

from django.core.exceptions import ValidationError


def somente_digitos(valor):
    return re.sub(r"\D", "", valor or "")


def cnpj_valido(valor):
    digitos = somente_digitos(valor)
    if len(digitos) != 14 or len(set(digitos)) == 1:
        return False

    numeros = [int(digito) for digito in digitos]
    for tamanho in (12, 13):
        base = numeros[:tamanho]
        pesos = list(range(tamanho - 7, 1, -1)) + list(range(9, 1, -1))
        pesos = pesos[-tamanho:]
        verificador = 11 - (sum(numero * peso for numero, peso in zip(base, pesos)) % 11)
        verificador = 0 if verificador >= 10 else verificador
        if numeros[tamanho] != verificador:
            return False
    return True


def validar_cnpj(valor):
    if not cnpj_valido(valor):
        raise ValidationError("Informe um CNPJ válido.", code="cnpj_invalido")
