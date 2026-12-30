# LoteFacil EFE — Guia de Build e Instalador

Documentação para empacotar o aplicativo em `.exe` e gerar o instalador
distribuível para os usuários finais.

---

## Pré-requisitos

| Ferramenta | Versão mínima | Como instalar |
|---|---|---|
| Python | 3.10+ | https://www.python.org/downloads/ |
| PyInstaller | 6.x | `pip install pyinstaller` |
| Inno Setup | 6.x | `winget install --id JRSoftware.InnoSetup -e -s winget` |
| Pillow | (já vem com CustomTkinter) | — |

> **Importante:** todos os comandos abaixo assumem que você está na **raiz do projeto**
> (`LoteFacil_EFE/`), com o ambiente virtual ativado.

---

## Estrutura esperada do projeto
LoteFacil_EFE/
├── app.py
├── main.py
├── rules.py
├── config.py
├── Images/
│ └── icone-pasta-efe.ico
├── instalador.iss ← criado no passo 3
└── venv/ ← ambiente virtual (não versionar)


---

## Passo 1 — Empacotar o aplicativo em `.exe`

No **PowerShell**, na raiz do projeto:

```powershell
pyinstaller --onefile --noconsole `
  --name "LoteFacil EFE" `
  --icon "Images\icone-pasta-efe.ico" `
  --add-data "Images\icone-pasta-efe.ico;Images" `
  app.py

O que cada flag faz
Flag	Função
--onefile	Gera um único .exe (sem pasta de dependências).
--noconsole	Não abre janela de terminal ao executar.
--name "LoteFacil EFE"	Nome do executável gerado.
--icon "..."	Ícone do arquivo .exe.
--add-data "origem;destino"	Embute o .ico dentro do executável para o app usar em runtime. No Windows o separador é ;.
Resultado
text
dist\LoteFacil EFE.exe
⚠️ Nunca distribua o .exe da pasta dist/ diretamente. Ele deve ir
dentro do instalador (passo 3).

Se o .exe não abrir ou fechar sozinho
Rode sem --noconsole para ver o erro no terminal:

powershell
pyinstaller --onefile --name "LoteFacil EFE" `
  --icon "Images\icone-pasta-efe.ico" `
  --add-data "Images\icone-pasta-efe.ico;Images" `
  app.py
Se o erro for relacionado ao CustomTkinter, adicione:

powershell
--collect-all customtkinter
Passo 2 — Limpar builds antigos (opcional, recomendado)
Antes de recompilar, remova restos de builds anteriores:

powershell
Remove-Item -Recurse -Force build, dist -ErrorAction SilentlyContinue
Passo 3 — Criar o instalador com Inno Setup
3.1 — Criar o script instalador.iss
Na raiz do projeto, crie um arquivo chamado instalador.iss com o conteúdo:

ini
[Setup]
AppName=LoteFacil EFE
AppVersion=1.0
DefaultDirName={localappdata}\Grupo EFE\LoteFacil EFE
PrivilegesRequired=admin
OutputDir=Output
OutputBaseFilename=Instalador_LoteFacil_EFE
SetupIconFile=Images\icone-pasta-efe.ico
UninstallDisplayIcon={app}\LoteFacil EFE.exe

[Files]
Source: "dist\LoteFacil EFE.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{userdesktop}\LoteFacil EFE"; Filename: "{app}\LoteFacil EFE.exe"; Tasks: desktopicon
Name: "{group}\LoteFacil EFE"; Filename: "{app}\LoteFacil EFE.exe"

[Tasks]
Name: "desktopicon"; Description: "Criar atalho na área de trabalho"; GroupDescription: "Tarefas adicionais:"
3.2 — Explicação das diretivas principais
Diretiva	Efeito
DefaultDirName={localappdata}\...	Instala em C:\Users\<usuário>\AppData\Local\Grupo EFE\LoteFacil EFE (pasta do usuário atual, criada automaticamente).
PrivilegesRequired=admin	Solicita elevação (UAC) ao executar o instalador.
OutputDir=Output	Pasta onde o instalador final será gerado.
SetupIconFile	Ícone do instalador (não do app).
UninstallDisplayIcon	Ícone mostrado no Painel de Controle.
[Tasks] desktopicon	Cria a caixa de seleção "Criar atalho na área de trabalho".
3.3 — Compilar o instalador
No PowerShell:

powershell
& "C:\Program Files (x86)\Inno Setup 6\ISCC.exe" instalador.iss
Se o Inno Setup foi instalado em outro local, ajuste o caminho.
Você pode localizar o ISCC.exe com:

powershell
Get-ChildItem "C:\Program Files (x86)\Inno Setup*\ISCC.exe"
Resultado
text
Output\Instalador_LoteFacil_EFE.exe
Esse é o arquivo que você distribui para os usuários finais.

Passo 4 — Testar o instalador (obrigatório antes de distribuir)
Desinstale versões antigas em Painel de Controle → Programas.

Apague manualmente restos:

powershell
Remove-Item -Recurse -Force "$env:LOCALAPPDATA\Grupo EFE" -ErrorAction SilentlyContinue
Rode Output\Instalador_LoteFacil_EFE.exe e verifique:

□ O UAC pediu permissão de administrador.
□ A opção de atalho na área de trabalho apareceu.
□ O app foi instalado em AppData\Local\Grupo EFE\LoteFacil EFE\.
□ O atalho na área de trabalho tem o ícone correto.
□ O app abre normalmente pelo atalho.
□ A janela exibe o ícone na barra de título.
□ O app aparece no Painel de Controle (desinstalação).
Problemas comuns
Sintoma	Causa / Solução
Ícone do atalho em branco	Rode ie4uinit.exe -show e reabra o Explorer (cache de ícones).
SmartScreen bloqueia	Normal em instaladores sem assinatura. Usuário clica em "Mais informações → Executar assim mesmo".
App abre e fecha	Recompile sem --noconsole e rode pelo terminal para ver o erro.
Atalho não aparece	Confirme que [Tasks] e [Icons] ... Tasks: desktopicon existem no .iss.
Passo 5 — Distribuir
Envie para o usuário apenas:

text
Instalador_LoteFacil_EFE.exe
O usuário executa, autoriza o UAC, escolhe se quer o atalho e pronto.

Dica: anexe um LEIA-ME.txt avisando sobre o SmartScreen
("O Windows protegeu o computador → Mais informações → Executar assim mesmo").

Atualizações futuras (nova versão)
Quando alterar o código:

Edite a versão no instalador.iss:

ini
AppVersion=1.1
Recompile o .exe (Passo 1).

Recompile o instalador (Passo 3.3).

Distribua o novo Instalador_LoteFacil_EFE.exe.

O Inno Setup substitui os arquivos e preserva o atalho da área de trabalho
automaticamente. Não é necessário desinstalar a versão anterior.

Comandos rápidos (TL;DR)
powershell
# 1. Limpar builds antigos
Remove-Item -Recurse -Force build, dist, Output -ErrorAction SilentlyContinue

# 2. Gerar .exe
pyinstaller --onefile --noconsole `
  --name "LoteFacil EFE" `
  --icon "Images\icone-pasta-efe.ico" `
  --add-data "Images\icone-pasta-efe.ico;Images" `
  app.py

# 3. Gerar instalador
& "C:\Program Files (x86)\Inno Setup 6\ISCC.exe" instalador.iss

# 4. Instalador final em:
#    Output\Instalador_LoteFacil_EFE.exe
Notas técnicas
Por que {localappdata} em vez de caminho fixo? Um caminho como
C:\Users\DylandeOliveiraRighi\... só funciona no seu PC. {localappdata}
resolve para o AppData\Local do usuário atual, funcionando em qualquer máquina.

Por que --add-data? O .exe empacotado pelo PyInstaller é extraído em
uma pasta temporária (sys._MEIPASS) ao rodar. O --add-data garante que o
.ico esteja disponível lá, e o app.py usa getattr(sys, "_MEIPASS", ...)
para localizá-lo.

Assinatura de código: para eliminar o aviso do SmartScreen seria
necessário um certificado de assinatura (pago). Para uso interno, geralmente
não compensa.