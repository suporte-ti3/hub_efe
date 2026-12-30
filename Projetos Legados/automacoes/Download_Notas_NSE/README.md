# Download NFSe ADN

Aplicativo desktop para consultar documentos NFSe na API ADN, classificá-los
como emitidos, recebidos ou outros do lote e gerar XML, PDF e relatório Excel
por empresa.

## Ordem das consultas

Para cada empresa selecionada, o aplicativo tenta primeiro o certificado da
**EFE CONTABILIDADE**, enviando o CNPJ do cliente em `cnpjConsulta`. Se a API
rejeitar essa tentativa, usa o certificado próprio do cliente como fallback.
Clientes sem certificado próprio continuam aparecendo na lista e podem ser
consultados por procuração.

O CNPJ nunca é deduzido pelo nome da pasta. Ele vem de um certificado legível
(válido ou vencido) ou do cadastro compartilhado em
`Z:\Comum\TI\Apps Instalação\Download_NSE_ADN\Cadastro_CNPJs_NFSe.xlsx`. O
botão **Cadastro de CNPJs** abre uma tela interna para editar uma empresa por
vez. Cada gravação relê a base, usa bloqueio exclusivo curto, cria backup e
substitui o arquivo de forma atômica. A base registra origem, usuário e data da
alteração; o programa recarrega os CNPJs automaticamente depois de salvar.

## Prestadas para o Domínio

O botão **Prestadas para o Domínio** processa somente as empresas selecionadas
e abre uma janela própria para selecionar mês e ano. Esse fluxo filtra
exclusivamente pela competência (`dCompet`) e apenas documentos em que o cliente
é o prestador. Os XMLs e o relatório de
cada empresa são gravados em
`Z:\Tributário_Gestão\ROTINAS AUTOMATICAS\NFSe\<PASTA>\<MMAAAA>`, por
exemplo `NFSe\632-EMPRESA\112026`, sem PDF e sem subpasta `Emitidas`. O modo Domínio
aceita somente datas inicial e final dentro do mesmo mês e substitui apenas a
pasta daquele período, preservando os meses anteriores. A coluna `PASTA` é mantida no cadastro compartilhado e
pode ser editada pela tela **Cadastro de CNPJs**.

Os XMLs são separados por tipo em arquivos como
`XMLs_Emitidas_<timestamp>.zip`, `XMLs_Recebidas_<timestamp>.zip` e
`XMLs_Eventos_<timestamp>.zip`, sempre sem pastas internas. No modo Domínio, o
ZIP `Prestadas` e o relatório ficam em `NFSe\empresa\MMAAAA`; o ZIP `Eventos`
fica separadamente em `Eventos-NFSe\empresa\MMAAAA`. Recebidas e documentos
sem relação comprovada continuam excluídos.

Na raiz de `NFSe` é criado `Relatorio_de_Download_<timestamp>_UTC-3.xlsx`, com CNPJ, razão
social e o sucesso ou motivo do erro de cada empresa selecionada. O botão
**Selecionar por planilha** aceita um `.xlsx` com coluna `CNPJ`, limpa a seleção
anterior e marca automaticamente as empresas correspondentes.

No download comum, o controle **Filtrar período por** permite escolher entre
`Emissão` e `Competência`. Os demais controles da tela principal (datas, tipo de
nota, formatos e destino) não interferem no fluxo do Domínio.

Ao final, o arquivo `Relatorio_de_Download_<timestamp>_UTC-3.xlsx` é criado na pasta de saída
com a situação de todas as empresas: procuração EFE, certificado próprio ou
falha nas duas formas. Ele também é gerado quando não há notas novas.

Por padrão, o cadastro da EFE é localizado pelo nome na rede e pela senha no
KeePass. Caso seja necessário, `EFE_COMPANY_NAME`, `EFE_CERTIFICATE_PATH` e
`EFE_CERTIFICATE_PASSWORD` podem ser definidos no `.env`.

## Relatório Excel

A opção **Gerar relatório Excel (.xlsx)** pode ser usada sozinha ou junto com
XML/PDF. O aplicativo cria um relatório na pasta de cada empresa com todas as
notas aprovadas pelos filtros, inclusive as classificadas como
`Outros_do_lote`.

A planilha segue as 47 colunas do modelo de referência. A coluna
`COMPETÊNCIA` vem exclusivamente de `dCompet` no XML; ela não é calculada a
partir do mês de emissão (`dhEmi`).

## Requisitos

- Windows com acesso ao compartilhamento corporativo;
- Python 3.10 ou superior;
- [uv](https://docs.astral.sh/uv/) instalado;
- certificado A1 e cadastro correspondente no KeePass.

## Configuração segura do KeePass

Nenhuma senha mestra fica no código ou no executável.

Em desenvolvimento:

```powershell
Copy-Item .env.example .env
notepad .env
```

Preencha `KEEPASS_MASTER_PASSWORD` e, se necessário,
`KEEPASS_DATABASE_PATH`. O `.env` é ignorado pelo Git.

Na instalação, use:

```text
C:\Users\<USUARIO>\AppData\Local\Downloader\.env
```

O arquivo deve ficar ao lado do Launcher, e não dentro de `Downloader\app`,
pois a pasta `app` é substituída nas atualizações.

## Desenvolvimento

```powershell
uv sync --locked --group dev
uv run --no-sync python main.py
```

Testes automatizados:

```powershell
uv run --no-sync python -B -m unittest discover -s tests -v
```

## Gerar uma atualização

Para incrementar a versão patch, testar, compilar e gerar ZIP/hash:

```powershell
.\release.ps1 -Bump patch
```

Para compilar novamente sem alterar a versão:

```powershell
.\release.ps1
```

`project.version` em `pyproject.toml` é a única fonte da versão. O script usa
`uv version`, gera `dist\DownloadNFSe\version.json` e cria:

```text
Download_Notas_NSE_<VERSAO>.zip
Download_Notas_NSE_<VERSAO>.sha256.txt
```

Consulte [HowTo.md](HowTo.md) para publicar o ZIP e atualizar o manifesto.
