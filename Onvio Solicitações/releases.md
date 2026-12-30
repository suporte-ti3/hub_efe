# Manual de releases — Onvio Solicitações Gerais

Este documento orienta a equipe de TI na preparação, homologação, publicação, distribuição e reversão de versões do aplicativo. Os exemplos utilizam Windows PowerShell e a transição de 2.0.0 para 2.0.1. Execute os comandos na raiz do repositório, com o ambiente virtual ativo, salvo indicação contrária.

## 1. Como funciona a distribuição

O GitHub armazena o código-fonte; a rede corporativa armazena os pacotes publicados. O Launcher consulta o manifesto da rede a cada abertura e executa a versão indicada, instalada no perfil local do usuário. Não há integração automática entre um push no GitHub e a publicação na rede.

| Componente | Função |
| --- | --- |
| settings.py | Número da versão e caminhos de configuração |
| build.ps1 | Compilação do aplicativo com PyInstaller |
| publish.ps1 | Compilação, compactação, hash e publicação do manifesto |
| launcher.py | Instalação e abertura da versão indicada |
| manifest.json | Identificação da versão ativa e hash do pacote |
| Versoes/ | Histórico dos pacotes publicados |

Diretório oficial:

~~~text
Z:\Comum\TI\Desenvolvimento\RPAs em código\Onvio\RPA_Solicitacoes_Gerais
├── OnvioLauncher.exe
├── manifest.json
└── Versoes/
    ├── 2.0.0.zip
    └── 2.0.1.zip (exemplo futuro)
~~~

Instalação local por usuário:

~~~text
%LOCALAPPDATA%\EFE\OnvioSolicitacoes\
├── 2.0.0\
│   ├── OnvioSolicitacoes.exe
│   └── _internal\
└── 2.0.1\ (exemplo futuro)
~~~

O Launcher não atualiza um processo em execução. A atualização ocorre na próxima abertura pelo Launcher, não pelo executável principal local. As versões anteriores são preservadas; não há limpeza automática.

## 2. Política de versões

Adote a convenção MAJOR.MINOR.PATCH como padrão de manutenção:

| Alteração | Exemplo |
| --- | --- |
| Correção de bug ou ajuste visual pequeno | 2.0.0 → 2.0.1 |
| Nova funcionalidade compatível | 2.0.1 → 2.1.0 |
| Mudança incompatível de arquitetura ou operação | 2.1.0 → 3.0.0 |

O publicador aceita três grupos numéricos separados por pontos. Não use sufixos beta ou rc com o script atual. Nunca reutilize um número publicado, mesmo para corrigir um erro pequeno: o Launcher considera uma versão instalada quando encontra seu executável, sem revalidar os arquivos locais a cada abertura.

Alterar somente a planilha oficial de clientes não exige release. Alterações em código, recursos incorporados, dependências ou configurações empacotadas exigem nova compilação e versão.

## 3. Pré-requisitos

- Windows, Git, Python compatível com as dependências e PowerShell na estação de desenvolvimento.
- Acesso ao repositório e permissão de publicação na rede.
- Unidade Z: mapeada; pasta de distribuição existente.
- Edge WebView2 Runtime, Google Chrome e acesso ao Onvio nas estações de uso.
- Permissão de leitura dos pacotes e da base oficial para os usuários; escrita na distribuição restrita à TI.
- Nenhuma publicação concorrente: o script usa um manifesto temporário de nome fixo.

Não inclua credenciais, dados de clientes, venv, build, dist ou relatórios reais em commits. Revise os arquivos preparados para commit.

## 4. Preparar o desenvolvimento

~~~powershell
git status
git switch develop
git pull --ff-only origin develop
~~~

Se houver alterações locais pendentes, preserve-as em commit apropriado ou stash antes de trocar de branch. Se o pull falhar por divergência, investigue antes de prosseguir; não force a atualização.

Caso ainda não exista ambiente virtual:

~~~powershell
python -m venv venv
~~~

Ative e instale as dependências:

~~~powershell
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
~~~

Implemente as modificações em develop. A branch main representa a versão estável; backup deve permanecer intocada.

## 5. Definir a versão

Edite settings.py:

~~~python
VERSION = "2.0.1"
~~~

Confirme:

~~~powershell
python -c "from settings import VERSION; print(VERSION)"
~~~

Atualize a versão indicada no README.md, se aplicável, e registre as mudanças. Exemplo de notas de release:

~~~markdown
## 2.0.1
- Corrigido: descrição do problema resolvido.
- Alterado: descrição do comportamento modificado.
- Testes: cenários efetivamente validados.
~~~

Não apresente testes não realizados como concluídos.

## 6. Testar antes da publicação

~~~powershell
python -m unittest discover -s tests
python app.py
~~~

Teste a abertura, rodapé com versão, carregamento da base, pesquisa, seleção, importação, departamento obrigatório, anexos, logs e relatório. Realize envios somente para clientes de teste autorizados; confira tickets no Onvio. Em resultado incerto ou falha parcial, não reenvie sem verificar o ticket.

Feche o aplicativo e compile:

~~~powershell
.\build.ps1
~~~

O script localiza o ícone pelo padrão de nome, empacota o frontend e dependências e gera:

~~~powershell
& ".\dist\OnvioSolicitacoes\OnvioSolicitacoes.exe"
~~~

Teste o executável, não apenas o Python. Mantenha toda a pasta dist\OnvioSolicitacoes junto ao executável. O publicador fará nova compilação; preserve o ambiente e as dependências usados na homologação.

## 7. Registrar o código no GitHub

~~~powershell
git status
git diff
git add -u
# Adicione explicitamente os novos arquivos necessários com git add.
git diff --cached
git commit -m "release: versao 2.0.1"
git push origin develop
~~~

Após homologação, integre à main (ou abra um pull request develop → main, se exigido pela política do repositório):

~~~powershell
git switch main
git pull --ff-only origin main
git merge develop
git push origin main
~~~

Resolva conflitos e valide novamente antes de publicar. Se o merge falhar, não prossiga. Confira que a árvore a publicar corresponde ao código aprovado:

~~~powershell
git status
git rev-parse HEAD
git diff --stat develop main
~~~

Registre o commit no histórico da release. Não altere backup. O push não distribui o aplicativo.

## 8. Publicar na rede

Feche o executável de teste. Antes de publicar, confira o destino e a versão:

~~~powershell
python -c "from settings import DISTRIBUTION, VERSION; print(DISTRIBUTION); print(VERSION)"
~~~

O destino deve ser o diretório oficial, com a grafia correta de “código”. A variável ONVIO_DISTRIBUTION, quando definida, pode substituir o destino padrão.

Faça uma cópia do manifesto atual em local de manutenção protegido, para eventual reversão. Exemplo:

~~~powershell
$root = "Z:\Comum\TI\Desenvolvimento\RPAs em código\Onvio\RPA_Solicitacoes_Gerais"
Copy-Item -LiteralPath (Join-Path $root "manifest.json") -Destination ".\manifest-anterior.json" -ErrorAction Stop
~~~

Na primeira publicação, não há manifesto anterior. Não inclua essa cópia temporária no Git.

Execute:

~~~powershell
.\publish.ps1 -Version "2.0.1"
~~~

O script configura UTF-8 na comunicação com Python, lê DISTRIBUTION e VERSION, valida a versão e o diretório, impede sobrescrita de ZIP existente, compila, compacta, calcula SHA-256 e substitui o manifesto após criar o pacote.

Aguarde:

~~~text
PUBLICACAO CONCLUIDA!
Versao: 2.0.1
Pacote: ...\Versoes\2.0.1.zip
Manifesto: ...\manifest.json
~~~

Não interrompa a publicação. A troca do manifesto torna a versão disponível para todos os usuários que abrirem o Launcher. Não existe implantação gradual automática.

## 9. Validar a publicação

Execute o bloco completo. Ele interrompe a validação em caso de erro e evita falsos positivos por comparação de valores nulos:

~~~powershell
& {
    $ErrorActionPreference = "Stop"
    $root = "Z:\Comum\TI\Desenvolvimento\RPAs em código\Onvio\RPA_Solicitacoes_Gerais"
    $m = Get-Content -LiteralPath (Join-Path $root "manifest.json") -Raw | ConvertFrom-Json
    if ($m.version -ne "2.0.1") { throw "Versao inesperada." }
    if ($m.package -ne "Versoes/$($m.version).zip") { throw "Pacote inesperado." }
    if ($m.sha256 -notmatch '^[a-fA-F0-9]{64}$') { throw "Hash invalido." }
    $zip = Join-Path $root $m.package
    $hash = (Get-FileHash -LiteralPath $zip -Algorithm SHA256).Hash
    if ($hash -ne $m.sha256) { throw "Hash divergente." }
    Write-Host "PACOTE VALIDADO COM SUCESSO!" -ForegroundColor Green
}
~~~

Adapte a versão esperada em futuras publicações. O hash verifica a integridade do ZIP, não a autenticidade do publicador nem o funcionamento do aplicativo.

## 10. Distribuir e homologar a atualização

1. Feche o aplicativo na estação de TI.
2. Abra OnvioLauncher.exe na rede.
3. Aguarde a instalação e confira a versão no rodapé.
4. Abra Windows + R e informe %LOCALAPPDATA%\EFE\OnvioSolicitacoes para conferir a nova pasta.
5. Feche e reabra pelo Launcher; confirme que a versão abre sem nova extração.
6. Repita em outro computador, preferencialmente sem Python instalado.
7. Valide as funcionalidades alteradas e comunique a disponibilidade aos funcionários.

Os funcionários devem usar sempre o mesmo atalho para o Launcher da rede. Não precisam copiar ZIP, instalar Python ou substituir o executável principal manualmente.

Sugestão de comunicado: “A versão 2.0.1 do Onvio Solicitações Gerais está disponível. Finalize qualquer processamento em andamento, feche o aplicativo e abra novamente pelo atalho habitual.”

Após validar a versão publicada, opcionalmente registre uma tag Git:

~~~powershell
git tag -a v2.0.1 -m "Release 2.0.1"
git push origin v2.0.1
git switch develop
~~~

Crie a tag somente no commit correspondente ao código publicado. Uma GitHub Release com notas de versão é opcional e não substitui o publicador da rede.

## 11. Quando recompilar o Launcher

Atualizações comuns do aplicativo não exigem novo Launcher. Recompile quando alterar launcher.py, seu ícone ou configurações incorporadas relevantes (por exemplo, o caminho padrão de distribuição).

~~~powershell
$icon = Get-ChildItem -Path ".\Frontend\Images" -Filter "*EFE-Contabilidade-v2.ico" -File | Select-Object -First 1
if (-not $icon) { throw "Icone nao encontrado." }
python -m PyInstaller --noconfirm --clean --onefile --noconsole --name OnvioLauncher --icon "$($icon.FullName)" launcher.py
if ($LASTEXITCODE -ne 0) { throw "Falha na compilacao." }
~~~

Teste dist\OnvioLauncher.exe antes de substituir o arquivo na rede. Preserve uma cópia do Launcher anterior em local protegido. Combine a substituição com os usuários para evitar arquivo em uso. Atalhos que apontam para o arquivo da rede continuam válidos; cópias locais do Launcher precisam ser substituídas separadamente.

## 12. Reverter uma atualização (rollback)

Se uma versão publicada apresentar falha grave, interrompa novos envios e avise os usuários. A reversão altera a versão ativa no manifesto, sem excluir os pacotes. Não use publish.ps1 para republicar uma versão existente.

Exemplo: retornar à versão 2.0.0. Antes, confirme que o ZIP anterior é confiável, que seu hash coincide com o registro original preservado e que não há publicação concorrente.

~~~powershell
& {
    $ErrorActionPreference = "Stop"
    $root = "Z:\Comum\TI\Desenvolvimento\RPAs em código\Onvio\RPA_Solicitacoes_Gerais"
    $previous = Get-Content -LiteralPath ".\manifest-anterior.json" -Raw | ConvertFrom-Json
    if ($previous.version -ne "2.0.0") { throw "Versao de rollback inesperada." }
    if ($previous.package -ne "Versoes/$($previous.version).zip") { throw "Pacote invalido." }
    if ($previous.sha256 -notmatch '^[a-fA-F0-9]{64}$') { throw "Hash invalido." }
    $zip = Join-Path $root $previous.package
    if ((Get-FileHash -LiteralPath $zip -Algorithm SHA256).Hash -ne $previous.sha256) {
        throw "Pacote anterior nao corresponde ao manifesto preservado."
    }
    $dest = Join-Path $root "manifest.json"
    $tmp = Join-Path $root ("rollback-" + [guid]::NewGuid().ToString() + ".tmp")
    [IO.File]::WriteAllText($tmp, ($previous | ConvertTo-Json), [Text.UTF8Encoding]::new($false))
    [IO.File]::Replace($tmp, $dest, $null)
    Write-Host "ROLLBACK PUBLICADO" -ForegroundColor Green
}
~~~

Execute na estação onde foi preservado o manifesto anterior. Se não houver registro confiável, recupere-o antes de reverter. Não recalcule um hash e trate-o como prova de autenticidade.

Peça aos usuários que encerrem o aplicativo e reabram pelo Launcher. Confirme a versão anterior e o funcionamento. O rollback não desfaz solicitações já enviadas ao Onvio nem modifica o código no GitHub. Corrija o problema em develop e publique um novo número (por exemplo, 2.0.2).

## 13. Diagnóstico de problemas

| Sintoma | Verificação / ação |
| --- | --- |
| Versão difere de settings.py | Ajustar VERSION ou o argumento -Version. |
| Versão já publicada | Não sobrescrever; utilizar novo número. Se houve publicação interrompida, investigar ZIP e manifesto antes de qualquer limpeza. |
| Diretório não encontrado | Conferir Z:, permissões, caminho e ONVIO_DISTRIBUTION. |
| Caminho com cÃ³digo ou c├│digo | Confirmar scripts atualizados e UTF-8. Não criar diretórios alternativos. |
| Ícone não encontrado | Conferir Frontend\Images e padrão *EFE-Contabilidade-v2.ico. |
| Falha de compilação | Conferir erro fatal do PyInstaller, dependências, ambiente virtual e executável em uso. |
| ZIP existe, mas manifesto não mudou | Publicação incompleta; preservar manifesto ativo, investigar e usar novo número se necessário. |
| Pacote corrompido | Comparar SHA-256 com manifesto confiável; não desabilitar a validação. |
| Launcher não abre | Conferir rede, manifesto, ZIP, permissões e mensagem de erro; testar launcher.py em ambiente de desenvolvimento. |
| Aplicativo abre versão antiga | Confirmar manifesto, atalho e encerramento da instância anterior. |
| Instalação local incompleta | Fechar aplicativo e Launcher; inspecionar pasta da versão. Com autorização, renomear a pasta defeituosa para diagnóstico e reabrir o Launcher para reinstalar. |
| Aplicativo não abre após instalação | Conferir WebView2, Chrome, antivírus e dependências; testar compilação com console para diagnóstico. |

O Launcher atual exige rede mesmo se a versão já estiver instalada. Ele usa Versoes/<version>.zip, não o campo package para localizar o arquivo; mantenha ambos coerentes. Não possui fallback offline, bloqueio global de instalações simultâneas, verificação contínua dos arquivos instalados ou atualização automática do próprio Launcher.

## 14. Segurança e manutenção

- Restrinja escrita em manifest.json, Versoes e Launcher à TI. SHA-256 não substitui assinatura digital nem permissões.
- Preserve pacotes anteriores e seus manifestos originais em armazenamento controlado.
- Não exclua a versão ativa nem pacotes necessários para rollback.
- Limpeza de versões locais deve ocorrer apenas com aplicativos fechados e política de retenção definida pela TI.
- Evite publicar durante processamento crítico; não há mecanismo central para impedir execução da versão anterior.
- Registre data, responsável, versão, commit, hash, mudanças, testes e eventual rollback.

## 15. Checklist de release

- [ ] develop atualizada e alterações revisadas.
- [ ] VERSION incrementada e documentação atualizada.
- [ ] Testes automatizados e manuais realizados.
- [ ] Executável compilado e testado.
- [ ] Commit e push realizados; main integrada após aprovação.
- [ ] Manifesto anterior preservado.
- [ ] Destino e permissões conferidos.
- [ ] Publicação concluída sem erros.
- [ ] ZIP e SHA-256 validados.
- [ ] Atualização pelo Launcher testada em duas estações.
- [ ] Usuários comunicados e registro da release concluído.

## 16. Registro de homologação

A versão 2.0.0 teve seu pacote validado e foi executada em dois computadores, conforme informado pelo responsável. A atualização entre versões e o rollback ainda precisam de homologação prática. Os comandos deste manual descrevem o procedimento previsto pelos scripts atuais; não representam execução de uma nova publicação.

Consulte também [README.md](README.md) para arquitetura e operação do aplicativo.
