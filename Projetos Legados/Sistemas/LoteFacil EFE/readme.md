LoteFacil EFE
Sistema desktop para organização automática de arquivos em subpastas, com interface gráfica moderna e suporte a múltiplas estratégias de separação.

📋 Índice
Visão Geral

Funcionalidades

Estratégias de Separação

Estrutura do Projeto

Requisitos

Instalação

Como Usar

Arquitetura Técnica

Build e Distribuição

Solução de Problemas

Licença

🎯 Visão Geral
O LoteFacil EFE é uma aplicação desktop desenvolvida em Python com CustomTkinter que automatiza a organização de arquivos em um diretório. O usuário escolhe uma pasta de origem, define um nome para as subpastas e seleciona uma regra de separação — o sistema então move os arquivos para subpastas organizadas conforme a regra escolhida.

Principais características:

Interface gráfica escura e moderna (CustomTkinter)

Processamento em segundo plano (thread separada) — a interface permanece responsiva

Barra de progresso e status em tempo real

Múltiplas regras de separação configuráveis

Empacotamento em executável único via PyInstaller

Instalador Windows gerado com Inno Setup

✨ Funcionalidades
Seleção de diretório de origem com contagem automática de arquivos

Nome personalizável para as subpastas (com validação de caracteres inválidos)

5 métodos de separação distintos

Validação de entrada antes de qualquer operação

Confirmação antes de movimentar os arquivos

Botão "Limpar" que restaura todas as configurações padrão (habilitado apenas quando há alterações)

Bloqueio de fechamento durante processamento ativo

Proteção contra sobrescrita de arquivos e pastas existentes

Tratamento de erros arquivo a arquivo, sem interromper o lote completo

Ícone personalizado na janela e barra de tarefas (compatível com execução via .py e .exe)

🗂 Estratégias de Separação
Regra	Descrição	Parâmetros
Quantidade	Distribui os arquivos em pastas com no máximo N arquivos cada	quantidade (inteiro > 0)
Tamanho	Agrupa arquivos até atingir o limite máximo por pasta. Arquivos maiores que o limite ficam sozinhos	tamanho (float > 0) + unidade (MB ou GB)
Data de criação	Agrupa pela data de criação do arquivo	Mês (formato MM.AAAA) ou Ano (formato AAAA)
Extensão	Agrupa por extensão de arquivo (ex: PDF, JPG, DOCX)	—
Ordem alfabética	Agrupa pela primeira letra do nome do arquivo (A–Z). Nomes iniciados por número/símbolo vão para OUTROS	—
Nomenclatura das subpastas
Regra	Padrão do nome
Quantidade	{nome}(1), {nome}(2), …
Tamanho	{nome}(1), {nome}(2), …
Data	{nome}_MM.AAAA ou {nome}_AAAA
Extensão	{nome}_PDF, {nome}_JPG, …
Alfabética	A, B, …, Z, OUTROS
🧱 Estrutura do Projeto
text
LoteFacil EFE/
├── app.py              # Interface gráfica (CustomTkinter)
├── main.py             # Orquestração do processamento em thread
├── rules.py            # Classe FileOrganizer com as regras de separação
├── config.py           # Constantes, cores, unidades e mapeamento de regras
├── instalador.iss      # Script do Inno Setup (geração do instalador)
├── Images/
│   └── icone-pasta-efe.ico
├── dist/               # Gerado pelo PyInstaller
└── Output/             # Gerado pelo Inno Setup
Responsabilidades por módulo
app.py — Toda a UI: janela, widgets, validação de formulário, controle de estado dos botões e callbacks para atualização de progresso.

main.py — Dispara o processamento em uma thread daemon para não travar a UI e traduz a regra escolhida para o método correspondente de FileOrganizer.

rules.py — Lógica de negócio: leitura de diretório, criação segura de pastas, movimentação de arquivos e coleta de erros.

config.py — Fonte única de verdade para nome da aplicação, dimensões, cores, unidades, tamanho de lote, extensão padrão e mapeamento das regras.

📦 Requisitos
Python 3.9+

CustomTkinter (pip install customtkinter)

Pillow (pip install pillow) — usado para o ícone da barra de tarefas

PyInstaller (pip install pyinstaller) — apenas para gerar o executável

Inno Setup 6+ — apenas para gerar o instalador (Windows)

🚀 Instalação
Executar a partir do código-fonte
bash
# Clone o repositório
git clone <url-do-repositorio>
cd "LoteFacil EFE"

# (Recomendado) Crie um ambiente virtual
python -m venv venv
venv\Scripts\activate        # Windows
# source venv/bin/activate   # Linux/macOS

# Instale as dependências
pip install customtkinter pillow

# Execute
python app.py
Instalar a versão empacotada (Windows)
Execute Instalador_LoteFacil_EFE.exe e siga o assistente. O aplicativo será instalado em:

text
%LOCALAPPDATA%\Grupo EFE\LoteFacil EFE
Atalhos serão criados no menu Iniciar e, opcionalmente, na Área de Trabalho.

🖱 Como Usar
Selecione o diretório de origem clicando no botão .... O sistema contará os arquivos presentes na raiz da pasta (subpastas são ignoradas).

Defina o nome das subpastas (padrão: Arquivos).

Escolha o método de separação no menu suspenso.

Configure os parâmetros que aparecerem dinamicamente (quantidade, tamanho, período etc.).

Clique em Separar e confirme a operação na caixa de diálogo.

Acompanhe o progresso na barra e no rótulo de status.

Ao final, um resumo exibirá: arquivos encontrados, processados, erros e pastas criadas.

⚠️ Atenção: a operação move arquivos. Faça backup antes de processar diretórios importantes.

Comportamento do botão "Limpar"
O botão fica desabilitado enquanto todas as configurações estiverem nos valores padrão:

Diretório: vazio

Nome das pastas: Arquivos

Regra: Quantidade

Quantidade: 500

Unidade: MB

Período: Mês

Assim que qualquer valor for alterado, o botão é habilitado.

🏗 Arquitetura Técnica
Fluxo de execução
text
[Usuário clica em "Separar"]
        │
        ▼
app._get_parameters()  ── valida entradas ──►  mostra warning se inválido
        │
        ▼
app.on_separate(parameters)  ──►  main.start_separation(app, parameters)
        │
        ▼
thread daemon  ──►  main.execute_separation(app, parameters)
        │
        ▼
rules.FileOrganizer  ──►  método da regra escolhida
        │
        ├── progress_callback  ──►  app.update_progress()  ──►  self.after(0, ...)
        │
        └── retorno  ──►  app.finish_separation(result)  ou  app.show_error(error)
Pontos-chave de design
Thread-safety da UI: todos os callbacks de finish_separation, show_error e update_progress usam self.after(0, ...) para garantir que atualizações de widgets ocorram na thread principal do Tkinter.

Proteção de dados: _get_folder e _move_file em rules.py levantam FileExistsError se o destino já existir, evitando sobrescrita silenciosa.

Coleta de erros por arquivo: falhas individuais são registradas em self.errors e não interrompem o restante do lote.

Reaplicação do ícone: como o CustomTkinter pode sobrescrever o ícone padrão da janela, _set_window_icon chama self.after(300, ...) para reaplicar o ícone após a construção da UI.

Importação tardia de main: start_process importa main apenas quando o usuário aciona a separação, reduzindo o tempo de inicialização.

API resumida
FileOrganizer (rules.py)
python
organizer = FileOrganizer(directory, folder_name, progress_callback=None)

organizer.by_quantity(quantity)          # -> dict resultado
organizer.by_size(max_size, unit="MB")   # -> dict resultado
organizer.by_date(period="month")        # -> dict resultado
organizer.by_extension()                 # -> dict resultado
organizer.by_alphabetical()              # -> dict resultado
O dicionário de resultado retornado possui:

python
{
    "found": int,             # total de arquivos encontrados
    "processed": int,         # arquivos movidos com sucesso
    "errors": list[dict],     # [{"file": str, "error": str}]
    "folders": list[str],     # nomes das pastas criadas
    "folders_created": int,   # quantidade de pastas criadas
}
🛠 Build e Distribuição
1. Gerar o executável com PyInstaller
bash
pyinstaller --noconsole --onefile \
  --name "LoteFacil EFE" \
  --icon "Images/icone-pasta-efe.ico" \
  --add-data "Images/icone-pasta-efe.ico;Images" \
  app.py
O executável será gerado em dist/LoteFacil EFE.exe.

O caminho de recursos é resolvido em runtime por getattr(sys, "_MEIPASS", ...) em app.py, garantindo compatibilidade com a execução empacotada (onefile).

2. Gerar o instalador com Inno Setup
Com o arquivo dist/LoteFacil EFE.exe pronto:

Abra instalador.iss no Inno Setup Compiler.

Clique em Compile (ou pressione Ctrl+F9).

O instalador será gerado em Output/Instalador_LoteFacil_EFE.exe.

Configurações do instalador (instalador.iss):

Item	Valor
Nome	LoteFacil EFE
Versão	1.0
Editora	Grupo EFE
Diretório padrão	{localappdata}\Grupo EFE\LoteFacil EFE
Privileges	admin
Atalho opcional	Área de Trabalho (task desktopicon)
Atalho fixo	Menu Iniciar
Execução pós-instalação	Sim (opcional)
❓ Solução de Problemas
Sintoma	Causa provável	Solução
Aviso: Ícone não encontrado em: ... no console	Caminho do .ico incorreto ou ausente	Verifique se Images/icone-pasta-efe.ico existe e está incluído no build (--add-data)
Interface congela durante a separação	Thread principal bloqueada	Não é esperado — verifique se main.start_separation está sendo chamado (thread daemon)
Erro "A pasta 'X' já existe"	Subpasta com o mesmo nome já existe no destino	Renomeie ou remova a pasta existente antes de executar
Erro "Já existe um arquivo chamado 'Y'"	Conflito de nome no destino	Renomeie o arquivo ou escolha outra regra/nome de pasta
Erro ao acessar diretório	Permissões insuficientes ou pasta removida	Verifique permissões e existência do diretório
Muitos erros em Data de criação	st_ctime em Linux reflete mudança de metadados, não criação real	Em Windows, st_ctime corresponde à data de criação; em Linux, considere adaptar a regra
Nome de pasta inválido	Caracteres <>:"/|?* no nome	O sistema bloqueia e exibe mensagem — remova esses caracteres
📄 Licença
Este projeto pertence ao Grupo EFE. Consulte o responsável pelo projeto para informações sobre uso, distribuição e licenciamento.

👥 Autores
Grupo EFE — Desenvolvimento e manutenção.

Documentação gerada para a versão 1.0 do LoteFacil EFE.