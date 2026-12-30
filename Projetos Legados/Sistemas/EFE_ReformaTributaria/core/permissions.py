from django.conf import settings
from django.core.exceptions import PermissionDenied

from .models import UserRole


def papeis(user):
    if not user.is_authenticated:
        return set()
    r = set(UserRole.objects.filter(user=user).values_list("role", flat=True))
    if user.is_superuser:
        r.add(UserRole.ADMIN)
    if user.email.lower() == settings.MASTER_ADMIN_EMAIL.lower():
        r.add(UserRole.ADMIN)
    return r


def is_equipe(user):
    return bool(papeis(user) & {UserRole.ADMIN, UserRole.CONSULTOR})


def is_admin_efe(user):
    return UserRole.ADMIN in papeis(user)


def is_master_admin(user):
    return user.is_authenticated and user.email.lower() == settings.MASTER_ADMIN_EMAIL.lower()


def empresas_visiveis(user):
    from django.db.models import Q

    from .models import Empresa

    if is_admin_efe(user):
        return Empresa.objects.all()
    return Empresa.objects.filter(Q(user=user) | Q(consultores=user)).distinct()


def exigir_acesso(empresa, user):
    if not empresa.pode_acessar(user):
        raise PermissionDenied("Você não tem acesso a esta empresa.")
