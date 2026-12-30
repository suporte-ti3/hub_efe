from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import MethodNotAllowed, PermissionDenied
from rest_framework.response import Response

from .models import Empresa, Questionario
from .permissions import empresas_visiveis, exigir_acesso, is_admin_efe, is_equipe
from .serializers import EmpresaSerializer, QuestionarioSerializer


class EmpresaViewSet(viewsets.ModelViewSet):
    serializer_class = EmpresaSerializer

    def get_queryset(self):
        return empresas_visiveis(self.request.user)

    def perform_create(self, serializer):
        if is_equipe(self.request.user):
            raise PermissionDenied("Cadastre a empresa pelo formulário e informe o e-mail do cliente.")
        user = self.request.user
        nome = getattr(getattr(user, "profile", None), "nome", "") or user.get_full_name() or user.get_username()
        empresa = serializer.save(user=user, email=user.email, responsavel=nome)
        Questionario.objects.get_or_create(empresa=empresa)

    def perform_update(self, serializer):
        empresa = self.get_object()
        if empresa.user_id != self.request.user.id and not is_admin_efe(self.request.user):
            raise PermissionDenied("Somente o cliente proprietário ou um administrador pode alterar a empresa pela API.")
        serializer.save()

    def perform_destroy(self, instance):
        if not is_admin_efe(self.request.user):
            raise PermissionDenied("Somente administradores podem excluir empresas.")
        instance.delete()

    @action(detail=True, methods=["get"])
    def scores(self, request, pk=None):
        empresa = self.get_object()
        exigir_acesso(empresa, request.user)
        q, _ = Questionario.objects.get_or_create(empresa=empresa)
        return Response(q.recalcular())


class QuestionarioViewSet(viewsets.ModelViewSet):
    serializer_class = QuestionarioSerializer

    def get_queryset(self):
        return Questionario.objects.filter(empresa__in=empresas_visiveis(self.request.user))

    def perform_create(self, serializer):
        raise MethodNotAllowed("POST", detail="O questionário é criado automaticamente com a empresa.")

    def perform_update(self, serializer):
        q = serializer.save()
        q.recalcular()

    def perform_destroy(self, instance):
        if not is_admin_efe(self.request.user):
            raise PermissionDenied("Somente administradores podem excluir questionários.")
        instance.delete()
