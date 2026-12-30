# Screen Plan: tlChamadoAberto

## Assignment
- Action: Create
- Target file: `C:\Users\YsaakLupino\Documents\GitHub\automacoes_grupoefe\Sistemas\SuporteApp\REFAC\Suporte_TI_Novo\tlChamadoAberto.pa.yaml`
- YAML key: tlChamadoAberto
- Control name prefix: Aberto

## Specification
- Purpose: Preserve the BASE ticket-submitted confirmation screen's visible intent while avoiding false success claims in a backend-free reconstruction.
- Layout: one shared root; navigation/brand; centered white confirmation card on `Fundo`; title `Solicitação de demonstração`; body says `Esta é uma prévia estática. Nenhum chamado foi criado.`; prominent success-style check is not used. Instead, use a neutral visual mark and explicit mock badge/message. Include `Voltar ao início` action.
- Do not use the inherited timer, hidden success overlay, automatic navigation, image asset, or wording `Chamado enviado com sucesso!` because no submission occurs. This is a deliberate explicit approximation required to avoid promising a false operation.
- Text fit: card max-width 560px, width full parent minus 40px on phone; body wraps; root scrolls. All controls at least 44px high.
- Responsive budget: shared nav is 76px desktop / 372px below 1024. The confirmation card is one vertical group, 320px desktop / 360px phone (20px phone side gutters); title 44px, mock badge 44px, body 80px desktop / 120px phone, back action 48px, remaining height for gaps and 24px inner padding. The root scrolls; no horizontal content row or nested scroll.
- Visual hierarchy per shared plan; neutral `FundoSuave` info surface and readable `Texto` foreground, no green success color.
- Navigation: shared row with `Prévia estática` current; its button can directly reopen this preview from any nonblank screen. Back-home button navigates to `tlBoaVindas`.
- State and data binding: none.

## Controls
- Shared prefix instances: `conAbertoRoot`, `conAbertoNav`, `lblAbertoBrand`, `btnAbertoNavHome`, `btnAbertoNavNew`, `btnAbertoNavAdmin`, `btnAbertoNavUser`, `btnAbertoNavDashboard`, `btnAbertoNavPreview`.
- Mock confirmation: `conAbertoMessage`, `lblAbertoTitle`, `lblAbertoMockBadge`, `lblAbertoNoTicketCreated`, `btnAbertoHome`.

## Required Actions
| Action | Preconditions | Entry point and event | Source and stable ID | Transition and postcondition | Mutation write set | Receipt proof set | Observer and evidence |
|--------|---------------|-----------------------|----------------------|------------------------------|--------------------|-------------------|-----------------------|
| Show mock confirmation | Screen loaded directly only | Static text/content | N/A | No record is created or claimed | N/A | N/A | Card explicitly states static preview / no ticket created |
| Return home | Confirmation mock visible | `btnAbertoHome.OnSelect` | Screen name | Navigate to `tlBoaVindas` | N/A | N/A | Welcome title visible |
| Open static confirmation preview | Any nonblank screen | Shared `btn<Prefix>NavPreview.OnSelect` (`Prévia estática`) | Screen name | Direct navigation to this preview; no ticket submission | N/A | N/A | Explicit no-ticket-created message |

## Functional Test Scenarios
| Scenario | Given | When | Then | Evidence surface | Boundary or negative case |
|----------|-------|------|------|------------------|---------------------------|
| Preview-truthfulness | Any nonblank screen with shared nav | Select `Prévia estática` | `tlChamadoAberto` displays an explicit preview and no-ticket-created message | Confirmation card | No hidden timer or auto-navigation |
| Preview-home | Confirmation mock visible | Select `Voltar ao início` | Current screen becomes `tlBoaVindas` | Welcome screen title | None |
| Nav-confirm-preview | Any nonblank screen loaded | Select that screen's `btn<Prefix>NavPreview` (`Prévia estática`) | Current screen becomes `tlChamadoAberto` without implying submission | Static-preview card says no ticket was created | Preview route is distinct from ticket submit |
| Confirmation-phone | Viewport 390px | Inspect page | Confirmation card and disclaimer fit, institutional palette is legible, and root scrolls | Root | No clip/overflow |

## Relevant Data Source Schemas
None.

## Relevant API Details
None. No timer or BASE image/form-flow dependency.

## Required Variants
- `GroupContainer` -> `AutoLayout`.

## Control Definitions
- `GroupContainer` creation keywords: `Control: GroupContainer`; required `Variant: AutoLayout`. Complete valid input property names: `BorderColor`, `BorderStyle`, `BorderThickness`, `ContentLanguage`, `DropShadow`, `EnableChildFocus`, `Fill`, `Height`, `RadiusBottomLeft`, `RadiusBottomRight`, `RadiusTopLeft`, `RadiusTopRight`, `Visible`, `Width`, `X`, `Y`; AutoLayout additions: `LayoutAlignItems`, `LayoutDirection`, `LayoutGap`, `LayoutJustifyContent`, `LayoutOverflowX`, `LayoutOverflowY`, `LayoutWrap`, `PaddingBottom`, `PaddingLeft`, `PaddingRight`, `PaddingTop`; child-of-AutoLayout additions: `AlignInContainer`, `FillPortions`, `LayoutMaxHeight`, `LayoutMaxWidth`, `LayoutMinHeight`, `LayoutMinWidth`. Enums set: `LayoutDirection` (Enum name `LayoutDirection`; literals `=LayoutDirection.Vertical`, `=LayoutDirection.Horizontal`), `LayoutAlignItems` (Enum name `LayoutAlignItems`; literal `=LayoutAlignItems.Stretch`), `LayoutOverflowY` (Enum name `LayoutOverflow`; literal `=LayoutOverflow.Scroll`), `DropShadow` (Enum name `DropShadow`; literal `=DropShadow.None`).
- `Label` creation keyword: `Control: Label`. Complete valid input property names: `Align`, `AutoHeight`, `BorderColor`, `BorderStyle`, `BorderThickness`, `Color`, `ContentLanguage`, `DisabledBorderColor`, `DisabledColor`, `DisabledFill`, `DisplayMode`, `Fill`, `FocusedBorderColor`, `FocusedBorderThickness`, `Font`, `FontWeight`, `Height`, `HoverBorderColor`, `HoverColor`, `HoverFill`, `Italic`, `LineHeight`, `Live`, `OnSelect`, `Overflow`, `PaddingBottom`, `PaddingLeft`, `PaddingRight`, `PaddingTop`, `PressedBorderColor`, `PressedColor`, `PressedFill`, `Role`, `Size`, `Strikethrough`, `TabIndex`, `Text`, `Tooltip`, `Underline`, `VerticalAlign`, `Visible`, `Width`, `Wrap`, `X`, `Y`; child-of-AutoLayout additions: `AlignInContainer`, `FillPortions`, `LayoutMaxHeight`, `LayoutMaxWidth`, `LayoutMinHeight`, `LayoutMinWidth`. Enums set: `Align` (Enum name `Align`; literal `=Align.Left`), `Font` (Enum name `Font`; literal `=Font.'Segoe UI'`), `FontWeight` (Enum name `FontWeight`; literals `=FontWeight.Bold`, `=FontWeight.Semibold`). No other Label enum is planned.
- `ModernButton` creation keyword: `Control: ModernButton`. Complete valid input property names: `AccessibleLabel`, `Align`, `Appearance`, `BasePaletteColor`, `BorderColor`, `BorderStyle`, `BorderThickness`, `Color`, `ContentLanguage`, `DisplayMode`, `Font`, `FontWeight`, `Height`, `Icon`, `IconRotation`, `IconStyle`, `Italic`, `Layout`, `OnSelect`, `PaddingBottom`, `PaddingLeft`, `PaddingRight`, `PaddingTop`, `RadiusBottomLeft`, `RadiusBottomRight`, `RadiusTopLeft`, `RadiusTopRight`, `Size`, `Strikethrough`, `Text`, `Tooltip`, `Underline`, `VerticalAlign`, `Visible`, `Width`, `X`, `Y`; child-of-AutoLayout additions: `AlignInContainer`, `FillPortions`, `LayoutMaxHeight`, `LayoutMaxWidth`, `LayoutMinHeight`, `LayoutMinWidth`. Enums set: `Appearance` (Enum name `ButtonAppearance`; literals `=ButtonAppearance.Primary`, `=ButtonAppearance.Secondary`), `DisplayMode` (Enum name `DisplayMode`; literals `=DisplayMode.Edit`, `=DisplayMode.Disabled`), `Font` (Enum name `Font`; literal `=Font.'Segoe UI'`), `FontWeight` (Enum name `FontWeight`; literal `=FontWeight.Semibold`), `Layout` (Enum name `ButtonLayout`; literal `=ButtonLayout.TextOnly`).
All `conAberto...` instances are `GroupContainer` with `Variant: AutoLayout`, all `lblAberto...` are `Label`, and all `btnAberto...` are `ModernButton`.
BASE hidden Timer, Image, and old success-message controls are deliberately omitted; their control definitions are not needed.
