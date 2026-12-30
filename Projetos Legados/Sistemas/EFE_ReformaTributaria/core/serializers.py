from rest_framework import serializers

from .models import ClientePrincipal, Empresa, Fornecedor, PlanoAcao, Questionario
from .validators import somente_digitos, validar_cnpj


class QuestionarioSerializer(serializers.ModelSerializer):
    class Meta:
        model = Questionario
        fields = "__all__"
        read_only_fields = [
            "empresa", "etapa_atual", "concluido", "concluido_em",
            "score_geral", "score_risco", "score_preparacao", "score_credito",
            "score_economia", "score_hibrido", "classificacao_risco", "modelo_recomendado",
        ]


class EmpresaSerializer(serializers.ModelSerializer):
    questionario = QuestionarioSerializer(read_only=True)

    class Meta:
        model = Empresa
        fields = "__all__"
        read_only_fields = ["user", "consultores", "responsavel", "email", "status"]

    def validate_cnpj(self, value):
        cnpj = somente_digitos(value)
        validar_cnpj(cnpj)
        queryset = Empresa.objects.exclude(pk=getattr(self.instance, "pk", None)).filter(cnpj=cnpj)
        if queryset.exists():
            raise serializers.ValidationError("Já existe uma empresa cadastrada com este CNPJ.")
        return cnpj


class ClienteSerializer(serializers.ModelSerializer):
    class Meta:
        model = ClientePrincipal
        fields = "__all__"


class FornecedorSerializer(serializers.ModelSerializer):
    class Meta:
        model = Fornecedor
        fields = "__all__"


class PlanoAcaoSerializer(serializers.ModelSerializer):
    class Meta:
        model = PlanoAcao
        fields = "__all__"
