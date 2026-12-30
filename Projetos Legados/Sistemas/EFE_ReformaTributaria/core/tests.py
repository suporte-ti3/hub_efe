from django.contrib.auth import get_user_model
from django.contrib.auth.tokens import default_token_generator
from django.conf import settings
from django.test import TestCase
from django.urls import NoReverseMatch, reverse
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

from .forms import EmpresaForm
from .models import Empresa, NotaConsultor, Questionario, UserRole


class DiagnosticoSemDocumentosTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="cliente@teste.com.br",
            email="cliente@teste.com.br",
            password="senha-segura-123",
        )
        self.empresa = Empresa.objects.create(
            user=self.user,
            razao_social="Empresa Teste LTDA",
        )
        Questionario.objects.create(empresa=self.empresa)
        self.client.force_login(self.user)

    def test_diagnostico_funciona_sem_modulo_de_documentos(self):
        response = self.client.get(reverse("diagnostico", args=[self.empresa.id]))

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "Anexar documento")
        self.assertNotContains(response, 'enctype="multipart/form-data"')

    def test_rota_de_upload_foi_removida(self):
        with self.assertRaises(NoReverseMatch):
            reverse("upload_documento", args=[self.empresa.id])


class FluxosDeNavegacaoTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="navegacao@teste.com.br",
            email="navegacao@teste.com.br",
            password="senha-original-123",
        )

    def test_home_direciona_usuario_logado_para_novo_diagnostico(self):
        self.client.force_login(self.user)

        response = self.client.get(reverse("home"))

        self.assertContains(response, reverse("empresa_nova"))
        self.assertContains(response, "Iniciar novo diagnóstico")
        self.assertContains(response, reverse("painel"))
        self.assertNotContains(response, reverse("registro"))

    def test_senhas_diferentes_exibem_erro_e_nao_alteram_senha(self):
        uid = urlsafe_base64_encode(force_bytes(self.user.pk))
        token = default_token_generator.make_token(self.user)
        primeira_resposta = self.client.get(
            reverse("password_reset_confirm", kwargs={"uidb64": uid, "token": token})
        )
        formulario_url = primeira_resposta.url

        response = self.client.post(
            formulario_url,
            {"new_password1": "Nova-senha-segura-123", "new_password2": "Outra-senha-segura-456"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Os dois campos de senha não correspondem")
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("senha-original-123"))


class AcessosDeEmpresaTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.cliente = User.objects.create_user("cliente@teste.com", email="cliente@teste.com", password="senha")
        self.consultor_1 = User.objects.create_user("consultor1@teste.com", email="consultor1@teste.com", password="senha")
        self.consultor_2 = User.objects.create_user("consultor2@teste.com", email="consultor2@teste.com", password="senha")
        self.admin = User.objects.create_user("admin@teste.com", email="admin@teste.com", password="senha")
        for consultor in (self.consultor_1, self.consultor_2):
            UserRole.objects.filter(user=consultor, role=UserRole.CLIENTE).delete()
            UserRole.objects.create(user=consultor, role=UserRole.CONSULTOR)
        UserRole.objects.filter(user=self.admin, role=UserRole.CLIENTE).delete()
        UserRole.objects.create(user=self.admin, role=UserRole.ADMIN)

    def dados_empresa(self, **extras):
        dados = {
            "razao_social": "Empresa de Acessos LTDA",
            "cnpj": "11.222.333/0001-81",
            "telefone": "(11) 99999-9999",
            "email": "cliente@teste.com",
            "cidade": "São Paulo",
            "estado": "sp",
            "responsavel": "Cliente Teste",
        }
        dados.update(extras)
        return dados

    def test_consultor_so_cria_empresa_para_cliente_existente_e_vincula_a_si_mesmo(self):
        form = EmpresaForm(
            self.dados_empresa(cliente_email=self.cliente.email, consultores=[self.consultor_2.pk]),
            usuario=self.consultor_1,
        )

        self.assertTrue(form.is_valid(), form.errors)
        empresa = form.save(commit=False)
        empresa.user = form.cliente
        empresa.save()
        form.save_m2m()

        self.assertEqual(empresa.user, self.cliente)
        self.assertQuerySetEqual(empresa.consultores.all(), [self.consultor_1])

    def test_equipe_nao_cria_empresa_para_email_sem_conta_de_cliente(self):
        form = EmpresaForm(
            self.dados_empresa(cliente_email="inexistente@teste.com"),
            usuario=self.consultor_1,
        )

        self.assertFalse(form.is_valid())
        self.assertIn("Não existe uma conta de cliente", form.errors["cliente_email"][0])

    def test_admin_pode_vincular_varios_consultores(self):
        form = EmpresaForm(
            self.dados_empresa(
                cliente_email=self.cliente.email,
                consultores=[self.consultor_1.pk, self.consultor_2.pk],
            ),
            usuario=self.admin,
        )

        self.assertTrue(form.is_valid(), form.errors)
        empresa = form.save(commit=False)
        empresa.user = form.cliente
        empresa.save()
        form.save_m2m()

        self.assertSetEqual(set(empresa.consultores.all()), {self.consultor_1, self.consultor_2})

    def test_consultor_nao_consegue_alterar_acessos_na_edicao(self):
        empresa = Empresa.objects.create(user=self.cliente, razao_social="Empresa Protegida")
        empresa.consultores.add(self.consultor_1)
        form = EmpresaForm(
            self.dados_empresa(consultores=[self.consultor_2.pk]),
            instance=empresa,
            usuario=self.consultor_1,
        )

        self.assertNotIn("consultores", form.fields)
        self.assertTrue(form.is_valid(), form.errors)
        form.save()
        self.assertQuerySetEqual(empresa.consultores.all(), [self.consultor_1])

    def test_cliente_pode_alterar_lista_de_consultores(self):
        empresa = Empresa.objects.create(user=self.cliente, razao_social="Empresa do Cliente")
        empresa.consultores.add(self.consultor_1)
        form = EmpresaForm(
            self.dados_empresa(consultores=[self.consultor_2.pk]),
            instance=empresa,
            usuario=self.cliente,
        )

        self.assertTrue(form.is_valid(), form.errors)
        form.save()
        self.assertQuerySetEqual(empresa.consultores.all(), [self.consultor_2])

    def test_cnpj_invalido_e_rejeitado(self):
        form = EmpresaForm(
            self.dados_empresa(cnpj="11.111.111/1111-11"),
            usuario=self.cliente,
        )

        self.assertFalse(form.is_valid())
        self.assertIn("Informe um CNPJ válido", form.errors["cnpj"][0])

    def test_cnpj_duplicado_e_rejeitado_mesmo_com_formatacao_diferente(self):
        Empresa.objects.create(
            user=self.cliente,
            razao_social="Empresa Existente",
            cnpj="11222333000181",
            telefone="11999999999",
            email=self.cliente.email,
            cidade="São Paulo",
            estado="SP",
            responsavel="Cliente Teste",
        )
        form = EmpresaForm(
            self.dados_empresa(cnpj="11.222.333/0001-81"),
            usuario=self.cliente,
        )

        self.assertFalse(form.is_valid())
        self.assertIn("Já existe uma empresa cadastrada", form.errors["cnpj"][0])

    def test_criacao_pelo_cliente_preenche_responsavel_e_email_da_conta(self):
        self.cliente.profile.nome = "Nome do Cliente"
        self.cliente.profile.save(update_fields=["nome"])
        self.client.force_login(self.cliente)

        response = self.client.post(reverse("empresa_nova"), self.dados_empresa())

        self.assertEqual(response.status_code, 302)
        empresa = Empresa.objects.get(cnpj="11222333000181")
        self.assertEqual(empresa.user, self.cliente)
        self.assertEqual(empresa.responsavel, "Nome do Cliente")
        self.assertEqual(empresa.email, self.cliente.email)
        self.assertEqual(empresa.estado, "SP")

    def test_criacao_pelo_consultor_usa_dados_do_cliente_informado(self):
        self.cliente.profile.nome = "Cliente Vinculado"
        self.cliente.profile.save(update_fields=["nome"])
        self.client.force_login(self.consultor_1)

        response = self.client.post(
            reverse("empresa_nova"),
            self.dados_empresa(cliente_email=self.cliente.email),
        )

        self.assertEqual(response.status_code, 302)
        empresa = Empresa.objects.get(cnpj="11222333000181")
        self.assertEqual(empresa.user, self.cliente)
        self.assertEqual(empresa.responsavel, "Cliente Vinculado")
        self.assertEqual(empresa.email, self.cliente.email)
        self.assertQuerySetEqual(empresa.consultores.all(), [self.consultor_1])

    def test_api_normaliza_cnpj_e_preenche_dados_do_cliente(self):
        self.client.force_login(self.cliente)

        response = self.client.post(reverse("empresa-list"), self.dados_empresa(), content_type="application/json")

        self.assertEqual(response.status_code, 201)
        empresa = Empresa.objects.get(cnpj="11222333000181")
        self.assertEqual(empresa.email, self.cliente.email)
        self.assertEqual(empresa.responsavel, self.cliente.profile.nome)

    def test_equipe_nao_contorna_vinculo_de_cliente_pela_api(self):
        self.client.force_login(self.consultor_1)

        response = self.client.post(reverse("empresa-list"), self.dados_empresa(), content_type="application/json")

        self.assertEqual(response.status_code, 403)
        self.assertFalse(Empresa.objects.filter(cnpj="11222333000181").exists())


class ApresentacaoEHistoricoTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.cliente = User.objects.create_user(
            "cliente.historico@teste.com",
            email="cliente.historico@teste.com",
            password="senha",
            first_name="Cliente Histórico",
        )
        self.consultor = User.objects.create_user(
            "consultor.historico@teste.com",
            email="consultor.historico@teste.com",
            password="senha",
            first_name="Consultor Histórico",
        )
        UserRole.objects.filter(user=self.consultor, role=UserRole.CLIENTE).delete()
        UserRole.objects.create(user=self.consultor, role=UserRole.CONSULTOR)
        self.empresa = Empresa.objects.create(user=self.cliente, razao_social="Empresa Histórico")
        self.empresa.consultores.add(self.consultor)
        Questionario.objects.create(empresa=self.empresa)
        NotaConsultor.objects.create(
            empresa=self.empresa,
            autor=self.consultor,
            tipo="Reunião inicial",
            texto="Descrição visível para o cliente",
        )

    def test_cabecalho_mostra_nome_e_tipo_de_acesso(self):
        self.client.force_login(self.consultor)
        response = self.client.get(reverse("home"))

        self.assertContains(response, "Consultor Histórico")
        self.assertContains(response, "Consultor")

    def test_cliente_ve_historico_sem_formulario_de_criacao(self):
        self.client.force_login(self.cliente)
        response = self.client.get(reverse("diagnostico", args=[self.empresa.pk]))

        self.assertContains(response, "Reunião inicial")
        self.assertContains(response, "Descrição visível para o cliente")
        self.assertContains(response, "Consultor Histórico")
        self.assertNotContains(response, "Registrar")

    def test_campos_vazios_da_nota_exibem_erros_em_portugues(self):
        self.client.force_login(self.consultor)
        response = self.client.post(reverse("diagnostico", args=[self.empresa.pk]), {"tipo": "", "texto": ""})

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Título*")
        self.assertContains(response, "Descrição*")
        self.assertContains(response, "Por favor, preencha este campo.", count=2)


class CadastroDeEmailTests(TestCase):
    def test_nova_conta_fica_ativa_e_usuario_entra_imediatamente(self):
        response = self.client.post(
            reverse("registro"),
            {
                "nome": "Nova Cliente",
                "email": "NOVA.CLIENTE@TESTE.COM",
                "password1": "Senha-segura-inicial-123",
                "password2": "Senha-segura-inicial-123",
            },
        )

        self.assertRedirects(response, reverse("painel"))
        user = get_user_model().objects.get(email="nova.cliente@teste.com")
        self.assertTrue(user.is_active)
        self.assertEqual(str(self.client.session.get("_auth_user_id")), str(user.pk))

    def test_email_duplicado_mostra_erro_amigavel_sem_diferenciar_maiusculas(self):
        get_user_model().objects.create_user("existente@teste.com", email="existente@teste.com", password="senha")

        response = self.client.post(
            reverse("registro"),
            {
                "nome": "Duplicada",
                "email": "EXISTENTE@TESTE.COM",
                "password1": "Senha-segura-inicial-123",
                "password2": "Senha-segura-inicial-123",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Já existe uma conta cadastrada com este e-mail.")

    def test_alterar_email_normaliza_endereco_sem_desativar_conta(self):
        user = get_user_model().objects.create_user("alterar@teste.com", email="alterar@teste.com", password="senha")

        user.email = "NOVO@TESTE.COM"
        user.save()

        user.refresh_from_db()
        self.assertTrue(user.is_active)
        self.assertEqual(user.email, "novo@teste.com")
        self.assertEqual(user.profile.email, "novo@teste.com")


class SegurancaDaApiTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.cliente = User.objects.create_user("api.cliente@teste.com", email="api.cliente@teste.com", password="senha")
        self.consultor = User.objects.create_user("api.consultor@teste.com", email="api.consultor@teste.com", password="senha")
        self.admin = User.objects.create_user("api.admin@teste.com", email="api.admin@teste.com", password="senha")
        UserRole.objects.filter(user=self.consultor).delete()
        UserRole.objects.create(user=self.consultor, role=UserRole.CONSULTOR)
        UserRole.objects.filter(user=self.admin).delete()
        UserRole.objects.create(user=self.admin, role=UserRole.ADMIN)
        self.empresa = Empresa.objects.create(
            user=self.cliente, razao_social="Empresa API", cnpj="11222333000181", telefone="11999999999",
            email=self.cliente.email, cidade="São Paulo", estado="SP", responsavel="Cliente API",
        )
        self.empresa.consultores.add(self.consultor)
        self.questionario = Questionario.objects.create(empresa=self.empresa)

    def test_cliente_e_consultor_nao_excluem_empresa_mas_admin_exclui(self):
        url = reverse("empresa-detail", args=[self.empresa.pk])
        for user in (self.cliente, self.consultor):
            self.client.force_login(user)
            self.assertEqual(self.client.delete(url).status_code, 403)
            self.assertTrue(Empresa.objects.filter(pk=self.empresa.pk).exists())
        self.client.force_login(self.admin)
        self.assertEqual(self.client.delete(url).status_code, 204)
        self.assertFalse(Empresa.objects.filter(pk=self.empresa.pk).exists())

    def test_campos_internos_do_questionario_sao_somente_leitura(self):
        self.client.force_login(self.consultor)
        response = self.client.patch(
            reverse("questionario-detail", args=[self.questionario.pk]),
            {"concluido": True, "etapa_atual": 6, "observacoes": "Atualização permitida"},
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 200)
        self.questionario.refresh_from_db()
        self.assertFalse(self.questionario.concluido)
        self.assertEqual(self.questionario.etapa_atual, 1)
        self.assertEqual(self.questionario.observacoes, "Atualização permitida")

    def test_somente_admin_exclui_questionario(self):
        url = reverse("questionario-detail", args=[self.questionario.pk])
        self.client.force_login(self.cliente)
        self.assertEqual(self.client.delete(url).status_code, 403)
        self.client.force_login(self.admin)
        self.assertEqual(self.client.delete(url).status_code, 204)


class GestaoDaEquipeTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.master = User.objects.create_user(
            settings.MASTER_ADMIN_EMAIL,
            email=settings.MASTER_ADMIN_EMAIL,
            password="senha",
        )
        UserRole.objects.filter(user=self.master).delete()
        UserRole.objects.create(user=self.master, role=UserRole.ADMIN)
        self.admin = User.objects.create_user("outro.admin@teste.com", email="outro.admin@teste.com", password="senha")
        UserRole.objects.filter(user=self.admin).delete()
        UserRole.objects.create(user=self.admin, role=UserRole.ADMIN)
        self.consultor = User.objects.create_user("promover@teste.com", email="promover@teste.com", password="senha")
        UserRole.objects.filter(user=self.consultor).delete()
        UserRole.objects.create(user=self.consultor, role=UserRole.CONSULTOR)
        self.cliente = User.objects.create_user("sem.acesso@teste.com", email="sem.acesso@teste.com", password="senha")

    def test_tela_equipe_e_exclusiva_de_administrador(self):
        self.client.force_login(self.cliente)
        self.assertEqual(self.client.get(reverse("equipe_efe")).status_code, 302)
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(reverse("equipe_efe")).status_code, 200)

    def test_consultor_e_promovido_sem_manter_outro_papel(self):
        self.client.force_login(self.admin)
        self.client.post(reverse("equipe_efe"), {"acao": "promover", "usuario_id": self.consultor.pk})

        self.assertQuerySetEqual(self.consultor.roles.values_list("role", flat=True), [UserRole.ADMIN])

    def test_administrador_mestre_nao_pode_ser_removido(self):
        self.client.force_login(self.admin)
        self.client.post(reverse("equipe_efe"), {"acao": "remover", "usuario_id": self.master.pk})

        self.master.refresh_from_db()
        self.assertTrue(self.master.is_active)
        self.assertTrue(UserRole.objects.filter(user=self.master, role=UserRole.ADMIN).exists())

    def test_crm_rejeita_status_inexistente(self):
        empresa = Empresa.objects.create(user=self.cliente, razao_social="Empresa CRM")
        empresa.consultores.add(self.consultor)
        self.client.force_login(self.consultor)

        response = self.client.post(reverse("crm"), {"empresa_id": empresa.pk, "status": "inventado"})

        self.assertRedirects(response, reverse("crm"))
        empresa.refresh_from_db()
        self.assertEqual(empresa.status, "lead")
