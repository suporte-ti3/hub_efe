"""Funções reconhecidas pelo Hub, em ordem de precedência."""
ROLES = ("AdminMaster", "Admin", "User")

def resolve_role(claims):
    """Retorna a função reconhecida de maior privilégio."""
    roles = claims.get("roles", [])
    return next((role for role in ROLES if role in roles), None)
