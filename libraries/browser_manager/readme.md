### Argumentos para o chrome_manager
## Configuração da janela do navegador
--window-sixe=W,H -> Define o tamanho da janela -> Ex: --window-size=800,600
--window-position=X,Y -> Define a posição da janela na tela -> Ex: --window-position=0,0
--start-maximized -> Inicia a janela maximizada
--start-fullscreen -> Inicia em tela cheia
--kiosk -> Inicia em modo quiose (Tela cheia sem controles.)

## Modo de execução
--headless=new -> Modo sem interface gráfica (segundo plano)
--headless=old -> Modo headless antigo (segundo plano)
--disable-gpu -> Desabilita aceleração de hardware (GPU) -> Necessário para o modo headless no Windows
--incognito -> Inicia o navegador no modo anônimo
--private -> Inicia o navegador no modo anônimo

## Gerenciamento de perfil e dados
--user-data-dir=DIR -> Define o diretório de dados do usuário -> Ex: --user-data-dir=C:\Users\Usuario\AppData\Local\Google\Chrome\User Data
--temp-profile -> Usa um perfil temporário (descartável)
--no-first-run -> Pula a tela de início na primeira execução (Chrome)
--disable-extensions -> Desabilita todas as extensões do navegador

## Proxy e rede
--proxy-server=HOST:PORT -> Define o servidor proxy -> Ex: --proxy-server=192.168.1.100:8080
--no-proxy-server -> Desabilita o uso de proxy
--proxy-auto-detect -> Detecta automaticamente as configurações de proxy
--proxy-pac-url=URL -> Define a URL para o arquivo PAC (Proxy Auto-Config) -> Ex: --proxy-pac-url=http://example.com/proxy.pac

## Automação e Debug
--remote-debugging-port=PORT -> Habilita DevTools Protocol na porta específicada -> Ex: --remote-debugging-port=9222
--auto-open-devtools-for-tabs -> Abre DevTools automaticamente para cada aba nova
--enable-logging -> Habilita logs de navegador (útil em depurações)

## Headless Tools (Automação)
--screenshot[=FILE] -> Salva screnshot da página em modo headless -> Ex: --screenshot=page.png
--print-to-pdf[=FILE] -> Salva página como PDF em modo headless -> Ex: --print-to-pdf=page.pdf
--dump-dom -> Exibe o DOM renderizado no console (headless)
--repl -> Modo REPL para avaliar JS no console (headless)

## Container/Docker
--no-sandbox -> Desabilita o sandboxing (necessário em alguns ambientes de container)
--disable-dev-shm-usage -> Usa "/tmp" em vez de "/dev/shm" para armazenamento temporário

## Comportamento da navegação
--new-window -> Abre URL em nova janela
--app=URL -> Abre URL em modo aplicativo (sem barras de endereço no navegador) -> Ex: --app=https://webapp.com

--disable-popup-blocking -> Desabilita bloqueio de pop-ups

## Segurança e Privacidade
--disable-web-security -> Desabilita políticas de segurança (CORS, etc.) -> Somente para testes (Não recomendado em produção)
--allow-running-insecure-content -> Permite contéudo inseguro em páginas seguras (HTTPS) -> Somente para testes (Não recomendado em produção)
--password-store=BACKEND -> Define o backend para armazenar senhas (ex: --password-store=basic) -> Ex: --password-store=basic

## Informações e ajuda
--help -> Mostra ajuda
-h -> Mostra ajuda
--version -> Mostra a versão do chrome





### Preferências para o navegador
## Download e arquivos
download.default_directory -> Str -> Define o diretório padrão para downloads -> Ex: download.default_directory=C:\Downloads
download.prompt_for_download -> Bool -> Permite o download de arquivos sem solicitar confirmação
download_directory_upgrade -> Bool -> Permite atualizar o diretório de download durante a sessão
download.extensions_to_open -> Str -> Lista de extensões de arquivos para abrir automaticamente
plugins.always_open_pdf_externally -> Bool -> Abre arquivos PDF's externamente
safebrownsing.enabled -> Bool -> Habilita/Desabilita a proteção de navegação segura do Google
browser.helperApps.neverAsk.saveToDisk - Str -> Lista de tipos MIME para salvar arquivos automaticamente sem solicitar confirmação

## Configuração de conteúdo - Popups
profile.default_content_settings.popups -> Int -> Bloqueia/Desbloqueia popups

## Downloads Automáticos Múltiplos
profile.default_content_setting_values.automatic_downloads -> Int -> Habilita/Desabilita download automático de diversos arquivos sem solicitar confirmação
profile.content_settings.exceptions.automatic_downloads.*.setting -> Int -> Habilita/Desabilita download automático de diversos arquivos sem solicitar confirmação para sites específicos

## Gerenciamento do Perfil
profile.password.manager_enabled -> Bool -> Desabilita o gerenciador de senhas
credentials_enable_service -> Bool -> Desabilita o serviço de credenciais do navegador
profile.default_content_setting_values.cookies -> Int -> Permite o Bloqueia cookies de terceiros
profile.default_content_setting_values.images -> Int > Permite/Desabilita o carregamento de imagens
profile.default_content_setting_values.javascript -> Int -> Permite/Desabilita o carregamento de JavaScript
profile.default_content_setting_values.geolocation -> Int -> Permite/Desabilta/Pergunta para permitir acesso a localização do usuário
profile.default_content_setting_values.notifications -> Int -> Permite/Desabilta/Pergunta para permitir notificações do navegador
profile.default_content_setting_values.plugins -> Int -> Permite/Desabilta/Pergunta para permitir plugins do navegador

## Configurações de Privacidade e Segurança
profile.cookie_controls_mode -> Str -> Controla o bloqueio de cookies de terceiros
profile.content_settings.enable_quiet_permission_ui.notifications -> Bool -> Ativa UI silenciosa para notificações

## Configurações de Página Inicial e Sessão
homepage -> Str -> Define a URL da página inicial
homepage_is_newtabpage -> Bool -> Usa a nova aba como página inicial
browser.show_home_button -> Bool -> Mostra botão home na barra de ferramentas
sessions.restore_on_startup -> Int -> 1 = Nova aba, 2 = última sessão, 3 = Restaurar sessão e 4 = URL's específicas
session.startup_urls -> Array -> Lista de URL's para abrir na inicialização do navegador