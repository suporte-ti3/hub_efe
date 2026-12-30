from django import template

register = template.Library()


@register.filter
def get(d, key):
    """Acessa dicionários por chave dinâmica dentro do template."""
    if not d:
        return ""
    try:
        v = d.get(key, "")
    except AttributeError:
        return ""
    return "" if v is None else v


@register.filter
def contem(lista, valor):
    return bool(lista) and valor in lista


@register.filter
def item(lista, i):
    try:
        return lista[i]
    except (IndexError, TypeError, KeyError):
        return None


@register.filter
def dash_offset(valor):
    """Comprimento do arco preenchido de um gauge SVG (raio 54, semicírculo)."""
    try:
        v = max(0.0, min(100.0, float(valor or 0)))
    except (TypeError, ValueError):
        v = 0.0
    total = 169.6
    return round(total - total * v / 100, 1)
