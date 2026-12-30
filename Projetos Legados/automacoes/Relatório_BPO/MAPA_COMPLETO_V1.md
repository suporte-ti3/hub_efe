# Mapa estrutural completo — relatorio_fechamento_V1

Arquivo analisado: `relatorio_fechamento_V1(1).xlsx`

## 1. Estrutura geral do workbook

A V1 possui **12 abas, exatamente nesta ordem**:

| # | Aba | Estado |
|---:|---|---|
| 1 | ContasCorrente | Oculta |
| 2 | Recebimentos | Oculta |
| 3 | Capa | Visível |
| 4 | Recebto e Pgto | Visível |
| 5 | Faturamento | Visível |
| 6 | Boletos | Visível |
| 7 | Pagtos Detalhados | Visível |
| 8 | Categorias | Oculta |
| 9 | Pagamentos | Oculta |
| 10 | ClientesResumido | Oculta |
| 11 | mapaPlanoContas | Oculta |
| 12 | PlanoContas | Oculta |

A aba ativa salva no arquivo é **Recebto e Pgto**.

A estratégia correta para fidelidade visual é **copiar a V1 como template e substituir apenas os dados**. Não se deve reconstruir o workbook com `DataFrame.to_excel()`.

---

## 2. Tabelas Excel reais da V1

### ContasCorrente
- Aba: `ContasCorrente`
- Nome do ListObject: `ContasCorrente`
- Faixa atual do template: `A1:I7`
- Estilo: `TableStyleMedium7`
- Colunas exatas:
  1. nCodCC
  2. saldo_inicial
  3. tipo
  4. tipo_conta_corrente
  5. nao_fluxo
  6. nao_resumo
  7. inativo
  8. descricao
  9. Atualizado em 

### Recebimentos
- Aba: `Recebimentos`
- Nome: `Recebimentos`
- Faixa atual: `A1:AJ86`
- Estilo: `TableStyleMedium7`
- 36 colunas exatas:
  `nCodTitulo`, `nCodCliente`, `cCodCategPrincipal`, `cCodProjeto`, `nCodCC`, `cNatureza`, `cNumTitulo`, `nCodOS`, `cNumOS`, `cOrigem`, `cStatus`, `cTipo`, `dDtConcilia`, `dDtCredito`, `dDtEmissao`, `dDtPagamento`, `dDtPrevisao`, `dDtVenc`, `nValorTitulo`, `nDesconto`, `nJuros`, `nMulta`, `nValLiquido`, `nValPago`, `nValAberto`, `cLiquidado`, `cCodCateg`, `nDistrPercentual`, `nDistrValor`, `nValorFixo`, `departamentos`, `Valor`, `cCodCategTotal`, `cCodCategMargem`, `UltimAtualizacao`, `nDiasAtraso`.

### Faturamento
- Aba: `Faturamento`
- Nome: `Faturamento`
- Faixa atual: `A2:F37`
- Estilo: `TableStyleLight14`
- Colunas:
  1. CNPJ/CPF
  2. Razáo Social/Nome
  3. Núm. NF
  4. Situação
  5. Data
  6. Valor NF (R$)
- Somente registros cujo `cNumDocFiscal` seja numérico entram nesta aba; descrições de lançamentos manuais não são tratadas como notas fiscais.
- Há uma linha vazia após a tabela.
- Total atual na linha 39:
  - `E39 = TOTAL:`
  - `F39 = SUM(Faturamento[Valor NF (R$)])`
- O total deve ser movido dinamicamente para **2 linhas abaixo do fim da tabela**.

### Boletos
- Aba: `Boletos`
- Nome: `Boletos`
- Faixa atual: `A1:D12`
- Estilo: `TableStyleLight14`
- Colunas:
  1. CNPJ/CPF
  2. Razão Social
  3. Data de Pagamento
  4. Valor (R$)
- Há uma linha vazia após a tabela.
- Total atual na linha 14:
  - `C14 = TOTAL:`
  - `D14 = SUM(Boletos[Valor (R$)])`
- O total deve ser movido dinamicamente para **2 linhas abaixo do fim da tabela**.

### Categorias
- Aba: `Categorias`
- Nome: `Categorias`
- Faixa atual: `A1:I143`
- Estilo: `TableStyleMedium7`
- Colunas:
  `codigo`, `conta_despesa`, `conta_receita`, `conta_inativa`, `descricao_padrao`, `descricao`, `totalizadora`, `transferencia`, `Atualizado em `.

### Pagamentos
- Aba: `Pagamentos`
- Nome: `Pagamentos`
- Faixa atual: `A1:AJ62`
- Estilo: `TableStyleMedium7`
- Mesmas 36 colunas exatas de `Recebimentos`.

### ClientesResumido
- Aba: `ClientesResumido`
- Nome: `ClientesResumido`
- Faixa atual: `A1:F253`
- Estilo: `TableStyleMedium7`
- Colunas:
  `cnpj_cpf`, `codigo_cliente`, `codigo_cliente_integracao`, `nome_fantasia`, `razao_social`, `Atualizado em`.

---

## 3. PivotTables reais

### Recebto e Pgto
- Aba: `Recebto e Pgto`
- PivotTable: `Tabela dinâmica1`
- Pivot cache original: conexão Power Query `Consulta - Recebto e Pgto` (connectionId 19)
- Faixa atual do Pivot: `B5:C13`
- Estilo: `PivotStyleLight8`
- Campos de linha, nesta ordem:
  1. `cNatureza`
  2. `ContasCorrente.descricao`
- Campo de valores:
  - origem: `Valor`
  - legenda: `Valor (R$)`
  - soma
- Legenda de Grand Total: `RESULTADO`
- Fonte esperada do cache: 36 campos de movimento + `ContasCorrente.descricao`.

### Pagtos Detalhados
- Aba: `Pagtos Detalhados`
- PivotTable: `Tabela dinâmica1`
- Pivot cache original: conexão Power Query `Consulta - Pagtos Detalhados` (connectionId 17)
- Faixa atual: `B2:C46`
- Estilo: `PivotStyleLight1`
- Campos de linha, nesta ordem:
  1. `descriçãoPC`
  2. `DescriçãoOmie`
  3. `Colaborador`
- Campo de valores:
  - origem: `Valor`
  - legenda: `Valor (R$)`
  - soma
- Cabeçalho de linha: `DESPESAS`
- Grand Total: `DESPESA TOTAL`
- A configuração do pivot insere linhas em branco entre grupos; deve ser preservada pelo template.
- Fonte esperada do cache: 36 campos de Pagamentos + `DescriçãoOmie` + `descriçãoPC` + dados do cliente/fornecedor + `Colaborador`.
- `Colaborador` é preenchido pelo relacionamento `Pagamentos[nCodCliente]` → `ClientesResumido[codigo_cliente]` somente para `Salários` (`2.03.01`) e `Antecipação de Distribuição de Lucros` (`2.10.98`).
- Na exibição de `Pagtos Detalhados`, os prefixos numéricos de `descriçãoPC` são removidos (por exemplo, `2. Impostos e Taxas` → `Impostos e Taxas`).
- O mapa inclui `2.01.94` (`Repasse a Clientes`) e `2.04.81` (`Seguro Veicular`) no grupo `4`, exibidos como `Despesas Diversas`.
- Após recriar a tabela `Categorias`, o exportador restaura as fórmulas estruturadas do mapa para que novas linhas da tabela também sejam encontradas.
- Os botões `+/-` são ocultados em `Pagtos Detalhados`; `Salários` e `Antecipação de Distribuição de Lucros` permanecem expandidos com os nomes visíveis, enquanto as demais categorias ficam recolhidas.
- As linhas em branco automáticas e o listrado da PivotTable são desativados. Grupos usam cinza médio com texto preto em negrito; categorias usam fundo branco com texto preto normal; colaboradores/sócios usam cinza-claro uniforme com texto cinza normal.

**Decisão de implementação:** os pivôs não são recriados. Mantém-se os PivotTables originais e alteram-se apenas as duas queries que alimentam os caches, fazendo-as ler as tabelas já preenchidas pelo Python.

---

## 4. Abas manuais preservadas integralmente

### mapaPlanoContas
- Aba oculta.
- Used range atual: `A1:F141`.
- Named range do workbook: `mapaPlanoContas = mapaPlanoContas!$A$1:$D$141`.
- Colunas A:D usadas no Power Query:
  - A: codigoCategoriaOmie
  - B: codigoPC
  - C: DescriçãoOmie
  - D: descriçãoPC
- Fórmulas:
  - C2:C140: `VLOOKUP(Ax,Categorias[#All],6,FALSE)`
  - C141 contém `Repasse a Clientes` para que o Python consiga carregar o novo mapa antes de atualizar a tabela Categorias; o exportador restaura a fórmula dessa linha no arquivo gerado.
  - D2:D141: `IFERROR(VLOOKUP(Bx,PlanoContas!$A:$B,2,FALSE),"")`
- Colunas E:F são auxiliares de conferência e devem permanecer exatamente como no template.
- Esta aba **não deve ser sobrescrita pelo Python**.

### PlanoContas
- Aba oculta.
- Faixa: `A1:B6`.
- Conteúdo manual:
  - 1 → 1. Receitas
  - 2 → 2. Impostos e Taxas
  - 3 → 3. Despesas com Pessoal
  - 4 → 4. Despesas Diversas
  - 5 → 5. Dividendos
- Não deve ser sobrescrita.

---

## 5. Capa

- Aba visível: `Capa`.
- Used range: `A1:J44`.
- View: `Page Layout`.
- Mesclas:
  - `B20:F24`
  - `B26:D27`
- `B20` contém `RELATÓRIO FINANCEIRO`.
- `B26` contém a competência do relatório; no template analisado era 01/02/2026.
- O código deve alterar **somente B26** para o primeiro dia da competência.
- Há uma imagem incorporada `image1.png` (399x329), ancorada aproximadamente entre A36:D44.
- Não recriar layout, fontes, cores, mesclas nem imagem: tudo é preservado copiando o template.

---

## 6. Cabeçalhos, logos e impressão

Os quatro relatórios visíveis possuem cabeçalhos de impressão com imagens VML. O template contém:
- `image2.png` — 192x108 (`branco_10`)
- `image3.png` — 895x738 (`Logo EFE BPO Financeiro - pequeno`)

### Recebto e Pgto
- Papel: A4 (`paperSize=9`)
- Orientação: retrato
- Escala: 96%
- Print area original: `A1:D15`
- Cabeçalho: `RESUMO DO RESULTADO`, tamanho 28, negrito, com imagens esquerda/direita.
- O código recalcula a altura da PrintArea somente se o pivot crescer além da área original.

### Faturamento
- A4
- Paisagem
- Escala: 31%
- Margens laterais: ~0,2362"
- Print area original: `A1:H39`
- Cabeçalho: `FATURAMENTO`, tamanho 72, negrito, com imagens.
- Print area deve terminar na nova linha de total.

### Boletos
- A4
- Paisagem
- Escala: 53%
- 300 DPI horizontal/vertical
- Print area original: `A1:D14`
- Cabeçalho: `BOLETOS`, tamanho 48, negrito, com imagens.
- Print area deve terminar na nova linha de total.

### Pagtos Detalhados
- A4
- Retrato
- Escala: 83%
- Cabeçalho: `DESPESAS`, tamanho 36, negrito, com imagens.
- Não existe `_xlnm.Print_Area` explícita no arquivo; preservar esse comportamento.

---

## 7. Power Query / conexões

O workbook possui 19 conexões Power Query. As relevantes para a saída visual são:

| ID | Conexão | Uso |
|---:|---|---|
| 3 | Consulta - Boletos | saída antiga para tabela Boletos |
| 4 | Consulta - Categorias | saída antiga para tabela Categorias |
| 5 | Consulta - ClientesResumido | saída antiga para tabela ClientesResumido |
| 6 | Consulta - ContasCorrente | saída antiga para tabela ContasCorrente |
| 9 | Consulta - Faturamento | saída antiga para tabela Faturamento |
| 16 | Consulta - Pagamentos | saída antiga para tabela Pagamentos |
| 17 | Consulta - Pagtos Detalhados | fonte do pivot Pagtos Detalhados |
| 18 | Consulta - Recebimentos | saída antiga para tabela Recebimentos |
| 19 | Consulta - Recebto e Pgto | fonte do pivot Recebto e Pgto |

As conexões 1,2,7,8,10,11,12,13,14,15 são queries auxiliares/API da V1.

**No Excel gerado pelo Python:**
- as 7 tabelas carregadas devem ser convertidas em ListObjects estáticos, mantendo os mesmos nomes/estilos;
- as queries antigas não devem atualizar automaticamente;
- somente as queries 17 e 19 são reescritas para ler as tabelas estáticas locais e são atualizadas para alimentar os PivotTables.

Isso impede que `Atualizar Tudo` durante a geração volte a consultar a Omie e sobrescreva os dados calculados pelo Python.

---

## 8. Regras de preservação absoluta

O exportador não deve reconstruir nem alterar:
- quantidade ou ordem das 12 abas;
- nomes das abas;
- visibilidade das abas;
- Capa (exceto competência B26);
- larguras de colunas;
- alturas de linhas;
- fontes;
- cores;
- preenchimentos;
- bordas;
- mesclas;
- imagens;
- imagens de cabeçalho;
- cabeçalhos e rodapés;
- configuração de página;
- orientação;
- escala;
- margens;
- estilos dos ListObjects;
- estilos e layout dos PivotTables;
- mapaPlanoContas;
- PlanoContas.

As únicas mudanças estruturais permitidas são:
1. redimensionar as 7 tabelas para a quantidade atual de dados;
2. reposicionar as linhas de total de Faturamento e Boletos;
3. ajustar as PrintAreas de Faturamento, Boletos e, quando necessário, Recebto e Pgto;
4. atualizar os caches dos dois PivotTables;
5. atualizar B26 da Capa.

---

## 9. Mapeamento Python → V1

| ResultadoFechamento | Destino V1 |
|---|---|
| `resultado.contas_correntes` | tabela `ContasCorrente` |
| `resultado.recebimentos` | tabela `Recebimentos` |
| `resultado.faturamento` | tabela `Faturamento` |
| `resultado.boletos` | tabela `Boletos` |
| `resultado.categorias` | tabela `Categorias` |
| `resultado.pagamentos` | tabela `Pagamentos` |
| `resultado.clientes` | tabela `ClientesResumido` |
| `resultado.recebto_pgto` | não é escrito em uma aba; o Pivot é atualizado por query local |
| `resultado.pagamentos_detalhados` | não é escrito em uma aba; o Pivot é atualizado por query local |
| `resultado.mapa_plano_contas` | não sobrescrever; template é autoridade manual |

Campos internos do Python que não existem na V1 (`cCodCategEfetiva`, `cCodCategRateio`, `ValorBase`, `CategoriaTotalizadora`, etc.) **não são exportados** para as tabelas V1.

---

## 10. Implementação

O arquivo `excel.py` entregue junto deste mapa implementa essa estratégia com:
- `shutil.copy2` para copiar o template;
- `pywin32`/Excel COM para preservar objetos Excel reais;
- validação da estrutura do template antes de qualquer alteração;
- projeções de DataFrames para os schemas exatos da V1;
- escrita em ListObjects estáticos;
- preservação de formatos de coluna;
- atualização da competência na Capa;
- totalizadores dinâmicos;
- queries locais para os dois PivotCaches;
- refresh dos PivotTables reais;
- restauração da visibilidade das abas;
- remoção do arquivo de saída em caso de falha parcial.
