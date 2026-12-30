; ==========================================
; Script de instalador - LoteFacil EFE
; ==========================================

[Setup]
AppName=LoteFacil EFE
AppVersion=1.0
AppPublisher=Grupo EFE
DefaultDirName={localappdata}\Grupo EFE\LoteFacil EFE
DefaultGroupName=Grupo EFE
DisableProgramGroupPage=yes
PrivilegesRequired=admin
OutputDir=Output
OutputBaseFilename=Instalador_LoteFacil_EFE
SetupIconFile=Images\icone-pasta-efe.ico
UninstallDisplayIcon={app}\LoteFacil EFE.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern

; ==========================================
; Arquivos que serão instalados
; ==========================================

[Files]
Source: "dist\LoteFacil EFE.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "Images\icone-pasta-efe.ico"; DestDir: "{app}\Images"; Flags: ignoreversion

; ==========================================
; Atalhos criados
; ==========================================

[Icons]
; Atalho na área de trabalho (somente se o usuário marcar a tarefa)
Name: "{userdesktop}\LoteFacil EFE"; Filename: "{app}\LoteFacil EFE.exe"; IconFilename: "{app}\Images\icone-pasta-efe.ico"; Tasks: desktopicon
; Atalho no menu iniciar
Name: "{group}\LoteFacil EFE"; Filename: "{app}\LoteFacil EFE.exe"; IconFilename: "{app}\Images\icone-pasta-efe.ico"

; ==========================================
; Tarefas opcionais mostradas ao usuário
; ==========================================

[Tasks]
Name: "desktopicon"; Description: "Criar um atalho na Área de Trabalho"; GroupDescription: "Tarefas adicionais:"

; ==========================================
; Executa o app ao final da instalação (opcional)
; ==========================================

[Run]
Filename: "{app}\LoteFacil EFE.exe"; Description: "Executar LoteFacil EFE"; Flags: nowait postinstall skipifsilent