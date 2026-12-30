# Conecta EFE — exportação da lista de massagem

## Arquivos desta entrega

- `Modelo_Lista_Massagem.xlsx`: planilha-base a guardar no SharePoint (não editar nem sobrescrever durante a geração).
- `FormatarListaMassagem_OfficeScript.ts`: código para criar um script pela aba **Automatizar** do Excel na Web.
- `Massagem_Exemplo_Impressao.xlsx`: saída ilustrativa com os registros enviados pelo usuário.

O modelo e o exemplo foram criados a partir do CSV e da macro VBA enviados. O layout replica a estrutura em duas tabelas, os títulos, os intervalos, o destaque do almoço e o estilo geral, mas **a equivalência visual pixel a pixel não pode ser verificada porque o arquivo formatado fornecido era CSV e não XLSX**.

## Preparação

1. Guarde `Modelo_Lista_Massagem.xlsx` numa biblioteca de documentos do SharePoint, por exemplo `Documentos Compartilhados/ConectaEFE/Modelos/`.
2. Crie uma pasta de saídas, por exemplo `Documentos Compartilhados/ConectaEFE/ListasMassagem/`.
3. Abra a planilha no Excel para a Web e, em **Automatizar > Novo Script**, cole o conteúdo de `FormatarListaMassagem_OfficeScript.ts`. Salve como `FormatarListaMassagem`.
4. Confirme que a conta de conexão do fluxo tem permissão à lista de agendamentos, à planilha, à pasta de saídas e ao script. O uso de Office Scripts em Power Automate depende das licenças/funcionalidades do tenant.

## Fluxo `PA_GerarListaMassagem` (Power Automate)

| Ordem | Ação | Configuração |
|---|---|---|
| 1 | Power Apps (V2) | Gatilho manual pelo app; nenhum argumento obrigatório |
| 2 | SharePoint — Obter itens | Lista `Massagem`; habilite paginação conforme o tamanho da lista. Se houver períodos históricos, aplique filtro para a sessão escolhida |
| 3 | Operações de dados — Selecionar | Origem: `value` de `Obter itens`. Projete EXATAMENTE três chaves: `Ordem`, `Nome` e `Horas`; selecione as colunas por **conteúdo dinâmico** em vez de presumir os nomes internos |
| 4 | SharePoint — Obter conteúdo do arquivo usando caminho | Leia o `Modelo_Lista_Massagem.xlsx` |
| 5 | SharePoint — Criar arquivo | Crie uma **nova cópia** `.xlsx` na pasta de saídas; corpo = conteúdo do modelo; nome único, por exemplo `Massagem_20261015_153000.xlsx` |
| 6 | Excel Online (Business) — Executar script | Aponte `Arquivo` para a nova cópia; selecione `FormatarListaMassagem`; parâmetro `dadosJson` conforme expressão abaixo |
| 7 | SharePoint — Criar link de compartilhamento | Crie link de **visualização**, com escopo adequado à política interna, para a cópia gerada |
| 8 | Responder a um Power App ou fluxo | Retorne uma saída de texto chamada **`url`** usando o link do passo 7 |

**Parâmetro `dadosJson`** (expressão do Power Automate, se a ação foi renomeada exatamente para `Selecionar_agendamentos`):

```text
string(body('Selecionar_agendamentos'))
```

**Exemplo do JSON enviado ao script:**

```json
[
  {"Ordem": 1, "Nome": "Patricia", "Horas": "07:00"},
  {"Ordem": 2, "Nome": "", "Horas": "07:10"},
  {"Ordem": null, "Nome": "Intervalo", "Horas": "07:50"}
]
```

### OnSelect do botão no Power Apps (localidade pt-BR)

```powerfx
Set(
    varListaMassagem;
    PA_GerarListaMassagem.Run()
);;
If(
    !IsBlank(varListaMassagem.url);
    Launch(varListaMassagem.url);
    Notify("Não foi possível obter o arquivo gerado."; NotificationType.Error)
)
```

`Launch` abre o arquivo salvo no SharePoint. Se preferir testar `Download(varListaMassagem.url)`, saiba que a função `Download` não autentica por conta própria a requisição ao SharePoint; no navegador, a sessão do usuário pode permitir o download, mas em mobile isso costuma não funcionar com arquivos protegidos.

## Observações de qualidade e segurança

- O script ignora a coluna `Horário` (fração decimal de um dia Excel) e usa `Horas` (`HH:mm`), como fazia a macro.
- A separação das tabelas é dinâmica. Para os 47 registros recebidos, a esquerda contém 24 linhas e a direita 23; todas as células são preservadas, inclusive os horários ainda vagos.
- O horário `11:50` com `Nome = Intervalo` é rebatizado `Almoço`.
- O script usa **uma escrita em bloco**, em vez de dezenas de ações `Adicionar linha`.
- A planilha de saída recebe área de impressão de `A1` até a última linha, A4 paisagem e ajuste de uma página. Confira a visualização antes de imprimir, pois drivers e conversores podem gerar diferenças.
- **Não sobrescreva o modelo.** Use uma cópia por execução para evitar alterações simultâneas.
- Valide os campos internos da lista SharePoint pela saída do `Obter itens`. O CSV apresenta os nomes de exibição das colunas, não garante os nomes internos na API.
- Controle o acesso ao fluxo e aos arquivos gerados, idealmente apenas para RH/administradores. Ocultar um botão no Power Apps não substitui permissão.
- O CSV fornecido não inclui data da sessão; se a lista for reutilizada e guardar históricos, acrescente um campo de referência temporal e um filtro correspondente.
- O arquivo XLSX de exemplo foi gerado a partir do CSV, não por execução real do Office Script no tenant. Faça um teste no Excel Online/Power Automate antes de publicar o fluxo em produção.

## Possível PDF automático

Depois de validar a saída XLSX, adicione conversão **PDF** em outro estágio do fluxo, usando um conector compatível, como o **Converter arquivo** do OneDrive for Business. Se os arquivos estiverem no SharePoint, planeje uma cópia temporária no OneDrive para a conversão ou outra ação disponível no ambiente. Retorne ao Power Apps o link do PDF final em vez do XLSX.

## Referências Microsoft

- https://learn.microsoft.com/pt-br/office/dev/scripts/develop/power-automate-integration
- https://learn.microsoft.com/pt-br/office/dev/scripts/develop/power-automate-parameters-returns
- https://learn.microsoft.com/en-us/javascript/api/office-scripts/excelscript/excelscript.pagelayout
- https://learn.microsoft.com/pt-br/power-platform/power-fx/reference/function-download
