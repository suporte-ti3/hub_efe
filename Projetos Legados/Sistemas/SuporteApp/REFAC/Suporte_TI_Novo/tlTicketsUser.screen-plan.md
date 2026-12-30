# Screen Plan: tlTicketsUser

## Assignment
- Action: Create
- Target file: `C:\Users\YsaakLupino\Documents\GitHub\automacoes_grupoefe\Sistemas\SuporteApp\REFAC\Suporte_TI_Novo\tlTicketsUser.pa.yaml`
- YAML key: tlTicketsUser
- Control name prefix: Meus

## Specification
- Purpose: Present the requester-facing ticket queue and details affordance inherited from BASE, with all controls visibly mock-only and no personal-data claim.
- Layout: one shared root with nav; title `Meus chamados`; prominent `Demonstração estática — nenhum dado pessoal foi carregado.`; five status choices (`Abertos`, `Pausados`, `Fechados`, `Cancelados`, `Todos`); date-sort panel with `Data`, `Mais recentes`, `Mais antigas`; fictional example cards; selected-ticket-style detail panel and cancellation reason affordance.
- Each sample card displays canonical requester identity text in full, fictional ticket number, category, urgency, status, and short description; the strip shows all five status categories, sample cards show `Aberto` and `Pausado`, and the detail text lists the BASE status variants `Aberto`, `Iniciado`, `Pausado`, `Fechado`, `Cancelado`. Label every card `EXEMPLO FICTÍCIO — não representa seus chamados`.
- Exact static ticket examples (rendered directly as labeled text, not an `Items` table/source): `DEMO-2001 | Pessoa Exemplo A | Contabilidade | Antivírus | Alta | Aberto | Demonstração de acesso | 30/10/2026`; `DEMO-2002 | Pessoa Exemplo B | Tecnologia | Ajuda com Excel | Média | Pausado | Demonstração de planilha | 29/10/2026`. Values are fictional and not persisted.
- `lblMeusDetailFieldsMock` is a static detail example for `DEMO-2001`: `Nome: Pessoa Exemplo A; Chamado: DEMO-2001; Setor: Contabilidade; Categoria: Antivírus; Urgência: Alta; Descrição: Demonstração de acesso; Data: 30/10/2026; Status (exemplos): Aberto / Iniciado / Pausado / Fechado / Cancelado.` Do not add a user attachment viewing control; BASE user screen does not establish one.
- Preserve the two BASE empty-state messages as explicit illustrative alternatives: `Nenhum chamado aberto no momento.` and `Nenhum chamado por aqui.` Prefix each with `Exemplo de estado vazio — nenhum dado pessoal consultado`; do not assert that the user has no tickets.
- Show static cancel-reason panel in the page: `Descreva o motivo do cancelamento:`, multiline read-only mock field containing `Motivo fictício: chamado aberto por engano.`; buttons `Voltar (demonstração)` and `Enviar (demonstração)`. Preserve the source's conditional cancel-button labels `Cancelar`, `Já iniciado`, `Finalizado`, `Cancelado` as disabled examples, each suffixed `(demonstração)`, with no status-based eligibility logic.
- Show sorting alternatives as disabled/static; do not imply that either sort is active.
- No personal-record filter, cancellation flow, record ID, search, data, or selection state.
- Text-fit/layout budgets and palette per shared plan. Status/urgency badges are text labels with 120px min width; phone template/card stacks.
- Responsive budgets: shared nav is 76px desktop / 372px below 1024. `conMeusStatus` uses five 120px buttons + four 8px gaps + 40px horizontal padding = 672px desktop; below 1024 it stacks five 44px buttons + four 8px gaps + 32px vertical padding = 284px. Sort text and sample cards are vertical; each label/input pair remains grouped. Reserve 110px for sort text, 160px per example card desktop / 220px phone, 180px detail desktop / 260px phone, 144px for both empty-state examples, and 300px for the read-only cancellation panel. The root scrolls all content; no nested scrolling.
- Navigation: shared nav with `Meus chamados` current; repeated order includes `Início`, `Abrir chamado`, `Gerenciar chamados`, `Meus chamados`, `Dashboard`, `Prévia estática`.
- State: none.
- Accessibility: Use `ModernText` for every content text control named `lblMeus...` below; keep those exact descriptive names. For every one, set `AccessibleLabel` to the exact full `Text` rendered by that control (the literal values are listed below), so no identity or disclaimer is truncated to an inferred label. This is static illustrative content only; it does not read or claim personal ticket data.

## Controls
- Shared prefix instances: `conMeusRoot`, `conMeusNav`, `lblMeusBrand`, `btnMeusNavHome`, `btnMeusNavNew`, `btnMeusNavAdmin`, `btnMeusNavUser`, `btnMeusNavDashboard`, `btnMeusNavPreview`.
- Page/status/sort: `lblMeusTitle`, `lblMeusStaticNotice`, `conMeusStatus`, `btnMeusStatusOpen`, `btnMeusStatusPaused`, `btnMeusStatusClosed`, `btnMeusStatusCancelled`, `btnMeusStatusAll`, `conMeusSort`, `lblMeusSortDate`, `lblMeusSortRecent`, `lblMeusSortOld`.
- Example records and details: `conMeusDemoTicket01`, `lblMeusDemoTicket01`, `conMeusDemoTicket02`, `lblMeusDemoTicket02`, `conMeusDetailMock`, `lblMeusDetailFieldsMock`, `lblMeusEmptyOpenMock`, `lblMeusEmptyAllMock`.
- Cancellation mock: `conMeusCancelMock`, `lblMeusCancelLabelExamples`, `lblMeusCancelReasonLabel`, `lblMeusCancelReasonMock`, `btnMeusCancelBackMock`, `btnMeusCancelSubmitMock`, `lblMeusCancelDisclaimer`.

## Accessible Text Values
Each value below is both the visible `Text` and the exact `AccessibleLabel` for that `ModernText` control. `lblMeusBrand` is the shared brand string. Keep navigation buttons, destinations, order, and current-screen styling unchanged.

| Control | Exact `Text` and `AccessibleLabel` |
|---------|------------------------------------|
| `lblMeusBrand` | `SUPORTE TI` |
| `lblMeusTitle` | `Meus chamados` |
| `lblMeusStaticNotice` | `Demonstração estática — nenhum dado pessoal foi carregado.` |
| `lblMeusSortDate` | `Data` |
| `lblMeusSortRecent` | `Mais recentes` |
| `lblMeusSortOld` | `Mais antigas` |
| `lblMeusDemoTicket01` | `DEMO-2001 | Pessoa Exemplo A | Contabilidade | Antivírus | Alta | Aberto | Demonstração de acesso | 30/10/2026. EXEMPLO FICTÍCIO — não representa seus chamados.` |
| `lblMeusDemoTicket02` | `DEMO-2002 | Pessoa Exemplo B | Tecnologia | Ajuda com Excel | Média | Pausado | Demonstração de planilha | 29/10/2026. EXEMPLO FICTÍCIO — não representa seus chamados.` |
| `lblMeusDetailFieldsMock` | `Nome: Pessoa Exemplo A; Chamado: DEMO-2001; Setor: Contabilidade; Categoria: Antivírus; Urgência: Alta; Descrição: Demonstração de acesso; Data: 30/10/2026; Status (exemplos): Aberto / Iniciado / Pausado / Fechado / Cancelado.` |
| `lblMeusEmptyOpenMock` | `Exemplo de estado vazio — nenhum dado pessoal consultado. Nenhum chamado aberto no momento.` |
| `lblMeusEmptyAllMock` | `Exemplo de estado vazio — nenhum dado pessoal consultado. Nenhum chamado por aqui.` |
| `lblMeusCancelLabelExamples` | `Cancelar (demonstração) | Já iniciado (demonstração) | Finalizado (demonstração) | Cancelado (demonstração)` |
| `lblMeusCancelReasonLabel` | `Descreva o motivo do cancelamento:` |
| `lblMeusCancelReasonMock` | `Motivo fictício: chamado aberto por engano.` |
| `lblMeusCancelDisclaimer` | `Demonstração estática — nenhuma alteração será salva.` |

## Required Actions
| Action | Preconditions | Entry point and event | Source and stable ID | Transition and postcondition | Mutation write set | Receipt proof set | Observer and evidence |
|--------|---------------|-----------------------|----------------------|------------------------------|--------------------|-------------------|-----------------------|
| Inspect status category affordances | User queue visible | Disabled `ModernButton` choices; no `OnSelect` | N/A | No filter applied | N/A | N/A | Five exact category names and disclaimer |
| Sort by date | User queue visible | Disabled/static `Mais recentes` / `Mais antigas` choices | N/A | No ordering | N/A | N/A | Both choices and inactive-sort notice visible |
| Inspect ticket mock | Fictional sample card visible | Static card detail content | N/A | No record is selected | N/A | N/A | Full identity and attributes displayed as fictional |
| Cancel mock ticket | User queue visible | Disabled conditional labels `Cancelar (demonstração)`, `Já iniciado (demonstração)`, `Finalizado (demonstração)`, `Cancelado (demonstração)`; static reason display, `Voltar (demonstração)`, `Enviar (demonstração)` | N/A | No cancellation/confirmation | N/A | N/A | Reason field and all conditional labels visible with no-save notice |
| Navigate | User screen visible | Shared ModernButton nav | Screen name | Direct Navigate to destination | N/A | N/A | Destination title/current nav state |
| Open static confirmation preview | User screen visible | `btnMeusNavPreview.OnSelect` (`Prévia estática`) | Screen name | Direct navigation to `tlChamadoAberto` | N/A | N/A | Preview message explicitly says no ticket was created |

## Functional Test Scenarios
| Scenario | Given | When | Then | Evidence surface | Boundary or negative case |
|----------|-------|------|------|------------------|---------------------------|
| User-status-static | User queue visible | Inspect the disabled status choices | No filter or record changes | Status category strip/disclaimer | No choice is committed; all five categories visible |
| User-date-static | User queue visible | Inspect `Mais recentes`/`Mais antigas` | No list ordering occurs | Date-order panel and disclaimer | No active selection |
| User-card-identity | Fictional ticket card visible | Inspect card | Full identity, mock ticket number, status, urgency, category, and description are visible | Card and details area | Explicitly fictional, no real personal data implied |
| User-cancel-static | User detail mock visible | Inspect conditional cancel labels, reason field, `Voltar`, `Enviar` | No ticket is cancelled | Disabled controls and disclaimer | No cancellation success message |
| User-empty-state | User queue screen loaded | Inspect illustrative empty states | Both BASE empty-state texts are represented only as examples; no user's queue state is asserted | Empty-state mock region | No personal-data lookup |
| User-phone | Viewport 390px | Inspect card and controls | Identity/status and cancel-reason controls remain reachable in stacked root; institutional palette remains legible | Root scroll | No off-canvas action or horizontal overflow |
| User-nav | User queue loaded | Choose home | `tlBoaVindas` is shown | Welcome title | Remaining nav targets route by name |
| Nav-confirm-preview | User queue loaded | Select `btnMeusNavPreview` (`Prévia estática`) | Current screen becomes `tlChamadoAberto` without implying submission | Static-preview card says no ticket was created | Preview route is distinct from ticket submit |

## Relevant Data Source Schemas
None.

## Relevant API Details
None. BASE SharePoint/user-profile sources are not used; file affordances are planned only on the form and admin queue.

## Required Variants
- `GroupContainer` -> `AutoLayout`.

## Control Definitions
- `GroupContainer` creation keywords: `Control: GroupContainer`; required `Variant: AutoLayout`. Complete valid input property names: `BorderColor`, `BorderStyle`, `BorderThickness`, `ContentLanguage`, `DropShadow`, `EnableChildFocus`, `Fill`, `Height`, `RadiusBottomLeft`, `RadiusBottomRight`, `RadiusTopLeft`, `RadiusTopRight`, `Visible`, `Width`, `X`, `Y`; AutoLayout additions: `LayoutAlignItems`, `LayoutDirection`, `LayoutGap`, `LayoutJustifyContent`, `LayoutOverflowX`, `LayoutOverflowY`, `LayoutWrap`, `PaddingBottom`, `PaddingLeft`, `PaddingRight`, `PaddingTop`; child-of-AutoLayout additions: `AlignInContainer`, `FillPortions`, `LayoutMaxHeight`, `LayoutMaxWidth`, `LayoutMinHeight`, `LayoutMinWidth`. Enums set: `LayoutDirection` (Enum name `LayoutDirection`; literals `=LayoutDirection.Vertical`, `=LayoutDirection.Horizontal`), `LayoutAlignItems` (Enum name `LayoutAlignItems`; literal `=LayoutAlignItems.Stretch`), `LayoutOverflowY` (Enum name `LayoutOverflow`; literal `=LayoutOverflow.Scroll`), `DropShadow` (Enum name `DropShadow`; literal `=DropShadow.None`).
- `ModernText` creation keyword: `Control: ModernText`. Complete valid input property names confirmed for this screen: `AccessibleLabel`, `Text`, `Color`, `Font`, `FontWeight`, `Size`, `Height`, `Width`, `Wrap`, `PaddingBottom`, `PaddingLeft`, `PaddingRight`, `PaddingTop`; child-of-AutoLayout additions: `AlignInContainer`, `FillPortions`, `LayoutMaxHeight`, `LayoutMaxWidth`, `LayoutMinHeight`, `LayoutMinWidth`. Enum properties set: `Font` (Enum name `Font`; literal `=Font.'Segoe UI'`), `FontWeight` (Enum name `FontWeight`; literals `=FontWeight.Bold`, `=FontWeight.Semibold`). Use the exact text/accessibility values in `## Accessible Text Values`; do not set unsupported Label-only properties such as `Align`, `AutoHeight`, or `VerticalAlign`.
- `ModernButton` creation keyword: `Control: ModernButton`. Complete valid input property names: `AccessibleLabel`, `Align`, `Appearance`, `BasePaletteColor`, `BorderColor`, `BorderStyle`, `BorderThickness`, `Color`, `ContentLanguage`, `DisplayMode`, `Font`, `FontWeight`, `Height`, `Icon`, `IconRotation`, `IconStyle`, `Italic`, `Layout`, `OnSelect`, `PaddingBottom`, `PaddingLeft`, `PaddingRight`, `PaddingTop`, `RadiusBottomLeft`, `RadiusBottomRight`, `RadiusTopLeft`, `RadiusTopRight`, `Size`, `Strikethrough`, `Text`, `Tooltip`, `Underline`, `VerticalAlign`, `Visible`, `Width`, `X`, `Y`; child-of-AutoLayout additions: `AlignInContainer`, `FillPortions`, `LayoutMaxHeight`, `LayoutMaxWidth`, `LayoutMinHeight`, `LayoutMinWidth`. Enums set: `Appearance` (Enum name `ButtonAppearance`; literals `=ButtonAppearance.Primary`, `=ButtonAppearance.Secondary`), `DisplayMode` (Enum name `DisplayMode`; literals `=DisplayMode.Edit`, `=DisplayMode.Disabled`), `Font` (Enum name `Font`; literal `=Font.'Segoe UI'`), `FontWeight` (Enum name `FontWeight`; literal `=FontWeight.Semibold`), `Layout` (Enum name `ButtonLayout`; literal `=ButtonLayout.TextOnly`).
- All `conMeus...` instances are `GroupContainer` with `Variant: AutoLayout`; all `lblMeus...` instances named above are `ModernText`; all `btnMeus...` are `ModernButton`. Keep the existing navigation ModernButtons and their direct `Navigate(...)` actions unchanged. No Gallery, ModernDataGrid, connector, TextInput, Dropdown, Radio, or Attachments control is used. The cancellation reason is a labeled read-only mock display, not an input.
