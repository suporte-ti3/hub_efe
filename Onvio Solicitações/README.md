# Onvio Solicitações Gerais

Aplicativo desktop interno para automatizar a criação de solicitações gerais no Onvio em lote, utilizando a base oficial de clientes da empresa.

**Versão atual:** 2.0.0 · **Plataforma:** Windows · **Branch de desenvolvimento:** `develop`

## Funcionalidades

- Consulta, pesquisa e seleção de clientes da base oficial em Excel.
- Importação de listas de clientes por planilha.
- Definição de departamento, assunto, descrição e anexos.
- Autenticação no Onvio com Selenium e processamento das solicitações.
- Acompanhamento do progresso e logs durante a execução.
- Relatório Excel com indicadores, duração, resultados individuais e IDs dos tickets.
- Instalação local e distribuição centralizada de versões pelo Launcher.

## Arquitetura

A interface HTML, CSS e JavaScript é carregada localmente pelo PyWebView (Edge WebView2). A comunicação com Python ocorre pela ponte JavaScript/Python, sem Flask, servidor HTTP local ou banco de dados.

| Componente | Responsabilidade |
| --- | --- |
| `app.py` | Janela desktop, validações, integração com a interface e execução em segundo plano |
| `main.py` | Autenticação e processamento das solicitações Onvio |
| `settings.py` | Versão, caminhos de rede e departamentos |
| `Frontend/` | Interface e recursos visuais |
| `Services/clients.py` | Leitura da base e importação de seleções |
| `Services/services.py` | Serviços auxiliares do Onvio |
| `Services/report.py` | Geração dos relatórios Excel |
| `launcher.py` | Instalação e abertura da versão publicada |
| `build.ps1` | Compilação do aplicativo |
| `publish.ps1` | Publicação de versões na rede |
| `tests/` | Testes automatizados |

## Requisitos

Para utilização: Windows, Edge WebView2 Runtime, Google Chrome, acesso ao Onvio e à rede corporativa com a unidade Z: mapeada. O pacote compilado não exige instalação de Python pelo usuário.

Para desenvolvimento: Python 3.10 ou superior compatível com as dependências, Git e PowerShell.

## Instalação para desenvolvimento

```powershell
git clone https://github.com/suporte-ti3/onvio_solicitacoes_gerais.git
cd onvio_solicitacoes_gerais
git switch develop
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python app.py
```

Dependências principais: PyWebView, Selenium, Requests, OpenPyXL e PyInstaller.

## Base de clientes

Arquivo oficial:

```text
Z:\Comum\TI\Automações - Auxiliares\Pastas Clientes\Clientes_Ativos.xlsx
```

A primeira linha da aba ativa deve conter os cabeçalhos:

| Código da Domínio | Razão Social | CNPJ/CPF | Client ID |
| --- | --- | --- | --- |

O aplicativo lê a base sem modificá-la. Códigos duplicados, códigos ausentes e razões sociais vazias são rejeitados. IDs ausentes podem ser consultados no Onvio durante o processamento. Se a base mudar após a seleção, o usuário deverá atualizar a lista e confirmar novamente os clientes.

Para importar uma seleção, utilize uma planilha com os cabeçalhos `Código da Domínio` em A1 e `Razão Social` em B1.

As variáveis de ambiente `ONVIO_CLIENTS_FILE` e `ONVIO_DISTRIBUTION` permitem configurar caminhos alternativos. O publicador e o Launcher utilizam o caminho de distribuição definido em `settings.py`.

## Utilização

1. Abra o aplicativo pelo Launcher.
2. Informe as credenciais autorizadas do Onvio.
3. Selecione os clientes e o departamento responsável.
4. Preencha assunto, descrição e selecione os anexos, quando necessários.
5. Inicie o envio e acompanhe o progresso.
6. Salve o relatório ao finalizar.

O relatório possui duas abas: **Resumos**, com indicadores de desempenho e contagens, e **Resultados**, com status, detalhes, ticket, etapa e duração por cliente. Apenas resultados OK são contabilizados como sucesso; os demais resultados processados são ocorrências.

## Compilação e publicação (TI)

Para o procedimento completo de atualização, distribuição, homologação e rollback, consulte o [Manual de releases](releases.md).

Os scripts de compilação e publicação já incluem as correções de codificação para Windows PowerShell. O `build.ps1` localiza o ícone por padrão de nome, sem depender de caracteres acentuados. O `publish.ps1` configura UTF-8 na comunicação com Python e obtém o destino diretamente de `settings.py`.

Antes de publicar, confirme que o diretório de distribuição existe e que a equipe de TI possui permissão de escrita.

Compile o aplicativo:

```powershell
.\build.ps1
```

Teste a pasta completa `dist\OnvioSolicitacoes`, incluindo suas dependências. Não distribua somente o executável principal.

Para publicar uma nova versão, altere `VERSION` em `settings.py`, valide o aplicativo e execute o publicador com a mesma versão:

```powershell
.\publish.ps1 -Version "2.0.1"
```

O exemplo pressupõe que `VERSION` já foi alterado para 2.0.1. O publicador valida a versão e o destino, impede sobrescrita de pacotes, executa a compilação, compacta o aplicativo, calcula o SHA-256 e atualiza o manifesto. Ao concluir, exibe `PUBLICACAO CONCLUIDA!` e os caminhos do pacote e do manifesto.

Diretório de distribuição:

```text
Z:\Comum\TI\Desenvolvimento\RPAs em código\Onvio\RPA_Solicitacoes_Gerais
├── OnvioLauncher.exe
├── manifest.json
└── Versoes/
    └── 2.0.0.zip
```

O manifesto registra versão, pacote e SHA-256. Restrinja a escrita na pasta aos responsáveis de TI: o hash detecta corrupção, mas não substitui assinatura digital ou controle de acesso.

### Compilar o Launcher

```powershell
$icon = Get-ChildItem -Path ".\Frontend\Images" -Filter "*EFE-Contabilidade-v2.ico" -File | Select-Object -First 1
python -m PyInstaller --noconfirm --clean --onefile --noconsole --name OnvioLauncher --icon "$($icon.FullName)" launcher.py
```

Copie `dist\OnvioLauncher.exe` para o diretório de distribuição e disponibilize atalhos aos usuários.

### Instalação e atualização

A cada abertura, o Launcher consulta o manifesto. Caso a versão indicada ainda não esteja instalada, copia o ZIP, valida seu SHA-256, extrai os arquivos e inicia o aplicativo localmente. Versões anteriores são preservadas.

```text
%LOCALAPPDATA%\EFE\OnvioSolicitacoes\2.0.0
```

O Launcher exige acesso à rede mesmo quando uma versão já está instalada. Para reversão, TI pode apontar o manifesto para uma versão anterior preservada, com o hash correspondente.

## Testes e homologação

A versão 2.0.0 foi publicada, teve o hash do pacote validado e foi executada em dois computadores, conforme homologação informada pelo responsável pelo projeto.

Antes de cada publicação:

- Verificar abertura, carregamento da base, seleção e importação de clientes.
- Validar campos obrigatórios, anexos e atualização da base.
- Realizar envio autorizado para cliente de teste e conferir o relatório.
- Verificar comportamento em falhas de rede e autenticação.
- Testar instalação, reabertura, atualização e reversão em ambiente controlado.

Testes automatizados do relatório:

```powershell
python -m unittest discover -s tests
```

A atualização entre versões e a reversão ainda precisam de homologação prática.

## Cuidados operacionais

- Não reenviar automaticamente solicitações com resultado incerto; verificar primeiro o Onvio.
- Em falhas parciais, consultar o ID do ticket antes de repetir a operação.
- Não há controle de duplicidade entre estações nem recuperação automática de anexos.
- Não registrar credenciais ou dados de clientes no repositório.
- Manter a base oficial e os pacotes de distribuição sob controle de acesso.

## Manutenção

Desenvolvimento e testes na branch `develop`. A branch `main` destina-se à versão estável após homologação. A branch `backup` deve permanecer preservada.

Projeto de uso interno — manutenção pela equipe de TI.
