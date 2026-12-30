def papeis(request):
    u = getattr(request, "user", None)
    if not u or not u.is_authenticated:
        return {"is_equipe": False, "is_admin_efe": False, "nome_usuario": "", "tipo_acesso": ""}
    from .models import UserRole
    from .permissions import papeis as papeis_do_usuario

    roles = papeis_do_usuario(u)
    if UserRole.ADMIN in roles:
        tipo_acesso = "Administrador"
    elif "consultor" in roles:
        tipo_acesso = "Consultor"
    else:
        tipo_acesso = "Cliente"
    nome_usuario = getattr(getattr(u, "profile", None), "nome", "") or u.get_full_name() or u.get_username()
    return {
        "is_equipe": bool(roles & {UserRole.ADMIN, UserRole.CONSULTOR}),
        "is_admin_efe": UserRole.ADMIN in roles,
        "meus_papeis": sorted(roles),
        "nome_usuario": nome_usuario,
        "tipo_acesso": tipo_acesso,
    }
