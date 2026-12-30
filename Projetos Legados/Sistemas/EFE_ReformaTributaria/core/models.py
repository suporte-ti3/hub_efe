import uuid

from django.conf import settings
from django.db import models

from .validators import somente_digitos, validar_cnpj


class Base(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        abstract = True


class Profile(Base):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profile")
    nome = models.CharField(max_length=120, blank=True, default="")
    email = models.EmailField(blank=True, default="")
    telefone = models.CharField(max_length=40, blank=True, default="")
    cargo = models.CharField(max_length=80, blank=True, default="")
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.nome or self.user.get_username()


class UserRole(Base):
    ADMIN, CONSULTOR, CLIENTE = "admin", "consultor", "cliente"
    ROLES = [(ADMIN, "Administrador"), (CONSULTOR, "Consultor"), (CLIENTE, "Cliente")]

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="roles")
    role = models.CharField(max_length=20, choices=ROLES)

    class Meta:
        unique_together = ("user", "role")

    def __str__(self):
        return f"{self.user} - {self.role}"


FUNIL_STATUS = [
    ("lead", "Lead"),
    ("questionario_enviado", "Questionário Enviado"),
    ("em_preenchimento", "Em Preenchimento"),
    ("concluido", "Concluído"),
    ("analise_tecnica", "Análise Técnica"),
    ("relatorio_entregue", "Relatório Entregue"),
    ("acompanhamento", "Acompanhamento"),
    ("encerrado", "Projeto Encerrado"),
]

REGIMES = [("SN", "Simples Nacional"), ("LP", "Lucro Presumido"), ("LR", "Lucro Real"), ("Outro", "Outro")]
ENQUADRAMENTOS = [("ME", "ME"), ("EPP", "EPP"), ("MEI", "MEI")]


class Empresa(Base):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="empresas")
    consultores = models.ManyToManyField(
        settings.AUTH_USER_MODEL, blank=True, related_name="carteira"
    )
    razao_social = models.CharField(max_length=200)
    nome_fantasia = models.CharField(max_length=200, blank=True, default="")
    cnpj = models.CharField(max_length=20, validators=[validar_cnpj])
    segmento = models.CharField(max_length=120, blank=True, default="")
    regime_atual = models.CharField(max_length=20, choices=REGIMES, blank=True, default="SN")
    enquadramento = models.CharField(max_length=10, choices=ENQUADRAMENTOS, blank=True, default="EPP")
    telefone = models.CharField(max_length=40)
    email = models.EmailField()
    cidade = models.CharField(max_length=120)
    estado = models.CharField(max_length=2)
    responsavel = models.CharField(max_length=120)
    status = models.CharField(max_length=40, choices=FUNIL_STATUS, default="lead")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["cnpj"],
                condition=~models.Q(cnpj=""),
                name="empresa_cnpj_unico_quando_informado",
            )
        ]

    def __str__(self):
        return self.razao_social

    def save(self, *args, **kwargs):
        self.cnpj = somente_digitos(self.cnpj)
        super().save(*args, **kwargs)

    def pode_acessar(self, user):
        if user.is_superuser:
            return True
        if self.user_id == user.id or self.consultores.filter(pk=user.pk).exists():
            return True
        return UserRole.objects.filter(user=user, role=UserRole.ADMIN).exists()


class Questionario(Base):
    empresa = models.OneToOneField(Empresa, on_delete=models.CASCADE, related_name="questionario")
    etapa_atual = models.PositiveIntegerField(default=1)
    concluido = models.BooleanField(default=False)
    concluido_em = models.DateTimeField(null=True, blank=True)

    faturamento_anual = models.DecimalField(max_digits=16, decimal_places=2, null=True, blank=True)
    rbt12 = models.DecimalField(max_digits=16, decimal_places=2, null=True, blank=True)

    vendas = models.JSONField(default=dict, blank=True)
    credito_clientes = models.JSONField(default=dict, blank=True)
    compras = models.JSONField(default=dict, blank=True)
    volumes = models.JSONField(default=dict, blank=True)
    operacional = models.JSONField(default=dict, blank=True)
    receitas = models.JSONField(default=dict, blank=True)
    preparacao = models.JSONField(default=dict, blank=True)
    observacoes = models.TextField(blank=True, default="")

    score_preparacao = models.IntegerField(null=True, blank=True)
    score_risco = models.IntegerField(null=True, blank=True)
    score_geral = models.IntegerField(null=True, blank=True)
    score_credito = models.IntegerField(null=True, blank=True)
    score_economia = models.IntegerField(null=True, blank=True)
    score_hibrido = models.IntegerField(null=True, blank=True)
    classificacao_risco = models.CharField(max_length=20, blank=True, default="")
    modelo_recomendado = models.CharField(max_length=30, blank=True, default="")
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Questionário de {self.empresa}"

    def como_dict(self):
        return {
            "vendas": self.vendas or {},
            "credito_clientes": self.credito_clientes or {},
            "compras": self.compras or {},
            "volumes": self.volumes or {},
            "operacional": self.operacional or {},
            "receitas": self.receitas or {},
            "preparacao": self.preparacao or {},
            "observacoes": self.observacoes,
        }

    def recalcular(self, salvar=True):
        from .scoring import calcular_scores

        s = calcular_scores(self.como_dict())
        self.score_preparacao = s["preparacao"]
        self.score_risco = s["risco"]
        self.score_credito = s["credito"]
        self.score_economia = s["economia"]
        self.score_hibrido = s["hibrido"]
        self.score_geral = s["geral"]
        self.classificacao_risco = s["classificacao"]
        self.modelo_recomendado = s["modelo"]
        if salvar:
            self.save()
        return s


class ClientePrincipal(Base):
    empresa = models.ForeignKey(Empresa, on_delete=models.CASCADE, related_name="clientes_principais")
    ordem = models.PositiveIntegerField(default=1)
    nome = models.CharField(max_length=160, blank=True, default="")
    tipo = models.CharField(max_length=10, blank=True, default="PJ")  # PF / PJ
    regime = models.CharField(max_length=20, blank=True, default="")
    percentual = models.DecimalField(max_digits=6, decimal_places=2, default=0)

    class Meta:
        ordering = ["ordem"]


class Fornecedor(Base):
    empresa = models.ForeignKey(Empresa, on_delete=models.CASCADE, related_name="fornecedores")
    ordem = models.PositiveIntegerField(default=1)
    nome = models.CharField(max_length=160, blank=True, default="")
    regime = models.CharField(max_length=20, blank=True, default="")
    tipo_fornecimento = models.CharField(max_length=120, blank=True, default="")
    percentual = models.DecimalField(max_digits=6, decimal_places=2, default=0)

    class Meta:
        ordering = ["ordem"]


class PlanoAcao(Base):
    empresa = models.ForeignKey(Empresa, on_delete=models.CASCADE, related_name="plano_acao")
    acao = models.CharField(max_length=240)
    prioridade = models.CharField(max_length=20, blank=True, default="Média")
    responsavel = models.CharField(max_length=120, blank=True, default="")
    prazo = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=20, default="pendente")
    meses = models.JSONField(default=list, blank=True)

    class Meta:
        ordering = ["created_at"]


class NotaConsultor(Base):
    empresa = models.ForeignKey(Empresa, on_delete=models.CASCADE, related_name="notas")
    autor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    tipo = models.CharField(max_length=30, default="anotacao")  # anotacao | reuniao | visita
    texto = models.TextField()

    class Meta:
        ordering = ["-created_at"]
