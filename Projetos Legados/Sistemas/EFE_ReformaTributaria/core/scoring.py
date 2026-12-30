"""Motor de inteligência do Diagnóstico Simples Nacional 2027 (porte do TypeScript)."""

LIMITE_SIMPLES = 4_800_000

LABEL_VENDAS = [
    ("consumidor_final", "Consumidor Final (Pessoa Física)"),
    ("pequenas_empresas", "Pequenas Empresas (ME/EPP)"),
    ("medias_grandes", "Médias e Grandes Empresas"),
    ("governo", "Governo (B2G)"),
    ("exportacao", "Exportação"),
    ("outros", "Outros"),
]

LABEL_COMPRAS = [
    ("materia_prima", "Matéria-Prima e Insumos"),
    ("revenda", "Mercadorias para Revenda"),
    ("embalagens", "Embalagens e Materiais de Consumo"),
    ("energia", "Energia Elétrica"),
    ("servicos", "Serviços de Terceiros"),
    ("fretes", "Fretes e Transportes"),
    ("folha", "Folha de Pagamento"),
    ("outros", "Outros"),
]

ATIVIDADES = [
    "Comércio (varejo)",
    "Comércio (atacado/distribuição)",
    "Indústria",
    "Prestação de Serviços",
    "Serviços Profissionais",
    "Outro",
]

ESTRUTURAS = [
    "Sim, integrado com NFS-e",
    "Sim, mas não integrado",
    "Não, usa planilhas",
    "Não, usa sistema simples",
]

CONHECIMENTO = ["Muito informada", "Razoavelmente informada", "Pouco informada", "Não informada"]

ESTAGIOS = [
    "Sim, análise completa",
    "Sim, análise parcial",
    "Não, mas planejamos iniciar",
    "Não, ainda não pensamos nisso",
]

ACOES_TOMADAS = [
    "Análise de carteira de clientes",
    "Análise de fornecedores",
    "Simulação de cenários",
    "Adequação de sistemas",
    "Treinamento de equipe",
]

ACOES_PADRAO = [
    "Análise completa de carteira de clientes",
    "Análise completa de fornecedores",
    "Simulação detalhada de cenários",
    "Revisão de precificação",
    "Adequação de sistema fiscal",
    "Preparação para NFS-e nacional",
    "Treinamento de equipe",
    "Comunicação com clientes",
]

MESES_CRONOGRAMA = ["Julho", "Agosto", "Setembro"]
REGIMES = ["LR", "LP", "SN", "Outro"]

PRAZOS_CRITICOS = [
    ("1º a 30 de setembro de 2026", "Opção pelo modelo de recolhimento de IBS/CBS"),
    ("1º de setembro de 2026", "Obrigatoriedade de NFS-e pelo Emissor Nacional"),
    ("30 de novembro de 2026", "Prazo final para desistência da opção"),
    ("1º de janeiro de 2027", "Vigência das opções realizadas em setembro"),
]

FREQUENCIAS = ["Sim, frequentemente", "Às vezes", "Raramente", "Nunca", "Não sei"]


def _n(v):
    try:
        return float(v or 0)
    except (TypeError, ValueError):
        return 0.0


def clamp(n):
    return max(0, min(100, round(n)))


def soma_vendas(v):
    return sum(_n(v.get(k)) for k, _ in LABEL_VENDAS)


def soma_compras(c):
    return sum(_n(c.get(k)) for k, _ in LABEL_COMPRAS)


def receita_bruta_mensal(r):
    campos = ["receita_operacional_mensal", "alugueis", "comissoes", "bonificacoes", "financeiras", "outras"]
    return sum(_n(r.get(k)) for k in campos)


def nivel_preparacao(score):
    if score >= 80:
        return "Preparado"
    if score >= 60:
        return "Em preparação"
    if score >= 35:
        return "Atenção"
    return "Crítico"


def calcular_scores(d):
    v = d.get("vendas") or {}
    c = d.get("compras") or {}
    operacional = d.get("operacional") or {}
    receitas = d.get("receitas") or {}
    prep = d.get("preparacao") or {}
    credito_clientes = d.get("credito_clientes") or {}
    volumes = d.get("volumes") or {}

    dependencia_b2b = clamp(
        _n(v.get("pequenas_empresas")) * 0.5 + _n(v.get("medias_grandes")) * 1 + _n(v.get("governo")) * 0.7
    )

    base_credito = (
        _n(c.get("materia_prima")) * 1
        + _n(c.get("revenda")) * 1
        + _n(c.get("embalagens")) * 0.8
        + _n(c.get("energia")) * 0.8
        + _n(c.get("servicos")) * 0.7
        + _n(c.get("fretes")) * 0.8
    )
    credito = clamp(base_credito)

    mapa_estrutura = {
        "Sim, integrado com NFS-e": 100,
        "Sim, mas não integrado": 70,
        "Não, usa sistema simples": 40,
        "Não, usa planilhas": 20,
    }
    maturidade_digital = mapa_estrutura.get(operacional.get("estrutura") or "", 20)

    rbt12 = _n(receitas.get("rbt12"))
    outras_receitas = sum(
        _n(receitas.get(k)) for k in ["alugueis", "comissoes", "bonificacoes", "financeiras", "outras"]
    )
    risco_desenquadramento = clamp((rbt12 / LIMITE_SIMPLES) * 100)
    if outras_receitas > 0:
        risco_desenquadramento = clamp(risco_desenquadramento + 8)

    mapa_conhecimento = {
        "Muito informada": 100,
        "Razoavelmente informada": 70,
        "Pouco informada": 35,
        "Não informada": 10,
    }
    mapa_estagio = {
        "Sim, análise completa": 100,
        "Sim, análise parcial": 65,
        "Não, mas planejamos iniciar": 30,
        "Não, ainda não pensamos nisso": 5,
    }
    acoes = len(prep.get("acoes_tomadas") or [])
    preparacao = clamp(
        mapa_conhecimento.get(prep.get("conhecimento") or "", 10) * 0.3
        + mapa_estagio.get(prep.get("estagio") or "", 5) * 0.4
        + min(acoes / len(ACOES_TOMADAS), 1) * 100 * 0.15
        + maturidade_digital * 0.15
    )

    mapa_frequencia = {
        "Sim, frequentemente": 100,
        "Às vezes": 65,
        "Raramente": 30,
        "Nunca": 5,
        "Não sei": 40,
    }
    sensibilidade = mapa_frequencia.get(credito_clientes.get("frequencia") or "", 40)
    perdeu_venda = 100 if credito_clientes.get("perdeu_venda") == "Sim" else 0

    hibrido = clamp(dependencia_b2b * 0.4 + credito * 0.3 + sensibilidade * 0.2 + perdeu_venda * 0.1)

    volume_credito = _n(volumes.get("compras_com_credito_mensal"))
    volume_vendas = _n(volumes.get("vendas_sujeitas_mensal"))
    razao = min(volume_credito / volume_vendas, 1) if volume_vendas > 0 else 0
    economia = clamp(hibrido * 0.6 + razao * 100 * 0.4)

    risco = clamp(
        (100 - preparacao) * 0.4
        + risco_desenquadramento * 0.25
        + dependencia_b2b * 0.2
        + (100 - maturidade_digital) * 0.15
    )

    geral = clamp(preparacao * 0.45 + (100 - risco) * 0.35 + economia * 0.2)

    classificacao = "Crítico" if risco >= 75 else "Alto" if risco >= 55 else "Médio" if risco >= 35 else "Baixo"
    modelo = "Híbrido" if hibrido >= 60 else "Unificado" if hibrido <= 35 else "Análise detalhada"

    return {
        "preparacao": preparacao,
        "risco": risco,
        "credito": credito,
        "economia": economia,
        "hibrido": hibrido,
        "geral": geral,
        "classificacao": classificacao,
        "modelo": modelo,
        "dependencia_b2b": dependencia_b2b,
        "maturidade_digital": maturidade_digital,
        "risco_desenquadramento": risco_desenquadramento,
        "nivel_preparacao": nivel_preparacao(preparacao),
    }


def brl(n):
    try:
        n = float(n or 0)
    except (TypeError, ValueError):
        n = 0.0
    s = f"{n:,.0f}".replace(",", ".")
    return f"R$ {s}"
