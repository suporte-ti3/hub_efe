import json

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib.auth import login
from django.core.mail import send_mail
from django.db.models import Count
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from . import scoring
from .forms import EmpresaForm, EquipeForm, NotaForm, PlanoAcaoForm, RegistroForm
from .models import ClientePrincipal, Empresa, Fornecedor, PlanoAcao, Questionario, UserRole, FUNIL_STATUS
from .permissions import empresas_visiveis, exigir_acesso, is_admin_efe, is_equipe, is_master_admin
from .relatorio import gerar_pdf

TOTAL_ETAPAS = 6
User = get_user_model()


def _nome_usuario(user):
    return getattr(getattr(user, "profile", None), "nome", "") or user.get_full_name() or user.get_username()


# ---------------------------------------------------------------- público
def home(request):
    return render(request, "core/home.html", {"prazos": scoring.PRAZOS_CRITICOS})


def registro(request):
    if request.method == "POST":
        form = RegistroForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, "Conta criada com sucesso.")
            return redirect("painel")
    else:
        form = RegistroForm()
    return render(request, "registration/registro.html", {"form": form})


@login_required
@user_passes_test(is_admin_efe)
def equipe_efe(request):
    form = EquipeForm()
    if request.method == "POST":
        acao = request.POST.get("acao")
        if acao == "criar":
            form = EquipeForm(request.POST)
            if form.is_valid():
                novo = form.save()
                messages.success(request, "Usuário interno criado e liberado para acesso.")
                return redirect("equipe_efe")
        else:
            alvo = get_object_or_404(User, pk=request.POST.get("usuario_id"))
            if is_master_admin(alvo):
                messages.error(request, "O administrador mestre não pode perder o acesso.")
            elif alvo == request.user:
                messages.error(request, "Seu próprio acesso deve ser removido por outro administrador.")
            elif acao == "promover" and UserRole.objects.filter(user=alvo, role=UserRole.CONSULTOR).exists():
                UserRole.objects.filter(user=alvo).delete()
                UserRole.objects.create(user=alvo, role=UserRole.ADMIN)
                messages.success(request, "Consultor promovido a administrador.")
            elif acao == "remover":
                UserRole.objects.filter(user=alvo, role__in=[UserRole.ADMIN, UserRole.CONSULTOR]).delete()
                alvo.is_active = False
                alvo.save(update_fields=["is_active"])
                messages.success(request, "Acesso removido e conta desativada.")
            return redirect("equipe_efe")

    administradores = User.objects.filter(roles__role=UserRole.ADMIN).distinct().order_by("date_joined")
    master = User.objects.filter(email__iexact=settings.MASTER_ADMIN_EMAIL).first()
    if master and master not in administradores:
        administradores = User.objects.filter(pk__in=[*administradores.values_list("pk", flat=True), master.pk]).order_by("date_joined")
    consultores = User.objects.filter(roles__role=UserRole.CONSULTOR).distinct().order_by("date_joined")
    return render(
        request,
        "core/equipe_efe.html",
        {"form": form, "administradores": administradores, "consultores": consultores, "master_email": settings.MASTER_ADMIN_EMAIL},
    )


# ---------------------------------------------------------------- painel
@login_required
def painel(request):
    empresas = empresas_visiveis(request.user).select_related("questionario")
    return render(request, "core/painel.html", {"empresas": empresas})


@login_required
def empresa_nova(request):
    if request.method == "POST":
        form = EmpresaForm(request.POST, usuario=request.user)
        if form.is_valid():
            empresa = form.save(commit=False)
            cliente = form.cliente if is_equipe(request.user) else request.user
            empresa.user = cliente
            empresa.email = cliente.email
            empresa.responsavel = _nome_usuario(cliente)
            empresa.save()
            form.save_m2m()
            q = Questionario.objects.create(empresa=empresa)
            for acao in scoring.ACOES_PADRAO:
                PlanoAcao.objects.create(empresa=empresa, acao=acao)
            messages.success(request, "Empresa cadastrada. Vamos ao diagnóstico.")
            return redirect("questionario", empresa_id=empresa.id)
    else:
        form = EmpresaForm(usuario=request.user)
    return render(request, "core/empresa_form.html", {"form": form})


@login_required
def empresa_editar(request, empresa_id):
    empresa = get_object_or_404(Empresa, pk=empresa_id)
    exigir_acesso(empresa, request.user)
    form = EmpresaForm(request.POST or None, instance=empresa, usuario=request.user)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Dados atualizados.")
        return redirect("painel")
    return render(request, "core/empresa_form.html", {"form": form, "empresa": empresa})


# ---------------------------------------------------------------- questionário
def _float(v):
    try:
        return float(str(v).replace(".", "").replace(",", ".")) if v not in (None, "") else 0.0
    except ValueError:
        return 0.0


@login_required
def questionario(request, empresa_id):
    empresa = get_object_or_404(Empresa, pk=empresa_id)
    exigir_acesso(empresa, request.user)
    q, _ = Questionario.objects.get_or_create(empresa=empresa)

    etapa = int(request.GET.get("etapa") or q.etapa_atual or 1)
    etapa = max(1, min(TOTAL_ETAPAS, etapa))

    if request.method == "POST":
        etapa = int(request.POST.get("etapa") or etapa)
        acao = request.POST.get("acao", "avancar")
        _salvar_etapa(request, empresa, q, etapa)

        if acao == "salvar":
            messages.success(request, "Progresso salvo.")
            return redirect(f"{request.path}?etapa={etapa}")
        if acao == "voltar":
            nova = max(1, etapa - 1)
        else:
            nova = min(TOTAL_ETAPAS, etapa + 1)

        q.etapa_atual = nova
        if acao == "concluir" or (acao == "avancar" and etapa == TOTAL_ETAPAS):
            q.concluido = True
            q.concluido_em = timezone.now()
            empresa.status = "concluido"
            empresa.save(update_fields=["status"])
            q.recalcular(salvar=False)
            q.save()
            _notificar_conclusao(empresa, q)
            messages.success(request, "Diagnóstico concluído! Veja seu relatório.")
            return redirect("diagnostico", empresa_id=empresa.id)

        if empresa.status in ("lead", "questionario_enviado"):
            empresa.status = "em_preenchimento"
            empresa.save(update_fields=["status"])
        q.recalcular(salvar=False)
        q.save()
        return redirect(f"{request.path}?etapa={nova}")

    ctx = {
        "empresa": empresa,
        "q": q,
        "etapa": etapa,
        "total_etapas": TOTAL_ETAPAS,
        "progresso": int(etapa / TOTAL_ETAPAS * 100),
        "label_vendas": scoring.LABEL_VENDAS,
        "label_compras": scoring.LABEL_COMPRAS,
        "atividades": scoring.ATIVIDADES,
        "estruturas": scoring.ESTRUTURAS,
        "conhecimento": scoring.CONHECIMENTO,
        "estagios": scoring.ESTAGIOS,
        "acoes_tomadas": scoring.ACOES_TOMADAS,
        "frequencias": scoring.FREQUENCIAS,
        "regimes": scoring.REGIMES,
        "meses": scoring.MESES_CRONOGRAMA,
        "clientes": list(empresa.clientes_principais.all()),
        "fornecedores": list(empresa.fornecedores.all()),
        "plano": list(empresa.plano_acao.all()),
        "soma_vendas": scoring.soma_vendas(q.vendas or {}),
        "soma_compras": scoring.soma_compras(q.compras or {}),
        "linhas": range(1, 11),
    }
    return render(request, "core/questionario.html", ctx)


def _salvar_etapa(request, empresa, q, etapa):
    P = request.POST
    if etapa == 1:
        q.vendas = {k: _float(P.get(f"vendas_{k}")) for k, _ in scoring.LABEL_VENDAS}
        q.vendas["outros_desc"] = P.get("vendas_outros_desc", "")
        q.credito_clientes = {
            "frequencia": P.get("credito_frequencia", ""),
            "perdeu_venda": P.get("credito_perdeu_venda", ""),
            "comentario": P.get("credito_comentario", ""),
        }
        empresa.clientes_principais.all().delete()
        for i in range(1, 11):
            nome = (P.get(f"cli_nome_{i}") or "").strip()
            if not nome:
                continue
            ClientePrincipal.objects.create(
                empresa=empresa,
                ordem=i,
                nome=nome,
                tipo=P.get(f"cli_tipo_{i}", ""),
                regime=P.get(f"cli_regime_{i}", ""),
                percentual=_float(P.get(f"cli_pct_{i}")),
            )
    elif etapa == 2:
        q.compras = {k: _float(P.get(f"compras_{k}")) for k, _ in scoring.LABEL_COMPRAS}
        q.compras["outros_desc"] = P.get("compras_outros_desc", "")
        q.volumes = {
            "compras_com_credito_mensal": _float(P.get("vol_compras")),
            "vendas_sujeitas_mensal": _float(P.get("vol_vendas")),
        }
        empresa.fornecedores.all().delete()
        for i in range(1, 11):
            nome = (P.get(f"forn_nome_{i}") or "").strip()
            if not nome:
                continue
            Fornecedor.objects.create(
                empresa=empresa,
                ordem=i,
                nome=nome,
                regime=P.get(f"forn_regime_{i}", ""),
                tipo_fornecimento=P.get(f"forn_tipo_{i}", ""),
                percentual=_float(P.get(f"forn_pct_{i}")),
            )
    elif etapa == 3:
        q.operacional = {"atividade": P.get("atividade", ""), "estrutura": P.get("estrutura", "")}
    elif etapa == 4:
        receitas = {
            "receita_operacional_mensal": _float(P.get("rec_operacional")),
            "alugueis": _float(P.get("rec_alugueis")),
            "comissoes": _float(P.get("rec_comissoes")),
            "bonificacoes": _float(P.get("rec_bonificacoes")),
            "financeiras": _float(P.get("rec_financeiras")),
            "outras": _float(P.get("rec_outras")),
        }
        rbt12 = _float(P.get("rbt12")) or scoring.receita_bruta_mensal(receitas) * 12
        receitas["rbt12"] = rbt12
        q.receitas = receitas
        q.rbt12 = rbt12
        q.faturamento_anual = rbt12
    elif etapa == 5:
        q.preparacao = {
            "conhecimento": P.get("conhecimento", ""),
            "estagio": P.get("estagio", ""),
            "duvidas": P.get("duvidas", ""),
            "acoes_tomadas": P.getlist("acoes_tomadas"),
        }
        q.observacoes = P.get("observacoes", "")
    elif etapa == 6:
        for item in empresa.plano_acao.all():
            pid = str(item.id)
            item.prioridade = P.get(f"prio_{pid}", item.prioridade)
            item.responsavel = P.get(f"resp_{pid}", item.responsavel)
            item.status = P.get(f"status_{pid}", item.status)
            prazo = P.get(f"prazo_{pid}") or None
            item.prazo = prazo or None
            item.meses = P.getlist(f"meses_{pid}")
            item.save()
    q.save()


def _notificar_conclusao(empresa, q):
    try:
        send_mail(
            subject=f"[EFE] Diagnóstico concluído — {empresa.razao_social}",
            message=(
                f"A empresa {empresa.razao_social} concluiu o diagnóstico.\n"
                f"Score geral: {q.score_geral} | Risco: {q.classificacao_risco} | "
                f"Modelo recomendado: {q.modelo_recomendado}"
            ),
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[settings.EFE_EMAIL_DESTINO],
            fail_silently=True,
        )
    except Exception:
        pass


# ---------------------------------------------------------------- diagnóstico
@login_required
def diagnostico(request, empresa_id):
    empresa = get_object_or_404(Empresa, pk=empresa_id)
    exigir_acesso(empresa, request.user)
    q, _ = Questionario.objects.get_or_create(empresa=empresa)
    s = q.recalcular()

    nota_form = NotaForm()
    if request.method == "POST" and is_equipe(request.user):
        nota_form = NotaForm(request.POST)
        if nota_form.is_valid():
            nota = nota_form.save(commit=False)
            nota.empresa = empresa
            nota.autor = request.user
            nota.save()
            return redirect("diagnostico", empresa_id=empresa.id)

    ctx = {
        "empresa": empresa,
        "q": q,
        "s": s,
        "vendas": [(lbl, (q.vendas or {}).get(k, 0)) for k, lbl in scoring.LABEL_VENDAS],
        "compras": [(lbl, (q.compras or {}).get(k, 0)) for k, lbl in scoring.LABEL_COMPRAS],
        "clientes": empresa.clientes_principais.all(),
        "fornecedores": empresa.fornecedores.all(),
        "plano": empresa.plano_acao.all(),
        "prazos": scoring.PRAZOS_CRITICOS,
        "rbt12_fmt": scoring.brl(q.rbt12),
        "notas": empresa.notas.all(),
        "nota_form": nota_form,
        "grafico_vendas": json.dumps([{"nome": lbl, "valor": (q.vendas or {}).get(k, 0)} for k, lbl in scoring.LABEL_VENDAS]),
        "grafico_compras": json.dumps([{"nome": lbl, "valor": (q.compras or {}).get(k, 0)} for k, lbl in scoring.LABEL_COMPRAS]),
    }
    return render(request, "core/diagnostico.html", ctx)


@login_required
def relatorio_pdf(request, empresa_id):
    empresa = get_object_or_404(Empresa, pk=empresa_id)
    exigir_acesso(empresa, request.user)
    q, _ = Questionario.objects.get_or_create(empresa=empresa)
    s = q.recalcular()
    pdf = gerar_pdf(empresa, q, s)
    if empresa.status == "concluido":
        empresa.status = "relatorio_entregue"
        empresa.save(update_fields=["status"])
    resp = HttpResponse(pdf, content_type="application/pdf")
    resp["Content-Disposition"] = f'inline; filename="diagnostico-{empresa.cnpj or empresa.id}.pdf"'
    return resp
# ---------------------------------------------------------------- equipe EFE
@login_required
@user_passes_test(is_equipe)
def dashboard_admin(request):
    empresas = empresas_visiveis(request.user).select_related("questionario")
    total = empresas.count()
    concluidos = [e for e in empresas if getattr(e, "questionario", None) and e.questionario.concluido]
    scores = [e.questionario.score_geral or 0 for e in concluidos]
    riscos = {}
    for e in concluidos:
        riscos[e.questionario.classificacao_risco or "—"] = riscos.get(e.questionario.classificacao_risco or "—", 0) + 1
    hibridos = sum(1 for e in concluidos if e.questionario.modelo_recomendado == "Híbrido")
    proximos_limite = sum(1 for e in concluidos if float(e.questionario.rbt12 or 0) >= 4_000_000)
    ctx = {
        "total": total,
        "concluidos": len(concluidos),
        "media_score": round(sum(scores) / len(scores)) if scores else 0,
        "riscos": sorted(riscos.items()),
        "hibridos": hibridos,
        "proximos_limite": proximos_limite,
        "alto_risco": [e for e in concluidos if e.questionario.classificacao_risco in ("Alto", "Crítico")],
        "por_status": empresas.values("status").annotate(n=Count("id")),
        "empresas": empresas,
    }
    return render(request, "core/dashboard_admin.html", ctx)


@login_required
@user_passes_test(is_equipe)
def crm(request):
    if request.method == "POST":
        empresa = get_object_or_404(Empresa, pk=request.POST["empresa_id"])
        exigir_acesso(empresa, request.user)
        status = request.POST.get("status")
        if status not in dict(FUNIL_STATUS):
            messages.error(request, "Status inválido.")
            return redirect("crm")
        empresa.status = status
        empresa.save(update_fields=["status"])
        return redirect("crm")
    empresas = list(empresas_visiveis(request.user))
    colunas = [
        {"value": v, "label": l, "itens": [e for e in empresas if e.status == v]} for v, l in FUNIL_STATUS
    ]
    return render(request, "core/crm.html", {"colunas": colunas, "status_funil": FUNIL_STATUS})
