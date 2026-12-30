# Screen Plan: tlEnviarTicket

## Assignment
- Action: Create
- Target file: `C:\Users\YsaakLupino\Documents\GitHub\automacoes_grupoefe\Sistemas\SuporteApp\REFAC\Suporte_TI_Novo\tlEnviarTicket.pa.yaml`
- YAML key: tlEnviarTicket
- Control name prefix: Enviar

## Specification
- Purpose: Present the inherited new-ticket screen as a clearly nonfunctional frontend mock, preserving all visible field labels and choices from BASE without sending, saving, or uploading.
- Layout: one `conEnviarRoot` AutoLayout vertical root using shared exact root sizing and scrolling. Under it: shared brand/nav, title `Abrir ticket`, static-only disclaimer, form card, fields in one vertical column, submit/return controls.
- Form fields, each label grouped with its static input-like field display: `Nome` shows both BASE role variants as exact labeled examples—`Admin: Buscar colaborador (demonstração)` and `Solicitante: Pessoa Exemplo (demonstração)`—without an employee/profile lookup; `Setor: Contabilidade (demonstração)` (no profile lookup); `Selecionar Categoria` with exact BASE values below; `Urgência` with exact choices `Baixa`, `Média`, `Alta`; `Descrição` (multiline; preserve hint `Caso necessário, digite seu AnyDesk:`); `Deseja anexar arquivos?` with `Sim`/`Não`, plus attachment affordance `Adicionar arquivos (demonstração)`. Each input-like element is disabled/read-only or presented as a field-shaped container with explicit mock explanation; do not imply profile lookup, free-text submission, or file upload.
- Exact category options from BASE, in order: `""`, `Antivírus`, `Instalação Certificado`, `Instalação de Aplicativo`, `Falha/Ajuda com Acessos`, `Problema com Pasta/Arquivo da Rede`, `Ajuda com Excel`, `Macro/Suplemento Excel`, `Criação/Melhoria Automação`, `Desenvolvimento`, `Falha/Ajuda com Máquina`, `Troca de Equipamentos de Apoio`, `Instalação/Manutenção Máquina`, `Outros`. The blank option is retained from the BASE form; this mock does not select or commit one.
- Attachment area is conditionally shown in BASE when `Sim` is chosen. Since this plan cannot implement choice state, show the disabled attachment area with copy that describes the BASE condition and explicitly says no file selection/upload occurs in the preview.
- Preserve the other visible conditional form text as labeled static examples: `Enviando... (demonstração; nenhum envio ocorre)` and `Por favor, informe a descrição e selecione uma categoria! (exemplo de validação; não é avaliada)`. Do not show the BASE success copy `Ticket criado, em breve você será atendido!` because no ticket is submitted.
- Fields are screen-local display text only. No submitted ticket, field state, ID, collection, connector or source.
- Text fit: labels wrap; fields have min-width 0 and full card width. Keep choice labels visible on phone by stacking; choices do not commit a value.
- Responsive budgets: shared nav is 76px desktop / 372px below 1024. Form sections stack vertically with paired labels and displays in one field group. Desktop form card budget: Nome 68px + Setor 68px + category 284px (label 24 + 13 option lines at 20px) + urgency 80px + description 54px + attachment question 68px + attachment area 94px + submit/back stack 96px + static-state example 64px + eight 12px gaps + 48px padding = 1020px. Below 640, category list reserves 360px for wrapping; form height is 1120px. No nested form scroll; the root scrolls.
- Visual hierarchy: shared title 24–30px bold, section 18px semibold, body 14px, caption/disclaimer 12px. Primary submit mock is disabled and labeled `Enviar ticket (demonstração)`; back control is a functional navigation action.
- Column headers: none.
- Navigation: shared row order is `Início`, `Abrir chamado`, `Gerenciar chamados`, `Meus chamados`, `Dashboard`, `Prévia estática`; `Abrir chamado` is current. The preview button routes to the explicitly static `tlChamadoAberto`. Back `Voltar ao início` uses direct `Navigate(tlBoaVindas; ScreenTransition.Fade)`.
- Data binding: none.
- State: none.

## Controls
- Shared prefix instances: `conEnviarRoot`, `conEnviarNav`, `lblEnviarBrand`, `btnEnviarNavHome`, `btnEnviarNavNew`, `btnEnviarNavAdmin`, `btnEnviarNavUser`, `btnEnviarNavDashboard`, `btnEnviarNavPreview`.
- Page/form controls: `lblEnviarTitle`, `lblEnviarStaticNotice`, `conEnviarForm`, `conEnviarFieldNome`, `lblEnviarNome`, `lblEnviarNomeMock`, `conEnviarFieldSetor`, `lblEnviarSetor`, `lblEnviarSetorMock`, `conEnviarFieldCategory`, `lblEnviarCategory`, `lblEnviarCategoryOptions`, `conEnviarFieldUrgency`, `lblEnviarUrgency`, `lblEnviarUrgencyOptions`, `conEnviarFieldDescription`, `lblEnviarDescription`, `lblEnviarDescriptionMock`, `conEnviarAttachmentChoice`, `lblEnviarAttachmentQuestion`, `lblEnviarAttachmentChoices`, `conEnviarAttachmentArea`, `lblEnviarAttachmentCondition`, `btnEnviarAddFileMock`, `lblEnviarStateExamples`, `btnEnviarSubmitMock`, `btnEnviarBack`.

## Required Actions
| Action | Preconditions | Entry point and event | Source and stable ID | Transition and postcondition | Mutation write set | Receipt proof set | Observer and evidence |
|--------|---------------|-----------------------|----------------------|------------------------------|--------------------|-------------------|-----------------------|
| View ticket fields | Form screen visible | Static labeled field-like displays | N/A | No interaction or state update | N/A | N/A | Nome, Setor, category, urgency, description and attachment concepts visible |
| Inspect category choices | Form screen visible | Static `Selecionar Categoria` field | N/A | No selection is committed | N/A | N/A | Exact BASE option list is visible in the static preview |
| Submit ticket mock | Form visible | `btnEnviarSubmitMock` disabled, exact label `Enviar ticket (demonstração)` | N/A | No action, no created ticket, no navigation to success | N/A | N/A | Disabled state and adjacent exact static-only disclaimer |
| Attachment choice/mock upload | Form visible | `Sim`/`Não` labels and `Adicionar arquivos (demonstração)` disabled control | N/A | No selection persistence or upload | N/A | N/A | Attachment area states that no upload occurs |
| Conditional form states | Form visible | Static `lblEnviarStateExamples` | N/A | No submit/validation state is executed | N/A | N/A | Both states are labeled as examples; BASE success text is absent |
| Return home | Form visible | `btnEnviarBack.OnSelect` | Screen name | Navigate to `tlBoaVindas` | N/A | N/A | Welcome screen heading visible |
| Open static confirmation preview | Form visible | `btnEnviarNavPreview.OnSelect` (`Prévia estática`) | Screen name | Direct navigation to `tlChamadoAberto` | N/A | N/A | Preview message explicitly says no ticket was created |

## Functional Test Scenarios
| Scenario | Given | When | Then | Evidence surface | Boundary or negative case |
|----------|-------|------|------|------------------|---------------------------|
| Form-affordances | `tlEnviarTicket` loaded | Inspect form | Nome, Setor, category, Urgência/Baixa/Média/Alta, Descrição, attachment question and attachment button are visible | In-viewport form card | No profile lookup or actual values are claimed |
| Form-category-static | `tlEnviarTicket` loaded | Inspect category options | All thirteen nonblank BASE categories plus the original blank option are visible | Category field and static-only notice | No choice is committed or saved |
| Submit-blocked | `tlEnviarTicket` loaded | Inspect/attempt `btnEnviarSubmitMock` | No ticket is created and no success screen is opened | Disabled `Enviar ticket (demonstração)` button and static-only disclaimer | No real submission behavior |
| Attachment-blocked | Form loaded | Inspect/attempt attachment | No files are selected, uploaded or attached | Disabled attachment affordance and notice | `Sim`/`Não` choices are static only |
| Form-conditional-static | `tlEnviarTicket` loaded | Inspect `lblEnviarStateExamples` | Original sending and validation copy is represented as mock-only; no validation runs and no success is claimed | Static example label and page disclaimer | No real submission success copy or profile lookup |
| Form-phone | Viewport 390px | Inspect fields and action area | Every field, category option, attachment notice, and submit/back affordance fits the stacked form and remains reachable by root scroll | `conEnviarRoot` | No horizontal overflow or hidden nested scroll |
| Return-home | Form loaded | Select `Voltar ao início` | Current screen becomes `tlBoaVindas` | Home screen title | None |
| Nav-confirm-preview | Form loaded | Select `btnEnviarNavPreview` (`Prévia estática`) | Current screen becomes `tlChamadoAberto` without implying submission | Static-preview card says no ticket was created | Preview route is distinct from submit |

## Relevant Data Source Schemas
None.

## Relevant API Details
None; no BASE flow, Office 365, SharePoint, employee lookup, or attachment source is used.

## Required Variants
- `GroupContainer` -> `AutoLayout`.

## Control Definitions
- `GroupContainer` creation keywords: `Control: GroupContainer`; required `Variant: AutoLayout`. Complete valid input property names: `BorderColor`, `BorderStyle`, `BorderThickness`, `ContentLanguage`, `DropShadow`, `EnableChildFocus`, `Fill`, `Height`, `RadiusBottomLeft`, `RadiusBottomRight`, `RadiusTopLeft`, `RadiusTopRight`, `Visible`, `Width`, `X`, `Y`; AutoLayout additions: `LayoutAlignItems`, `LayoutDirection`, `LayoutGap`, `LayoutJustifyContent`, `LayoutOverflowX`, `LayoutOverflowY`, `LayoutWrap`, `PaddingBottom`, `PaddingLeft`, `PaddingRight`, `PaddingTop`; child-of-AutoLayout additions: `AlignInContainer`, `FillPortions`, `LayoutMaxHeight`, `LayoutMaxWidth`, `LayoutMinHeight`, `LayoutMinWidth`. Enums set: `LayoutDirection` (Enum name `LayoutDirection`; literals `=LayoutDirection.Vertical`, `=LayoutDirection.Horizontal`), `LayoutAlignItems` (Enum name `LayoutAlignItems`; literal `=LayoutAlignItems.Stretch`), `LayoutOverflowY` (Enum name `LayoutOverflow`; literal `=LayoutOverflow.Scroll`), `DropShadow` (Enum name `DropShadow`; literal `=DropShadow.None`). No `LayoutJustifyContent` property is planned.
- `Label` creation keyword: `Control: Label`. Complete valid input property names: `Align`, `AutoHeight`, `BorderColor`, `BorderStyle`, `BorderThickness`, `Color`, `ContentLanguage`, `DisabledBorderColor`, `DisabledColor`, `DisabledFill`, `DisplayMode`, `Fill`, `FocusedBorderColor`, `FocusedBorderThickness`, `Font`, `FontWeight`, `Height`, `HoverBorderColor`, `HoverColor`, `HoverFill`, `Italic`, `LineHeight`, `Live`, `OnSelect`, `Overflow`, `PaddingBottom`, `PaddingLeft`, `PaddingRight`, `PaddingTop`, `PressedBorderColor`, `PressedColor`, `PressedFill`, `Role`, `Size`, `Strikethrough`, `TabIndex`, `Text`, `Tooltip`, `Underline`, `VerticalAlign`, `Visible`, `Width`, `Wrap`, `X`, `Y`; child-of-AutoLayout additions: `AlignInContainer`, `FillPortions`, `LayoutMaxHeight`, `LayoutMaxWidth`, `LayoutMinHeight`, `LayoutMinWidth`. Enums set: `Align` (Enum name `Align`; literal `=Align.Left`), `Font` (Enum name `Font`; literal `=Font.'Segoe UI'`), `FontWeight` (Enum name `FontWeight`; literals `=FontWeight.Bold`, `=FontWeight.Semibold`). No other Label enum is planned.
- `ModernButton` creation keyword: `Control: ModernButton`. Complete valid input property names: `AccessibleLabel`, `Align`, `Appearance`, `BasePaletteColor`, `BorderColor`, `BorderStyle`, `BorderThickness`, `Color`, `ContentLanguage`, `DisplayMode`, `Font`, `FontWeight`, `Height`, `Icon`, `IconRotation`, `IconStyle`, `Italic`, `Layout`, `OnSelect`, `PaddingBottom`, `PaddingLeft`, `PaddingRight`, `PaddingTop`, `RadiusBottomLeft`, `RadiusBottomRight`, `RadiusTopLeft`, `RadiusTopRight`, `Size`, `Strikethrough`, `Text`, `Tooltip`, `Underline`, `VerticalAlign`, `Visible`, `Width`, `X`, `Y`; child-of-AutoLayout additions: `AlignInContainer`, `FillPortions`, `LayoutMaxHeight`, `LayoutMaxWidth`, `LayoutMinHeight`, `LayoutMinWidth`. Enums set: `Appearance` (Enum name `ButtonAppearance`; literals `=ButtonAppearance.Primary`, `=ButtonAppearance.Secondary`), `DisplayMode` (Enum name `DisplayMode`; literals `=DisplayMode.Edit`, `=DisplayMode.Disabled`), `Font` (Enum name `Font`; literal `=Font.'Segoe UI'`), `FontWeight` (Enum name `FontWeight`; literal `=FontWeight.Semibold`), `Layout` (Enum name `ButtonLayout`; literal `=ButtonLayout.TextOnly`).
All `conEnviar...` instances are `GroupContainer` with `Variant: AutoLayout`, all `lblEnviar...` are `Label`, and all `btnEnviar...` are `ModernButton`. Do not add TextInput, Radio, Dropdown, Attachments, Gallery, or Form controls to this static-only mock. Read-only field-shaped displays are labels and containers, not inputs.
