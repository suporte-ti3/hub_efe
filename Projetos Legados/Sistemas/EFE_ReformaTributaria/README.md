
## Como rodar (forma mais simples)

```bash
unzip efe_django_reforma_tributaria_v2.zip
cd efe_django
bash run.sh
```

Abra http://127.0.0.1:8000 — usuarios de teste (senha `efe12345`):
admin@efe.com.br, consultor@efe.com.br, cliente@empresa.com.br

Se o site aparecer sem estilo (texto puro), significa que o CSS em `static/css/efe.css`
nao esta sendo servido: confirme que `DEBUG=1` (padrao) e que `STATICFILES_DIRS`
esta definido em `efe/settings.py`. Em producao rode `python manage.py collectstatic`.

# EFE Reforma Tributária — Diagnóstico Simples Nacional 2027 (Django)

Versão completa em **Python/Django** do sistema (front-end em templates Django + back-end + API REST + relatório PDF).

## Stack
- Django 5 (views, templates, auth, admin)
- Django REST Framework (API em `/api/`)
- ReportLab (relatório executivo em PDF)
- SQLite por padrão (PostgreSQL comentado em `efe/settings.py`)

## Como rodar

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_demo         # cria usuários e empresa de demonstração
python manage.py runserver
```

Acesse http://127.0.0.1:8000

Usuários de demonstração (senha `efe12345`):

| Perfil | Login |
| --- | --- |
| Admin EFE | admin@efe.com.br |
| Consultor | consultor@efe.com.br |
| Cliente | cliente@empresa.com.br |

## Estrutura

```
efe/                 configuração do projeto (settings, urls, wsgi/asgi)
core/models.py       Profile, UserRole, Empresa, Questionario, ClientePrincipal,
                     Fornecedor, PlanoAcao, NotaConsultor
core/scoring.py      motor de inteligência (scores de preparação, risco, crédito,
                     economia, híbrido, score geral e classificação)
core/views.py        home, auth, painel, cadastro de empresa, questionário em 6 etapas,
                     diagnóstico, PDF, dashboard executivo, CRM Kanban
core/relatorio.py    geração do PDF consultivo
core/api.py          API REST (empresas, questionários, scores)
core/admin.py        administração Django
templates/           telas (identidade EFE: azul #0F4C81 / #4F81BD)
static/css/efe.css   design system
```

## Papéis e permissões
Papéis ficam em tabela separada (`core.UserRole`: admin / consultor / cliente) — nunca no
modelo de usuário — evitando escalonamento de privilégio. O acesso a cada empresa é
validado em `core/permissions.py` (cliente proprietário, consultores vinculados ou admin).

## Questionário (6 etapas)
1. Carteira de clientes + sensibilidade ao crédito (até 10 clientes)
2. Fornecedores e composição de compras (até 10 fornecedores) + volumes IBS/CBS
3. Perfil operacional (atividade e estrutura de sistemas)
4. Receitas e RBT12, com risco de desenquadramento
5. Preparação para a Reforma (conhecimento, estágio, ações)
6. Plano de ação com prioridade, responsável, prazo, status e cronograma

O progresso é salvo a cada etapa; ao concluir, os scores são recalculados,
o status vai para "Concluído" e um e-mail é disparado à EFE.

## Automações
- Conclusão do diagnóstico → recálculo de scores + mudança de status + e-mail para a EFE
- Geração do relatório → status muda para "Relatório entregue"
- Score de risco Alto/Crítico → destaque no dashboard executivo

Configure o envio real de e-mail definindo `DJANGO_EMAIL_BACKEND` e as variáveis SMTP.

## E-mail

Defina `DJANGO_EMAIL_PASSWORD` somente no ambiente do servidor. O remetente padrão é
`rpa@grupoefe.com.br`, com host e porta configuráveis por `DJANGO_EMAIL_HOST`,
`DJANGO_EMAIL_PORT`, `DJANGO_EMAIL_USER` e `DJANGO_EMAIL_USE_TLS`. O serviço é usado para
recuperação de senha e avisos de conclusão. Sem senha configurada, os e-mails são
impressos no console para desenvolvimento.

## Backup SQLite

```bash
python manage.py backup_db --keep 14
```

O comando cria uma cópia verificada em `backups/` e mantém as 14 mais recentes. No
PythonAnywhere, agende a execução diária desse comando e faça periodicamente o download
de uma cópia para fora da hospedagem.
