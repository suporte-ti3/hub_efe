# Auditoria técnica profunda — Power Apps “Suporte TI” e Power Automate

## Resumo executivo e método

A análise foi realizada **somente em leitura**, usando como fonte principal a Solution `SuporteApp_1_0_0_1.zip` e o aplicativo Canvas empacotado nela. Nenhum componente foi alterado, publicado, excluído ou recriado. O escopo analisado corresponde ao solicitado no material fornecido. fileciteturn0file0

O diagnóstico encontrou **quatro causas de alta confiança que explicam diretamente os sintomas relatados**:

| Severidade | Achado | Relação com o sintoma |
|---|---|---|
| **CRÍTICO** | O refresh disparado por `TimerBuscarTickets` recria `varTickets` **sem o campo `ID`** | Depois de certas ações administrativas, `ThisItem.ID` fica ausente; a consulta de anexos usa esse ID para localizar a pasta. Um reload manual volta a incluir `ID`, fazendo o anexo “voltar a aparecer”. |
| **CRÍTICO** | O Power Fx de anexos converte explicitamente erros contendo `502` ou `noresponse` em `"[]"` | Uma falha de rede/flow é apresentada ao usuário como **“Este ticket não possui anexos”**. |
| **CRÍTICO** | O upload de anexos não recebe o ID do ticket recém-criado; espera 1 segundo e consulta “o último ticket” | Em concorrência, um anexo pode ser gravado na pasta de **outro ticket**. O erro fica persistente no armazenamento, não apenas na tela. |
| **ALTO / provável causa do 504** | `GET_TicketsGalery` busca até **1.652 itens**, sem filtro de usuário/status e sem limitação explícita de colunas no `Get items` | Toda chamada faz uma leitura ampla do SharePoint, transforma até 1.652 registros e devolve o resultado de forma síncrona ao Power Apps; existem ainda vários caminhos que repetem a mesma chamada. |

Há, portanto, **evidência concreta na Solution de que a instabilidade dos anexos não é apenas uma hipótese de rede ou cache**. Existem defeitos determinísticos de estado e de associação de IDs que podem produzir exatamente o comportamento observado.

Também há forte evidência arquitetural para os 504. O flow da galeria é síncrono; uma Power App que invoca um flow com resposta precisa receber essa resposta em até aproximadamente **120 segundos**, caso contrário ocorre timeout. citeturn4search9 O flow atualmente lê um lote grande e não filtrado do SharePoint em toda execução. A própria Microsoft recomenda aplicar `Filter Query`, `Top Count` adequado e limitar as colunas retornadas, justamente para evitar processamento desnecessário. citeturn5search3turn5search4

Além disso, o Power Apps chama esse mesmo flow por vários caminhos. A orientação atual da Microsoft observa que usar Power Automate apenas para popular coleções adiciona latência de rede e cerca de **0,6 s de custo de inicialização por chamada**, recomendando avaliar outras formas de consulta quando esse padrão é usado intensamente. citeturn5search0turn5search6

**Conclusão principal:** a aplicação não tem hoje um problema único. Há uma combinação de:

1. leitura excessiva e repetida da lista de tickets;
2. formatos diferentes de `varTickets` dependendo do caminho que fez o refresh;
3. tratamento de falha de anexos como ausência legítima de anexos;
4. associação insegura entre ticket e upload de arquivo;
5. ausência de um modelo explícito de estados `loading / success-data / success-empty / error / timeout`;
6. uso de chaves de negócio e consultas “último registro” em operações que deveriam trabalhar com um ID imutável;
7. ausência de correlação e telemetria suficiente para separar falha do Power Apps, flow, conector e SharePoint.

**Legenda usada neste relatório**

**FATO ENCONTRADO NA SOLUTION** significa que a conclusão deriva diretamente das fórmulas Power Fx, JSON dos flows, manifesto ou metadados exportados.

**HIPÓTESE DE RUNTIME** significa que a arquitetura possibilita ou favorece o comportamento, mas a ocorrência concreta deve ser confirmada com histórico de execução, Live Monitor ou logs.

## Inventário e arquitetura encontrada

A Solution é `SuporteApp`, versão `1.0.0.1`, não gerenciada. Ela contém um Canvas App denominado **Suporte TI**, dezoito cloud flows e connection references de SharePoint e Microsoft Teams.

O Canvas App contém sete telas:

| Tela | Função observada |
|---|---|
| `tlBoaVindas` | Entrada e navegação para tickets/dashboard |
| `tlEnviarTicket` | Criação de ticket e upload de anexos |
| `tlChamadoAberto` | Fluxo de ticket/chamado |
| `tlTicketsAdmin` | Galeria administrativa, ações e consulta de anexos |
| `tlTicketsUser` | Galeria de tickets do usuário |
| `tlDashboard` | Dashboard |
| `Screen1` | Tela adicional presente no pacote |

**Evidência:** `CanvasApps/...DocumentUri.msapp/Src/*.pa.yaml`.

O arquivo de propriedades do app indica ainda:

- `errorhandling = true`;
- limite padrão conectado de registros igual a `500`;
- `EnableInstrumentation = false`;
- `appinsightserrortracing = false`;
- `appinstrumentationcorrelationtracing = false`.

**Evidência:** `CanvasApps/...msapp/Properties.json`, propriedades correspondentes.

Ou seja, apesar de error handling moderno estar habilitado, **telemetria/instrumentação de Application Insights e correlação não estão habilitadas no pacote analisado**.

O App Checker empacotado contém **165 achados**, incluindo dois `app-ErrCycleDetected` classificados como `High`, ambos na tela `tlTicketsUser`, em propriedades `X` de controles do popup. São referências circulares entre:

```text
ctTicketSelecionadoFundoUrgenciaUser.X
ctTicketSelecionadoFundoStatusUser.X
```

Isso é um problema real do app, mas não aparece como causa primária dos 504 ou dos anexos.

### Componentes de dados encontrados

Existem fontes de dados diretas no Canvas App para:

- SharePoint `tbHelpDesk`;
- SharePoint `Documentos`;
- Microsoft Teams;
- Office 365 Users;
- Office 365 Groups;
- diversos flows.

A lista de tickets é:

```text
Site:
https://grupoefecombr.sharepoint.com/sites/Tecnologia-Chamados

Lista:
tbHelpDesk

GUID:
e6996caf-56fa-48e8-8912-ad8dde7f3a66
```

A biblioteca usada para anexos é:

```text
Site:
https://grupoefecombr.sharepoint.com/sites/SuporteColaboradores

Biblioteca:
Documentos

GUID:
cc55c2ff-edd3-40c8-93e1-d64c75f73602
```

Nenhuma Environment Variable ou Custom Connector foi encontrada no pacote analisado. Há um PCF `SampleNamespace.IFrameControl`, e o manifesto da Solution registra uma dependência ausente para esse componente, mas ele não participa da cadeia da galeria ou dos anexos identificada nesta auditoria.

### Flows encontrados

| Flow | Papel identificado |
|---|---|
| `GET_TicketsGalery` | Busca em massa dos tickets para as galerias |
| `GET_Anexos` | Obtém arquivos da pasta vinculada ao SharePoint Item ID |
| `POST_RegistrarTicket` | Calcula número do ticket, cria item e retorna SharePoint Item ID |
| `POST_CriarPastaAnexo` | Descobre “último ticket”, cria pasta e arquivo |
| `POST_IniciarTicket` | Localiza pelo número `Ticket` e atualiza |
| `POST_FinalizarTicket` | Localiza pelo número `Ticket` e finaliza |
| `PATCH_PausarTickets` | Localiza ticket e altera estado de pausa |
| `PATCH_ReabrirTicket` | Localiza ticket e reabre |
| `PATCH_MudarDescricao` | Localiza ticket e altera descrição |
| `POST_AtribuirCategoria` | Localiza ticket e atribui categoria |
| `POST_ReclassificarTicket` | Localiza ticket e reclassifica |
| `POST_CancelarTicket` | Localiza ticket e cancela |
| `PATCH_TempoAtendimento` | Atualiza diretamente usando Item ID |
| `TEAMS_EnviarNotiCriado` | Notificação Teams após criação |
| `TEAMS_NotiLogIniciado` | Notificação relacionada a início |
| `TEAMS_NotiLogFinalizado` | Notificação relacionada a finalização |
| `AvisoTicketModificado` | Notificação em mudança de ticket |
| `DELETE_Anexos` | Rotina recorrente relacionada à limpeza de anexos |

A topologia efetivamente encontrada para leitura é:

```mermaid
flowchart TD
    A[Power Apps Suporte TI] --> B[App.OnStart]
    A --> C[tlBoaVindas botão Tickets]
    A --> D[tlTicketsUser.OnVisible]
    A --> E[Reload manual]
    A --> F[TimerBuscarTickets]
    B --> G[GET_TicketsGalery.Run]
    C --> G
    D --> G
    E --> G
    F --> G
    G --> H[SharePoint tbHelpDesk - Get items]
    H --> I[Select]
    I --> J[Response resultado como string JSON]
    J --> K[ParseJSON + ForAll]
    K --> L[varTickets]
    L --> M[Filter / Sort local]
    M --> N[Galeria]

    N --> O[galTicketsAdmin.OnSelect]
    O --> P[RealTicketID = ThisItem.ID]
    P --> Q[GET_Anexos.Run]
    Q --> R[SharePoint Documentos / Anexos / ID]
    R --> S[Select Nome + Url]
    S --> T[Response string JSON]
    T --> U[ParseJSON]
    U --> V[colAnexos]
    V --> W[glrAnexos]
```

Esse diagrama não é uma arquitetura presumida: corresponde às fórmulas e ações existentes no pacote.

## Ciclo de vida da galeria de tickets

O núcleo do problema de desempenho está em `GET_TicketsGalery`.

### O flow realmente executa

No JSON:

```json
"Get_items": {
  "parameters": {
    "dataset": "https://grupoefecombr.sharepoint.com/sites/Tecnologia-Chamados",
    "table": "e6996caf-56fa-48e8-8912-ad8dde7f3a66",
    "$orderby": "Created desc",
    "$top": 1652
  }
}
```

**Evidência:** `Workflows/GET_TicketsGalery-...json`, ação `Get_items`.

Não existe `Filter Query` nessa ação.

Depois, o flow executa `Select` sobre toda a resposta e extrai 22 propriedades, incluindo:

```text
Descricao
Nome
Setor
Urgencia
Status
Data
Ticket
ResponsavelAtendimento
Iniciado
DataInicio
DataFim
TempoAtendimento
TempoAtendimentoSegundos
Reaberto
ResponsavelReabertura
Categoria
EmailColaborador
Pausado
MotivoCancelamento
DataCancelamento
DataPausado
ID
```

Finalmente:

```json
"resultado": "@{body('Select')}"
```

é devolvido em uma propriedade cujo schema é `string`.

Consequentemente, a cadeia é:

```text
SharePoint Get items
→ até 1.652 registros
→ Select de 22 campos
→ serialização para string
→ transporte para o Canvas App
→ ParseJSON
→ ForAll
→ conversões DateTimeValue/Value
→ varTickets
→ Filter local
→ Sort local
→ Gallery
```

Com o teto configurado, uma execução pode transformar até **36.344 valores de campos** (`1.652 × 22`) antes mesmo de considerar os metadados e demais colunas inicialmente obtidos pelo conector.

A Microsoft documenta que `Get items` pode aplicar filtros no servidor e limitar colunas por view; recuperar todas as colunas quando apenas uma parte é necessária pode ser excessivo. citeturn5search4 Também recomenda explicitamente trabalhar apenas com dados relevantes usando filtro, contagem limitada e seleção de colunas. citeturn5search3

### A filtragem importante acontece tarde demais

Na galeria administrativa:

```powerfx
With(
    {
        base: Filter(
            varTickets,
            varFiltroStatus = "TODOS" ||
            (varFiltroStatus = "Abertos" && Upper(Trim(Status)) = "ON" && Upper(Trim(Pausado)) <> "SIM") ||
            ...
            IsBlank(varFiltroDepartamento) || Trim(Setor) = Trim(varFiltroDepartamento)
        )
    },
    ...
)
```

**Evidência:** `Src/tlTicketsAdmin.pa.yaml:469-503`.

Na galeria do usuário:

```powerfx
SortByColumns(
    Filter(
        varTickets,
        Nome = User().FullName,
        varFiltroStatus = "TODOS" ||
        ...
    ),
    "Data",
    SortOrder.Descending
)
```

**Evidência:** `Src/tlTicketsUser.pa.yaml:473-487`.

Isso traz uma conclusão importante:

> **FATO ENCONTRADO NA SOLUTION:** o usuário comum recebe primeiro o lote compartilhado de até 1.652 tickets e só depois o Power Apps descarta localmente os tickets de outros usuários.

Portanto, **delegação do `Filter` da galeria não é o principal problema aqui**, porque nesse estágio `varTickets` já é uma tabela local. O desperdício aconteceu anteriormente: o flow trouxe dados que o cliente não precisava.

Há também um risco funcional: como o flow devolve apenas os 1.652 registros mais recentes, um ticket antigo de determinado usuário pode não estar nesse conjunto. O `Filter(Nome = User().FullName)` não consegue recuperar um registro que o flow já excluiu pelo corte global.

### Todos os caminhos encontrados que chamam `GET_TicketsGalery`

**App.OnStart**

```powerfx
Set(
    varTickets,
    ForAll(
        ParseJSON(GET_TicketsGalery.Run().resultado),
        ...
    )
)
```

**Evidência:** `Src/App.pa.yaml:35-65`.

**Botão Tickets em `tlBoaVindas`**

```powerfx
If(
    isAdmin,
    Navigate(tlTicketsAdmin, ScreenTransition.Fade),
    Navigate(tlTicketsUser, ScreenTransition.Fade)
);

...

Set(
    varTickets,
    ForAll(
        ParseJSON(GET_TicketsGalery.Run().resultado),
        ...
    )
)
```

**Evidência:** `Src/tlBoaVindas.pa.yaml:279-323`.

**`tlTicketsUser.OnVisible`**

```powerfx
Set(
    varTickets,
    ForAll(
        ParseJSON(GET_TicketsGalery.Run().resultado),
        ...
    )
)
```

**Evidência:** `Src/tlTicketsUser.pa.yaml:15-48`.

**Reload manual de usuário**

Existe outra chamada no ícone de atualização em `tlTicketsUser`, aproximadamente em `Src/tlTicketsUser.pa.yaml:300-335`.

**Reload manual de administrador**

```powerfx
Set(
    varTickets,
    ForAll(
        ParseJSON(GET_TicketsGalery.Run().resultado),
        ...
        ID: Value(ThisRecord.ID)
    )
)
```

**Evidência:** `Src/tlTicketsAdmin.pa.yaml:389-420`.

**Após alteração de tempo**

Há recarga direta em `Src/tlTicketsAdmin.pa.yaml:2202-2233`.

**Timer administrativo**

```powerfx
TimerBuscarTickets:
    Duration: =2000

    OnTimerEnd:
        Set(
            varTickets,
            ForAll(
                ParseJSON(GET_TicketsGalery.Run().resultado),
                ...
            )
        )

    Start: =varAguardar
```

**Evidência:** `Src/tlTicketsAdmin.pa.yaml:2853-2913`.

Várias operações administrativas executam:

```powerfx
Set(varAguardar, false);
Set(varAguardar, true);
```

o que arma esse timer e provoca um novo download completo aproximadamente dois segundos depois.

### Quantas chamadas podem ocorrer

Em um fluxo normal de usuário não administrador:

```text
App inicia
→ App.OnStart: GET

Usuário toca “Meus tickets”
→ tlBoaVindas.OnSelect: GET

Navegação para tlTicketsUser
→ tlTicketsUser.OnVisible: GET
```

Portanto, há **até três caminhos de leitura integral** no trajeto entre abrir o app e chegar à galeria do usuário.

A ordem exata e se duas dessas chamadas realmente se sobrepõem é uma questão de runtime:

> **Não é possível determinar isso apenas pela Solution.**

Mas o fato de existirem os três pontos de chamada é inequívoco.

Para o administrador, uma ação de iniciar, finalizar, pausar, reabrir, reclassificar ou atribuir categoria pode ainda ativar `varAguardar`, levando a um novo `GET_TicketsGalery` após dois segundos.

Uma atualização manual feita nesse intervalo adiciona outro caminho possível.

A Microsoft alerta que chamadas repetidas de Power Automate para popular dados do app adicionam overhead de inicialização e rede e que o uso excessivo desse padrão pode degradar significativamente a experiência. citeturn5search0turn5search6

### Defeito de schema de `varTickets`

Não existe uma função centralizada que construa `varTickets`. A mesma transformação foi copiada para vários lugares, e as cópias **não produzem o mesmo schema**.

No carregamento inicial:

```powerfx
DataPausado: DateTimeValue(ThisRecord.DataPausado),
ID: Value(ThisRecord.ID)
```

**Evidência:** `Src/App.pa.yaml:60-62`.

No reload manual de admin:

```powerfx
DataPausado: DateTimeValue(ThisRecord.DataPausado),
ID: Value(ThisRecord.ID)
```

**Evidência:** `Src/tlTicketsAdmin.pa.yaml:415-417`.

Mas no timer:

```powerfx
EmailColaborador: ThisRecord.EmailColaborador,
DataCancelameneto: DateTimeValue(ThisRecord.DataCancelamento),
DataPausado: DateTimeValue(ThisRecord.DataPausado)
```

e a record termina aí.

**Não há `ID`.**

**Evidência:** `Src/tlTicketsAdmin.pa.yaml:2895-2899`.

Esse é um dos defeitos mais relevantes de toda a Solution.

O timer substitui `varTickets` inteira:

```powerfx
Set(varTickets, ForAll(...))
```

Logo, depois desse refresh, a galeria administrativa trabalha com registros sem `ID`.

Essa diferença de schema é posteriormente fatal para a consulta de anexos, porque o `OnSelect` depende justamente de:

```powerfx
RealTicketID = Value(ThisItem.ID)
```

Além disso, o `OnVisible` e reload manual da tela de usuário também usam uma versão que não contém `ID` nem `DataPausado`, demonstrando que `varTickets` não tem um contrato de dados único.

## Ciclo de vida dos anexos e causa da inconsistência

A inconsistência de anexos tem **duas causas fortes e independentes** encontradas na Solution: uma na leitura e outra na gravação.

### Caminho real de leitura

Ao selecionar um ticket na galeria administrativa:

```powerfx
Set(
    esteTicket,
    Value(ThisItem.Ticket)
);

Set(
    RealTicketID,
    Value(ThisItem.ID)
);
```

**Evidência:** `Src/tlTicketsAdmin.pa.yaml:504-516`.

É importante distinguir os dois identificadores:

- `esteTicket` = número de negócio da coluna `Ticket`;
- `RealTicketID` = `ID` real do item SharePoint.

A consulta de anexo usa corretamente, conceitualmente, o **SharePoint Item ID**:

```powerfx
'PowerAppV2->Getfiles(propertiesonly),Select,RespondtoaPower...'.Run(
    Text(RealTicketID)
)
```

**Evidência:** `Src/tlTicketsAdmin.pa.yaml:540-545`.

O flow `GET_Anexos` define seu parâmetro como:

```json
"number": {
  "title": "ID",
  "type": "number"
}
```

e consulta:

```text
/Documentos Compartilhados/Arquivos_Helpdesk/Anexos/<ID>
```

por meio de:

```json
"folderPath":
"@concat('/Documentos Compartilhados/Arquivos_Helpdesk/Anexos/',
         string(triggerBody()?['number']))"
```

**Evidência:** `Workflows/GET_Anexos-...json`, trigger e ação `Get_files_(properties_only)`.

Ele devolve:

```json
{
  "Nome": "...",
  "Url": "..."
}
```

como uma string JSON.

A sequência completa é:

```mermaid
flowchart TD
    A[Seleciona ticket] --> B[ThisItem.ID]
    B --> C[RealTicketID]
    C --> D[GET_Anexos.Run]
    D --> E[Get files properties only]
    E --> F[Pasta /Anexos/RealTicketID]
    F --> G[Select Nome + Url]
    G --> H[Resposta arquivos como string]
    H --> I[ParseJSON]
    I --> J[colAnexos]
    J --> K[glrAnexos]
```

### Problema crítico: o timer elimina exatamente o ID de que anexos precisam

Considere o ciclo após uma operação administrativa:

```text
Ticket possui ID = 473
↓
Administrador inicia/finaliza/pausa etc.
↓
Set(varAguardar,false)
Set(varAguardar,true)
↓
TimerBuscarTickets termina após 2 s
↓
Set(varTickets, ForAll(...))
↓
nova estrutura NÃO inclui ID
↓
usuário seleciona ticket
↓
Value(ThisItem.ID)
↓
ID ausente / blank
↓
GET_Anexos recebe um identificador inválido ou ausente
```

Então o administrador clica manualmente em reload:

```text
Reload manual
↓
GET_TicketsGalery
↓
mapeamento inclui ID
↓
ThisItem.ID volta a existir
↓
mesmo ticket selecionado novamente
↓
GET_Anexos recebe o ID correto
↓
anexo reaparece
```

Isso coincide de maneira extraordinariamente precisa com o sintoma fornecido:

> “depois de atualizar/recarregar a galeria, o mesmo ticket pode voltar a mostrar corretamente os anexos.”

**Classificação: CRÍTICO.**

Essa não é apenas uma hipótese genérica de cache.

> **FATO ENCONTRADO NA SOLUTION:** há caminhos de atualização que produzem `varTickets` com `ID` e um caminho automatizado importante que produz `varTickets` sem `ID`.

### Problema crítico: erro é deliberadamente transformado em “nenhum anexo”

O código atual contém:

```powerfx
IfError(
    Text(
        'PowerAppV2->Getfiles(propertiesonly),Select,RespondtoaPower...'.Run(
            Text(RealTicketID)
        ).arquivos
    ),

    If(
        "502" in Coalesce(FirstError.Message, "") ||
        "noresponse" in Lower(Coalesce(FirstError.Message, "")),

        "[]",

        Error(FirstError)
    )
)
```

**Evidência:** `Src/tlTicketsAdmin.pa.yaml:537-564`.

Ou seja:

```text
erro 502
      ↓
"[]"

erro cuja mensagem contém noresponse
      ↓
"[]"
```

Imediatamente depois:

```powerfx
If(
    IsBlank(respostaArquivos) ||
    respostaNormalizada = "" ||
    respostaNormalizada = "[]" ||
    respostaNormalizada = "false" ||
    respostaNormalizada = "null",

    Clear(colAnexos);
    Notify(
        "Este ticket não possui anexos.",
        NotificationType.Warning,
        5000
    ),
    ...
)
```

**Evidência:** `Src/tlTicketsAdmin.pa.yaml:580-592`.

Portanto:

```text
502 / noresponse
→ convertido em []
→ [] interpretado como consulta válida sem resultados
→ usuário recebe “Este ticket não possui anexos”
```

Isso é **exatamente** o anti-padrão que a solicitação pediu para verificar.

A plataforma disponibiliza `FirstError.Details.HttpStatusCode` e `FirstError.Details.HttpResponse` especificamente para erros de rede, permitindo que o app diferencie o status HTTP real sem precisar procurar `"502"` dentro da string da mensagem. citeturn5search2

**Classificação: CRÍTICO.**

### Estados de anexos existentes hoje

| Estado lógico | Representação atual |
|---|---|
| `CARREGANDO` | `varCarregandoAnexos = true` |
| `SUCESSO COM DADOS` | `colAnexos` preenchida |
| `SUCESSO SEM DADOS` | `colAnexos` vazia + `Notify` |
| `ERRO` | `colAnexos` limpa + `Notify` de erro |
| `TIMEOUT` | **Não existe estado próprio** |
| `502 / noresponse` | **erroneamente convertido em sucesso vazio** |

Há outro problema: `varCarregandoAnexos` é definido:

```powerfx
Set(varCarregandoAnexos, true);
...
Set(varCarregandoAnexos, false);
```

mas não foi encontrada, nas fórmulas do pacote analisado, uma interface significativa consumindo esse estado para diferenciar visualmente loading de vazio.

Assim, mesmo a variável de loading existente não constitui um state machine completo.

### `Clear(colAnexos)` agrava a ambiguidade

Antes da consulta:

```powerfx
Set(varCarregandoAnexos, true);
Clear(colAnexos);
```

Em erro:

```powerfx
Clear(colAnexos);
Notify("Não foi possível carregar...");
```

Em resultado vazio:

```powerfx
Clear(colAnexos);
Notify("Este ticket não possui anexos.");
```

Logo a mesma condição estrutural:

```text
CountRows(colAnexos) = 0
```

pode significar:

```text
ainda está carregando
ou
consulta teve sucesso e não há arquivos
ou
consulta falhou
ou
consulta recebeu ID inválido
ou
502/noresponse foi mascarado
```

Isso torna a coleção incapaz de funcionar como fonte de verdade para estado.

### Problema crítico adicional: o anexo pode ser gravado no ticket errado

A criação de ticket faz:

```powerfx
Set(
    varidchamado,
    'POST_RegistrarTicket'.Run(...)
);

ForAll(
    dataAnexos.Attachments,
    POST_CriarPastaAnexo.Run(
        {
            file: {
                contentBytes: Value,
                name: Name
            }
        }
    )
);

Set(
    varItemID,
    Value(varidchamado.itemid)
);
```

**Evidência:** `Src/tlEnviarTicket.pa.yaml:769`.

Observe a ordem.

`POST_RegistrarTicket` já devolve o ID correto:

```json
"itemid": "@outputs('Create_item')?['body/ID']"
```

**Evidência:** `POST_RegistrarTicket`, ação `Respond_to_a_Power_App_or_flow`.

Mas esse ID **não é passado** para `POST_CriarPastaAnexo`.

O trigger de `POST_CriarPastaAnexo` recebe apenas:

```json
"file": {
  "contentBytes": "...",
  "name": "..."
}
```

Dentro do flow há deliberadamente:

```json
"Delay": {
  "interval": {
    "count": 1,
    "unit": "Second"
  }
}
```

Depois:

```json
"Get_items": {
  "parameters": {
    "$orderby": "Ticket desc",
    "$top": 1
  }
}
```

Depois:

```json
"Set_variable": {
  "name": "TicketID",
  "value": "@items('For_each')?['ID']"
}
```

e só então:

```text
Create_new_folder
Arquivos_Helpdesk/Anexos/<TicketID>

Create_file
/Documentos Compartilhados/Arquivos_Helpdesk/Anexos/<TicketID>
```

Isto é arquiteturalmente inseguro.

Exemplo concreto permitido pelo código:

```text
10:00:00.000 Usuário A cria Ticket 500 → SharePoint ID 900
10:00:00.100 POST_CriarPastaAnexo(A) inicia Delay de 1 s

10:00:00.500 Usuário B cria Ticket 501 → SharePoint ID 901

10:00:01.100 flow do usuário A executa:
               Get items
               order by Ticket desc
               top 1

Resultado:
Ticket 501 / ID 901

Anexo de A
→ pasta /Anexos/901
→ associado ao ticket de B
```

O usuário A posteriormente abre seu ticket:

```text
GET_Anexos(900)
→ pasta /Anexos/900
→ vazia ou inexistente
```

e vê “sem anexos”, embora tenha anexado um arquivo.

**Classificação: CRÍTICO.**

Esse risco é ainda maior quando há vários arquivos, porque:

```powerfx
ForAll(dataAnexos.Attachments, POST_CriarPastaAnexo.Run(...))
```

cria uma invocação separada por anexo. Cada flow faz sua própria descoberta do “último ticket”.

Esse é um padrão do tipo N chamadas para N arquivos e há uma janela de corrida em cada chamada.

### Outra condição de corrida: geração do número de Ticket

`POST_RegistrarTicket` também usa:

```json
"$orderby": "Ticket desc",
"$top": 1
```

seguido de:

```text
novo Ticket = maior Ticket atual + 1
```

Isso não constitui uma alocação atômica.

Duas execuções simultâneas podem, em princípio:

```text
Flow A lê 500
Flow B lê 500
Flow A calcula 501
Flow B calcula 501
```

> **HIPÓTESE DE RUNTIME de alta relevância:** se a coluna `Ticket` não tiver uma restrição de unicidade ou outro mecanismo externo, dois itens podem receber o mesmo número de negócio.

**Não é possível determinar isso apenas pela Solution.**

É necessário verificar a configuração real da coluna SharePoint e os dados existentes.

Esse risco importa porque vários flows posteriores procuram o registro assim:

```text
Get items
Filter Query: Ticket eq <número>
→ Apply to each
→ Update item
```

Se `Ticket` não for único, uma operação destinada a um ticket pode atualizar mais de um item.

## Problemas encontrados, gargalos e investigação do 504

A seguir está a matriz de causa raiz, com fatos separados de hipóteses.

| Severidade | Local | Evidência | Causa / consequência |
|---|---|---|---|
| **CRÍTICO** | `TimerBuscarTickets.OnTimerEnd` | `varTickets` é recriada sem `ID` | Após refresh automático, anexos perdem a chave usada em `GET_Anexos`. |
| **CRÍTICO** | `galTicketsAdmin.OnSelect` | `502` e `noresponse` viram `"[]"` | Falha operacional é apresentada como “não possui anexos”. |
| **CRÍTICO** | `POST_CriarPastaAnexo` | Delay 1 s + “Get latest ticket” | Arquivo pode ser associado ao ticket errado em concorrência. |
| **ALTO** | `GET_TicketsGalery` | `$top = 1652`, nenhum `$filter` | Grande leitura síncrona em toda atualização. |
| **ALTO** | Power Fx | GET em OnStart, botão, OnVisible, reload, timer e pós-ação | Repetição desnecessária e possibilidade de sobreposição. |
| **ALTO** | `POST_RegistrarTicket` | `max(Ticket)+1` feito como read-then-write | Race condition na geração de número de negócio. |
| **ALTO** | Mutation flows | `Get items by Ticket → Apply to each → Update` | Depende de unicidade de `Ticket` e adiciona roundtrip desnecessário. |
| **ALTO** | Estado de anexos | Apenas bool loading + coleção | Não há estados independentes para empty/error/timeout. |
| **MÉDIO** | `GET_Anexos` | Trigger espera `number`; app envia `Text(RealTicketID)` | Inconsistência de contrato/tipagem; deve ser eliminada. |
| **MÉDIO** | `GET_Anexos` | `runtimeSource = invoker` | Permissão/conexão do chamador pode influenciar execução. |
| **MÉDIO** | respostas GET | Array transformado em string e depois `ParseJSON` | Serialização e parsing adicionais; contrato fraco. |
| **MÉDIO** | App Checker | dois ciclos de binding `High` | Pode gerar comportamento/layout instável em `tlTicketsUser`. |
| **BAIXO** | Parser anexos | Power Fx tenta ler `Tamanho`, flow só devolve Nome/Url | Campo sempre depende de fallback `0`; contrato desalinhado. |

### Investigação específica do HTTP 504

A ordem de probabilidade, considerando **esta arquitetura específica**, é:

**Probabilidade muito alta — `GET_TicketsGalery` ultrapassa ocasionalmente a janela síncrona.**

O flow precisa executar:

```text
Power Apps
↓
Power Automate startup
↓
SharePoint Get Items até 1.652
↓
Select 22 campos
↓
serialização
↓
Response
↓
retorno ao cliente
```

Uma Power App/flow pai precisa receber a resposta síncrona dentro da janela de aproximadamente 120 segundos. citeturn4search9

O `Get items` não está filtrado por:

```text
usuário
status
departamento
ticket
janela temporal
```

e não há `Limit columns by view` serializado.

A documentação da Microsoft recomenda justamente limitar dados o mais cedo possível no flow. citeturn5search3turn5search4

Portanto, a hipótese de maior probabilidade é:

```text
SharePoint Get Items ocasionalmente lento
+
volume grande
+
transformação
+
serialização
+
resposta síncrona
=
tempo total ultrapassa limite
=
504
```

**Probabilidade alta — repetição de chamadas aumenta pressão e latência percebida.**

Existem vários pontos `.Run()` para o mesmo GET.

No caminho do usuário:

```text
OnStart
+ botão de navegação
+ OnVisible
```

podem provocar cargas repetidas da mesma lista.

A Microsoft mostra que chamadas redundantes de rede e excesso de requests podem resultar tanto em degradação quanto em throttling; o Live Monitor é justamente recomendado para localizar chamadas repetidas e respostas HTTP. citeturn6search0turn6search5

Não há evidência na Solution de que o SharePoint esteja efetivamente devolvendo `429`, portanto:

> **“Throttling está acontecendo” seria uma afirmação não comprovada.**

A afirmação correta é:

> **HIPÓTESE DE RUNTIME:** os caminhos duplicados tornam throttling ou aumento de latência mais plausíveis e devem ser medidos.

**Probabilidade média — tamanho real da lista e índices SharePoint.**

`GET_TicketsGalery` ordena por:

```text
Created desc
```

mas não há no pacote evidência da quantidade total de registros, índices ou desenho da lista no ambiente.

Para listas grandes, características da consulta, limitação de itens e colunas são relevantes ao custo de `Get items`. citeturn5search4

> **Não é possível determinar isso apenas pela Solution.**

São necessários:

- número total de itens da lista;
- índices SharePoint;
- duração real da ação `Get_items`;
- payload em bytes;
- histórico de paginação;
- eventuais `429`, `502`, `503` ou `504`.

**Probabilidade média/baixa — indisponibilidade/transiente do conector ou SharePoint.**

O GET da galeria não contém chamadas HTTP customizadas nem gateway on-premises no caminho identificado. Ele usa o conector cloud de SharePoint.

Por isso, “gateway físico/on-premises lento” não aparece como hipótese suportada pela Solution.

Falhas transitórias do conector ou serviço continuam possíveis, mas requerem runtime.

### Onde provavelmente está o maior tempo

Pela estrutura estática, a ordem mais provável do custo é:

```text
1. SharePoint Get_items de até 1.652 itens
2. transporte/resposta do conjunto
3. Select de até 1.652 registros
4. ParseJSON + ForAll no dispositivo
5. conversões DateTimeValue/Value
6. Filter/Sort local
```

Não há `Apply to each`, `Do Until` ou uma cadeia complexa dentro de `GET_TicketsGalery`. Portanto, neste flow específico, **o problema não parece ser um loop explícito do Power Automate**.

O flow é simples, mas sua única consulta é ampla demais.

### ForAll, N+1, Refresh, Concurrent e delegação

Na área de tickets:

- `ForAll(ParseJSON(...))` é executado para todo o conjunto a cada recarga;
- filtros da galeria trabalham localmente sobre `varTickets`;
- não foi encontrado `Concurrent()` no caminho;
- não foi encontrado `Refresh()` como causa da galeria;
- não existe N+1 na **leitura da galeria**: ela faz um GET amplo único;
- existe um padrão N-por-anexo no **upload**, porque `ForAll` dispara um flow por arquivo;
- o maior problema de delegação foi “contornado” de forma ruim: os dados são trazidos em massa para o cliente e filtrados localmente.

A Microsoft recomenda evitar a carga indiscriminada em coleções/tabelas locais e fazer consultas de dados de maneira mais seletiva. citeturn5search0

## Tratamento de erros, concorrência e observabilidade

### Modelo de erro atual

A leitura dos tickets não apresenta um envelope de resposta como:

```json
{
  "success": true,
  "status": "success",
  "httpStatus": 200,
  "data": [],
  "errorCode": null,
  "message": null,
  "correlationId": "..."
}
```

Ela simplesmente devolve:

```json
{
  "resultado": "<string JSON>"
}
```

e a resposta existe apenas após `Select = Succeeded`.

Da mesma forma, `GET_Anexos` responde apenas se:

```text
Get_files = Succeeded
↓
Select = Succeeded
↓
Response 200
```

Não foi encontrado no flow um `Scope Catch` ou uma `Response` configurada para `Failed` / `TimedOut`.

Assim, os contratos atuais não informam ao Canvas App:

```text
consulta válida vazia
versus
falha do SharePoint
versus
timeout
versus
problema de autenticação
```

### Estado correto que deveria existir

Sem implementar ainda, o contrato desejável seria conceitualmente:

```text
Idle
   ↓
Loading
   ├─→ SuccessWithData
   ├─→ SuccessEmpty
   ├─→ Error
   └─→ Timeout
```

Nunca:

```text
Error ─→ SuccessEmpty
```

O Power Fx já oferece detalhes estruturados de erros de rede, incluindo `HttpStatusCode` e `HttpResponse`; eles são mais apropriados para esse diagnóstico do que parsing textual de `FirstError.Message`. citeturn5search2

### Race condition na seleção A → B

O cenário solicitado:

```text
seleciona A → request A
seleciona B → request B
B responde
A responde depois
```

não tem um mecanismo explícito de geração/correlação na fórmula atual.

Todas as respostas escrevem na mesma:

```text
colAnexos
```

e não existe validação do tipo:

```powerfx
If(
    requestTicketId = galTicketsAdmin.Selected.ID &&
    requestId = varCurrentAttachmentRequestId,
    ClearCollect(...)
)
```

Portanto:

> **FATO:** não existe proteção explícita contra resposta obsoleta.

> **HIPÓTESE DE RUNTIME:** se duas execuções do evento puderem permanecer simultaneamente em voo, uma resposta antiga pode sobrescrever a coleção de uma seleção mais nova.

Há uma mitigação parcial: `galTicketsAdmin.DisplayMode` passa a `View` quando `status_popup` é verdadeiro:

```powerfx
If(status_popup, DisplayMode.View, DisplayMode.Edit)
```

Então não é correto afirmar, apenas pela Solution, que o usuário necessariamente consegue disparar A e B em sucessão enquanto a primeira chamada ainda está pendente.

> **Não é possível determinar isso apenas pela Solution.**

A ocorrência real precisa ser reproduzida no Live Monitor.

### Concorrência mais grave: upload

Ao contrário do cenário A/B acima, a condição de corrida do upload não depende de especulação sobre responsividade da UI.

O design:

```text
cria item
↓
não passa itemid ao flow de arquivo
↓
Delay 1 segundo
↓
consulta qual é o ticket mais recente
```

é inerentemente sujeito a concorrência entre usuários.

Essa deve ser tratada como um defeito arquitetural comprovado.

### Conexão de anexos usa `invoker`

`GET_Anexos` possui:

```json
"runtimeSource": "invoker"
```

enquanto `GET_TicketsGalery` usa:

```json
"runtimeSource": "embedded"
```

Isso significa que os dois caminhos não têm exatamente a mesma estratégia de conexão.

No flow de anexos, a autenticação do `Get files` deriva do contexto/conexão enviada pelo invocador.

Consequentemente:

> **HIPÓTESE DE RUNTIME:** diferenças de conexão/permissão por usuário podem produzir erros de anexos para alguns chamadores.

No entanto, permissão não explica sozinha a alternância após reload tão bem quanto o defeito de `ID` encontrado, por isso essa hipótese é secundária.

### Telemetria recomendada

O diagnóstico futuro deveria adotar um `requestId`/`correlationId` por operação lógica:

```text
GUID
↓
Power Apps
↓
Flow
↓
ações internas
↓
resposta
↓
log final
```

Registrar, no mínimo:

| Campo | Exemplo |
|---|---|
| timestampStart | `2026-10-07T...` |
| timestampEnd | ... |
| durationMs | ... |
| user | email/ID adequado à política de privacidade |
| operation | `GetTicketGallery` |
| screen | `tlTicketsAdmin` |
| ticketBusinessNumber | 501 |
| sharePointItemId | 901 |
| flowName | `GET_Anexos` |
| appRequestId | GUID |
| flowRunId | run identifier |
| success | true/false |
| semanticStatus | data / empty / error / timeout |
| httpStatus | 200/429/502/504/... |
| connector | SharePoint |
| action | `Get_items` / `Get_files` |
| errorCode | ... |
| errorMessage | sanitizada |
| recordCount | quantidade retornada |

Para investigação sem modificar a aplicação nesta etapa, **Live Monitor é a principal evidência que falta**. Ele registra atividade de rede, status HTTP, duração, erros, operações de dados e avaliações relevantes durante uma sessão publicada. citeturn6search0turn6search4 A Microsoft também recomenda combinar Live Monitor com `Trace` para correlacionar chamadas de rede com contexto de negócio como usuário, tela, IDs e tempos. citeturn6search5

Para instrumentação persistente posterior, Application Insights é apropriado: Power Apps pode enviar eventos customizados por `Trace`, e o tracing de correlação pode registrar dependências de rede com duração e status. citeturn4search0turn4search4

Isso é especialmente relevante porque o pacote atual informa:

```text
EnableInstrumentation = false
appinsightserrortracing = false
appinstrumentationcorrelationtracing = false
```

### Evidências adicionais necessárias

Para fechar as hipóteses restantes, é necessário obter, em modo somente leitura:

**Histórico de execução de `GET_TicketsGalery`**, principalmente execuções que retornaram 504, contendo duração de:

```text
trigger
Get_items
Select
Respond_to_a_Power_App_or_flow
```

**Histórico de `GET_Anexos`**, separando execuções com:

```text
ID válido
ID blank/zero
404
403
429
502
504
```

**Power Apps Live Monitor** durante:

```text
abrir app
→ entrar em Tickets
→ repetir o sintoma
→ atualizar manualmente
→ selecionar mesmo ticket novamente
```

**Configuração real do SharePoint**, incluindo:

```text
quantidade total de tickets
índices
unicidade da coluna Ticket
quantidade de arquivos por pasta
permissões
existência das pastas
```

**Inventário físico de anexos**, comparando:

```text
tbHelpDesk.ID
versus
pasta /Anexos/<ID>
```

Isso provavelmente revelará se já existem arquivos gravados sob IDs errados devido ao design de `POST_CriarPastaAnexo`.

## Priorização e plano de correção

Nenhuma das mudanças abaixo foi executada. Elas constituem apenas a proposta para uma segunda etapa.

### Quick Wins

O primeiro grupo é pequeno e tem benefício desproporcional.

**Padronizar imediatamente o schema de `varTickets`.**

Todo caminho que constrói `varTickets` deve produzir exatamente os mesmos campos. Em particular, `TimerBuscarTickets` deve preservar:

```text
ID
DataPausado
e todos os demais campos necessários
```

O ideal não é corrigir cada cópia indefinidamente; é remover as transformações duplicadas e centralizar o carregamento.

**Parar de transformar erro em vazio.**

Este bloco:

```powerfx
If(
    "502" in ... ||
    "noresponse" in ...,
    "[]",
    Error(FirstError)
)
```

deve desaparecer como semântica.

Um 502 deve ser:

```text
Error
```

não:

```text
SuccessEmpty
```

O código deve usar os dados estruturados de `FirstError.Details`, disponíveis para erros de rede. citeturn5search2

**Eliminar chamadas duplicadas de `GET_TicketsGalery`.**

Deve haver uma única função/processo lógico de carga, com política clara:

```text
load on entry?
load on explicit refresh?
load after mutation?
```

e não uma cópia em:

```text
OnStart
+ botão
+ OnVisible
+ timer
+ reload
+ outros botões
```

**Exibir loading de verdade.**

`varCarregandoAnexos` já existe, mas deve governar a UI ou ser substituído por um estado semântico.

### Correções necessárias

A correção mais urgente do upload é:

```text
POST_RegistrarTicket
↓
retorna itemid
↓
Power Apps passa itemid diretamente a POST_CriarPastaAnexo
↓
POST_CriarPastaAnexo grava em /Anexos/<itemid>
```

O fluxo nunca deveria executar:

```text
Delay
→ Get latest ticket
```

para descobrir a identidade do objeto que acabou de ser criado.

Conceitualmente:

```powerfx
Set(
    varidchamado,
    POST_RegistrarTicket.Run(...)
);

Set(
    varItemID,
    Value(varidchamado.itemid)
);

ForAll(
    dataAnexos.Attachments,
    POST_CriarPastaAnexo.Run(
        varItemID,
        { file: ... }
    )
)
```

Isso é apenas ilustração da direção correta, não uma mudança aplicada.

**A geração do número de ticket também precisa tornar-se atômica ou deixar de ser usada como identidade técnica.**

A aplicação já possui o SharePoint `ID`, que é uma chave imutável e apropriada para operações técnicas.

Hoje muitos flows fazem:

```text
Ticket number
→ Get items Filter Ticket eq X
→ Apply to each
→ Update
```

Uma arquitetura mais robusta usaria:

```text
SharePoint Item ID
→ Update item diretamente
```

O próprio `PATCH_TempoAtendimento` já segue aproximadamente esse padrão, demonstrando que a Solution é capaz de fazê-lo.

### Melhoria do `GET_TicketsGalery`

A otimização recomendada é reduzir dados **antes** de transferi-los.

Para usuário comum:

```text
Filter Query por identidade do usuário
+ eventualmente status
+ apenas colunas usadas
```

Para administrador:

```text
filtros efetivos
+ janela/paginação adequada
+ seleção explícita de colunas
```

A Microsoft recomenda filtragem server-side, limitação de registros e limitação de colunas para ações SharePoint. citeturn5search3turn5search4

Há ainda uma opção arquitetural a avaliar: o Canvas App já contém `tbHelpDesk` como fonte direta. Portanto, pode ser possível eliminar o flow exclusivamente dedicado à leitura da galeria e consultar o SharePoint diretamente usando fórmulas delegáveis.

Isso também está alinhado à orientação da Microsoft de evitar Power Automate apenas para popular coleções quando não há necessidade específica para o flow. citeturn5search0

Entretanto, isso **não deve ser feito automaticamente**, pois é preciso confirmar por que o flow foi introduzido. Se ele existe para manter credenciais/permissões diferentes das do usuário, uma consulta direta pode alterar o modelo de segurança.

### Contrato futuro de flows

Uma resposta de anexos deveria distinguir semanticamente:

```json
{
  "ok": true,
  "status": "data",
  "httpStatus": 200,
  "ticketId": 901,
  "requestId": "...",
  "data": [...]
}
```

de:

```json
{
  "ok": true,
  "status": "empty",
  "httpStatus": 200,
  "ticketId": 901,
  "requestId": "...",
  "data": []
}
```

de:

```json
{
  "ok": false,
  "status": "error",
  "httpStatus": 502,
  "ticketId": 901,
  "requestId": "...",
  "errorCode": "...",
  "message": "..."
}
```

e de:

```json
{
  "ok": false,
  "status": "timeout",
  "httpStatus": 504,
  ...
}
```

Cada flow crítico deveria ter estrutura equivalente a:

```text
Scope TRY
    operações

Scope CATCH
    runAfter Failed / TimedOut

Scope FINALLY / Response
    resposta controlada
```

### Tabela de prioridade

| Prioridade | Problema | Impacto | Esforço | Recomendação |
|---|---|---:|---:|---|
| **P0** | Timer remove `ID` de `varTickets` | Crítico | Baixo | Corrigir imediatamente e padronizar schema |
| **P0** | 502/noresponse tratados como `[]` | Crítico | Baixo | Preservar erro e criar estado `Error` |
| **P0** | Upload descobre “último ticket” após Delay | Crítico | Médio | Passar `itemid` explicitamente |
| **P0** | Falta de correlação/log para erros intermitentes | Alto | Médio | Instrumentar request ID + Monitor/App Insights |
| **P1** | GET da galeria traz até 1.652 itens sem filtro | Alto | Médio | Filtrar no servidor e limitar colunas |
| **P1** | Chamadas duplicadas em OnStart/OnSelect/OnVisible/timer | Alto | Médio | Centralizar política de refresh |
| **P1** | `max(Ticket)+1` não atômico | Alto | Médio/Alto | Chave técnica por ID e estratégia segura para número |
| **P1** | Flows atualizam por `Ticket` + Apply to each | Alto | Médio | Passar Item ID e atualizar diretamente |
| **P1** | Estado de anexos não diferencia 5 situações | Alto | Médio | Criar state machine explícita |
| **P2** | Respostas retornam arrays como strings | Médio | Médio | Contrato tipado/estruturado |
| **P2** | GET_Anexos recebe `Text(ID)` embora schema seja number | Médio | Baixo | Alinhar tipos |
| **P2** | Conexões `embedded`/`invoker` heterogêneas | Médio | Médio | Revisar modelo de identidade/permissão |
| **P2** | Binding cycles do App Checker | Médio | Baixo | Eliminar referências circulares |
| **P3** | `Tamanho` lido mas não retornado pelo flow | Baixo | Baixo | Alinhar schema |

### Sequência segura de implementação

**Etapa inicial — preservar evidência antes de mudar comportamento**

Capturar:

```text
histórico de flows com 504
histórico de GET_Anexos com falha
Live Monitor de uma reprodução
amostra de pastas /Anexos/<ID>
contagem real da lista
configuração de unicidade/índices
```

Live Monitor permite observar chamadas, HTTP status e duração sem alterar a lógica da aplicação, sendo apropriado para fechar as lacunas de runtime. citeturn6search0turn6search4

**Etapa seguinte — corrigir corrupção de estado**

Padronizar `varTickets` para que todos os refreshes preservem `ID`, especialmente `TimerBuscarTickets`.

Esse é o primeiro hotfix funcional porque pode corrigir diretamente o caso:

```text
ação administrativa
→ refresh automático
→ anexos desaparecem
→ reload manual
→ anexos voltam
```

**Etapa seguinte — separar erro de ausência de anexo**

Remover o mapeamento:

```text
502/noresponse → []
```

e implementar:

```text
Loading
SuccessWithData
SuccessEmpty
Error
Timeout
```

O usuário deve ver:

```text
“Este ticket não possui anexos.”
```

somente após uma consulta **bem-sucedida** que retornou zero itens.

**Etapa seguinte — corrigir associação no upload**

Alterar `POST_CriarPastaAnexo` para receber explicitamente o `itemid` retornado por `POST_RegistrarTicket`.

Remover da lógica de associação:

```text
Delay de 1 s
Get items top 1
order by Ticket desc
```

Essa etapa elimina uma race condition de integridade de dados.

**Etapa seguinte — introduzir correlação**

Gerar um `requestId` no app e transportá-lo pelo flow.

Logar:

```text
requestId
ticket ID
operação
início
fim
duração
resultado
status HTTP
flow run
```

Para anexos, guardar também o ID capturado no início da requisição e só aplicar a resposta se ela ainda corresponder à seleção atual.

**Etapa seguinte — reduzir o custo da galeria**

Redesenhar `GET_TicketsGalery` para:

```text
filtrar no SharePoint
limitar colunas
reduzir quantidade de registros
paginar quando necessário
```

e remover chamadas redundantes.

Essa abordagem ataca diretamente o principal candidato estrutural ao 504. citeturn5search3turn5search4

**Etapa seguinte — eliminar dependência da chave de negócio**

Migrar operações administrativas para usar o SharePoint `ID` quando possível:

```text
ID
→ Update item
```

em vez de:

```text
Ticket
→ Get items
→ Apply to each
→ Update item
```

Em paralelo, corrigir a geração concorrente do número `Ticket`.

**Etapa final — refatoração arquitetural e hardening**

Depois de estabilidade e observabilidade:

```text
avaliar consulta direta delegável do Canvas App
versus flow intermediário;
eliminar JSON stringificado desnecessário;
padronizar contratos de todos os flows;
revisar embedded versus invoker;
resolver App Checker High;
introduzir métricas persistentes e alertas.
```

A situação final desejada é:

```mermaid
flowchart LR
    A[Power Apps] --> B[Operação única de carga]
    B --> C[Consulta filtrada]
    C --> D[SharePoint]
    D --> E[Resposta tipada]
    E --> F{Resultado}
    F -->|dados| G[SuccessWithData]
    F -->|zero registros| H[SuccessEmpty]
    F -->|falha| I[Error]
    F -->|timeout| J[Timeout]

    K[Criar ticket] --> L[SharePoint Item ID retornado]
    L --> M[Upload recebe o mesmo ID]
    M --> N[Pasta /Anexos/ID]
```

O diagnóstico, portanto, não aponta apenas “timeout do Power Automate” de forma genérica. Ele identifica uma sequência concreta de falhas: **o GET da galeria é amplo e repetido; os múltiplos refreshes produzem estruturas incompatíveis; o refresh automático elimina o identificador necessário aos anexos; falhas de anexos são deliberadamente mascaradas como vazio; e o upload usa uma consulta ao “ticket mais recente” em vez do ID que a própria criação acabou de retornar.** Esses são os pontos que devem ser corrigidos primeiro, antes de refatorações maiores ou ajustes cosméticos.