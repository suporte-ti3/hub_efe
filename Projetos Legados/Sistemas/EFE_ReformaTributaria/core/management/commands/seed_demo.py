from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

from core import scoring
from core.models import ClientePrincipal, Empresa, Fornecedor, PlanoAcao, Questionario, UserRole

User = get_user_model()


class Command(BaseCommand):
    help = "Cria usuários e uma empresa de demonstração."

    def handle(self, *args, **options):
        admin, criado = User.objects.get_or_create(
            username="admin@efe.com.br", defaults={"email": "admin@efe.com.br", "is_staff": True, "is_superuser": True}
        )
        if criado:
            admin.set_password("efe12345")
            admin.save()
        UserRole.objects.get_or_create(user=admin, role=UserRole.ADMIN)

        consultor, criado = User.objects.get_or_create(
            username="consultor@efe.com.br", defaults={"email": "consultor@efe.com.br"}
        )
        if criado:
            consultor.set_password("efe12345")
            consultor.save()
        UserRole.objects.get_or_create(user=consultor, role=UserRole.CONSULTOR)
        UserRole.objects.filter(user=consultor, role=UserRole.CLIENTE).delete()

        cliente, criado = User.objects.get_or_create(
            username="cliente@empresa.com.br", defaults={"email": "cliente@empresa.com.br"}
        )
        if criado:
            cliente.set_password("efe12345")
            cliente.save()

        empresa, _ = Empresa.objects.get_or_create(
            razao_social="Comercial Modelo LTDA",
            defaults={
                "user": cliente,
                "cnpj": "11222333000181",
                "segmento": "Distribuição de alimentos",
                "regime_atual": "SN",
                "enquadramento": "EPP",
                "cidade": "Campinas",
                "estado": "SP",
                "responsavel": "Marina Alves",
                "telefone": "(11) 99999-9999",
                "email": "cliente@empresa.com.br",
                "status": "concluido",
            },
        )
        empresa.consultores.add(consultor)

        q, _ = Questionario.objects.get_or_create(empresa=empresa)
        q.etapa_atual = 6
        q.concluido = True
        q.vendas = {
            "consumidor_final": 20, "pequenas_empresas": 35, "medias_grandes": 30,
            "governo": 10, "exportacao": 0, "outros": 5,
        }
        q.credito_clientes = {"frequencia": "Sim, frequentemente", "perdeu_venda": "Sim", "comentario": "Clientes LR exigem crédito."}
        q.compras = {
            "materia_prima": 10, "revenda": 45, "embalagens": 8, "energia": 5,
            "servicos": 7, "fretes": 10, "folha": 12, "outros": 3,
        }
        q.volumes = {"compras_com_credito_mensal": 220000, "vendas_sujeitas_mensal": 400000}
        q.operacional = {"atividade": "Comércio (atacado/distribuição)", "estrutura": "Sim, mas não integrado"}
        q.receitas = {"receita_operacional_mensal": 380000, "alugueis": 5000, "comissoes": 0,
                      "bonificacoes": 8000, "financeiras": 1200, "outras": 0, "rbt12": 4_180_000}
        q.rbt12 = 4_180_000
        q.preparacao = {"conhecimento": "Razoavelmente informada", "estagio": "Sim, análise parcial",
                        "duvidas": "Como funciona o split payment?",
                        "acoes_tomadas": ["Análise de carteira de clientes", "Simulação de cenários"]}
        q.observacoes = "Empresa em expansão, próxima do limite do Simples."
        q.recalcular()

        if not empresa.plano_acao.exists():
            for acao in scoring.ACOES_PADRAO:
                PlanoAcao.objects.create(empresa=empresa, acao=acao, prioridade="Alta", meses=["Julho"])

        if not empresa.clientes_principais.exists():
            for i, (nome, tipo, regime, pct) in enumerate(
                [("Rede Sul Mercados", "PJ", "LR", 18), ("Distribuidora Alfa", "PJ", "LP", 12), ("Consumidor final", "PF", "Outro", 20)], 1
            ):
                ClientePrincipal.objects.create(empresa=empresa, ordem=i, nome=nome, tipo=tipo, regime=regime, percentual=pct)

        if not empresa.fornecedores.exists():
            for i, (nome, regime, tipo, pct) in enumerate(
                [("Indústria Beta", "LR", "Mercadorias", 40), ("Transportes Gama", "LP", "Fretes", 10)], 1
            ):
                Fornecedor.objects.create(empresa=empresa, ordem=i, nome=nome, regime=regime, tipo_fornecimento=tipo, percentual=pct)

        self.stdout.write(self.style.SUCCESS("Dados de demonstração criados. Senha padrão: efe12345"))
