# Screen Plan: tlBoaVindas

## Assignment
- Action: Modify
- Target file: `C:\Users\YsaakLupino\Documents\GitHub\automacoes_grupoefe\Sistemas\SuporteApp\REFAC\Suporte_TI_Novo\tlBoaVindas.pa.yaml`
- YAML key: tlBoaVindas
- Control name prefix: Inicio

## Current State
The target already has `ctTIInicio` AutoLayout root, `ctTIInicioTopo` header, `ctTIInicioConteudo`, heading/subtitle, two action cards (new request and queue), and dashboard prompt. Preserve this hierarchy, all `ctTI...`/`lblTI...`/`btnTI...` controls, spacing, responsive breakpoints (640/760), card composition, copy, and existing `isAdmin` conditional text. Existing button actions are blank; add only navigation needed to make approved screens reachable.

## Changes
1. Replace noninstitutional `Fill`/`Color` values with exact `varTemaEFE` fields. Preserve Segoe UI hierarchy, dimensions, layout, radii, and existing control names. Set screen background to `varTemaEFE.Fundo`; header fill `varTemaEFE.Vinho`; card fill `varTemaEFE.Card`; title/CTA to `varTemaEFE.Titulo`/`Vinho`; secondary copy to `varTemaEFE.TextoSecundario`; borders to `varTemaEFE.Borda`; primary button to `varTemaEFE.Primaria` with white text; soft secondary buttons to `FundoSuave` with `Vinho`.
2. Ensure `ctTIInicio` meets shared sole-root rules (`Width = Parent.Width`, `Height = Parent.Height`, minimums 0, scroll); do not change its current section structure.
3. Keep the 3 existing card entry points and add the shared navigation row between header and content so every nonblank screen, including the static confirmation preview, is reachable. `btnTIInicioNovo` navigates to `tlEnviarTicket`; queue card navigates to `tlTicketsAdmin` when `isAdmin`, otherwise `tlTicketsUser`; `btnTIInicioDashboard` navigates to `tlDashboard`. The additional `Prévia estática` nav item navigates to `tlChamadoAberto` and makes no ticket-success claim.
4. Preserve welcome copy, including the role-dependent queue text. Keep user-name header as existing target binding. Do not copy BASE flow calls, profile connector, ticket metrics, or other backend formulas.

## Layout and Visual Impact
- Keep the existing 640px (header) and 760px (content/card) breakpoints for this existing screen; use the shared 1024px navigation stack breakpoint. All sizing remains formula-derived from `App.Width`/`Parent.Width`.
- Preserve desktop 2-card horizontal composition and stack cards at `<760`. Header items wrap at `<640`. The page root scrolls.
- Header budgets: desktop row with brand (240px) + name (remaining width, minimum 200px) + 12px gap and 40px side gutters; at `<640`, vertical 116px header with each item at parent width minus 40px. Added shared nav: 76px horizontal height at `App.Width >= 1024`; below 1024 its 372px vertical budget is brand 28px + six 44px nav buttons + six 8px gaps + 32px vertical padding. At 1024px, horizontal item widths total 878px plus 80px side gutters = 958px.
- Content padding is 40px desktop / 20px below 760px; card row gap 20px. Because nav is added between the preserved header and content, set `ctTIInicioConteudo.Height = Max(Parent.Height - ctTIInicioTopo.Height - conInicioNav.Height; If(App.Width < 760; 850; 650))`. Desktop cards share the content width; phone card row 448px total for two 214px cards + 20px gap, with the existing card internals retained.
- Preserve existing full labels; phone title is 24px/86px and desktop 30px/56px; body subtitle 12px and wraps within content width.
- Set vertical text parents `ctTIInicioConteudo`, `ctTIInicioNovo`, and `ctTIInicioAcompanhar` to `LayoutAlignItems.Stretch`; do not change their child order. The existing two-card row has exactly two substantive children; the dashboard row has two. At `<760`, the cards stack and the dashboard row stacks; all 48px ClassicButtons retain full parent width.

## Controls to Add
Add `conInicioNav` AutoLayout, `lblInicioBrand`, and six ModernButtons (`btnInicioNavHome`, `btnInicioNavNew`, `btnInicioNavAdmin`, `btnInicioNavUser`, `btnInicioNavDashboard`, `btnInicioNavPreview`) following the shared nav pattern. Do not duplicate existing card actions; card buttons remain the primary entry points. The sixth label is `Prévia estática`.

## Controls to Remove
None.

## Properties to Update
- Existing background/header/card/text/button fills and text colors -> centralized `varTemaEFE` fields per Changes item 1.
- `btnTIInicioNovo.OnSelect` -> `=Navigate(tlEnviarTicket; ScreenTransition.Fade)`.
- `btnTIInicioChamados.OnSelect` -> `=If(isAdmin; Navigate(tlTicketsAdmin; ScreenTransition.Fade); Navigate(tlTicketsUser; ScreenTransition.Fade))`.
- `btnTIInicioDashboard.OnSelect` -> `=Navigate(tlDashboard; ScreenTransition.Fade)`.
- Existing screen/root sizes and any missing `LayoutMinWidth`/`LayoutMinHeight` -> shared exact root formulas. Preserve other current target structure.

## Controls
- Preserve existing names: `ctTIInicio`, `ctTIInicioTopo`, `lblTIInicioMarca`, `lblTIInicioPessoa`, `ctTIInicioConteudo`, `lblTIInicioTitulo`, `lblTIInicioSubtitulo`, `ctTIInicioAcoes`, `ctTIInicioNovo`, `lblTIInicioNovoTitulo`, `lblTIInicioNovoTexto`, `btnTIInicioNovo`, `ctTIInicioAcompanhar`, `lblTIInicioAcompanharTitulo`, `lblTIInicioAcompanharTexto`, `btnTIInicioChamados`, `ctTIInicioDash`, `lblTIInicioPainelTexto`, `btnTIInicioDashboard`.
- Add unique nav names: `conInicioNav`, `lblInicioBrand`, `btnInicioNavHome`, `btnInicioNavNew`, `btnInicioNavAdmin`, `btnInicioNavUser`, `btnInicioNavDashboard`, `btnInicioNavPreview`.

## Required Actions
| Action | Preconditions | Entry point and event | Source and stable ID | Transition and postcondition | Mutation write set | Receipt proof set | Observer and evidence |
|--------|---------------|-----------------------|----------------------|------------------------------|--------------------|-------------------|-----------------------|
| Open ticket form | Welcome screen visible | `btnTIInicioNovo.OnSelect` | Screen object name; no record | Navigate to `tlEnviarTicket` | N/A | N/A | Form screen title appears |
| Open role queue | Welcome screen visible; existing `isAdmin` value | `btnTIInicioChamados.OnSelect` | Screen object name; no record | Navigate to admin queue when `isAdmin`, otherwise user queue | N/A | N/A | Correct destination heading is visible |
| Open dashboard | Welcome screen visible | `btnTIInicioDashboard.OnSelect` | Screen object name; no record | Navigate to `tlDashboard` | N/A | N/A | Dashboard placeholder appears |
| Open static confirmation preview | Welcome screen visible | `btnInicioNavPreview.OnSelect` (`Prévia estática`) | Screen object name | Navigate to `tlChamadoAberto` | N/A | N/A | Static preview says no ticket was created |
| Shared screen navigation, if added | Welcome screen visible | Screen nav ModernButton `OnSelect` | Screen name | Direct `Navigate(...)` to named destination | N/A | N/A | Destination screen and current-screen style |

## Functional Test Scenarios
| Scenario | Given | When | Then | Evidence surface | Boundary or negative case |
|----------|-------|------|------|------------------|---------------------------|
| Nav-form | `tlBoaVindas` visible | Select `btnTIInicioNovo` | `tlEnviarTicket` is current screen | Form screen heading | None |
| Nav-role-queue | Current `isAdmin` exists from preserved OnStart | Select `btnTIInicioChamados` | Admin → `tlTicketsAdmin`; non-admin → `tlTicketsUser` | Destination title and role wording | If `isAdmin` is unavailable, do not claim queue routing; use static role notice |
| Nav-dashboard | Welcome screen visible | Select `btnTIInicioDashboard` | `tlDashboard` is current screen | Dashboard heading and no-live-data notice | No live metric or external connection is implied |
| Nav-confirm-preview | Welcome screen visible | Select `btnInicioNavPreview` (`Prévia estática`) | `tlChamadoAberto` is current screen; no ticket submission is implied | Static-preview card says no ticket was created | Preview is reachable independently and is not a submit success |
| Theme-welcome | Existing screen is resized from desktop to phone | Inspect visual structure | Existing cards and copy remain; institutional palette is visible and the scrollable root keeps all content reachable without horizontal overflow | Header, nav and card surfaces | No section or welcome affordance is removed |

## Relevant Data Source Schemas
None.

## Relevant API Details
None. Preserve current `User().FullName` and `isAdmin` only as already-target bindings; do not restore BASE connector calls.

## Required Variants
- `GroupContainer` -> `AutoLayout` (root and new nav pattern).

## Control Definitions
- `GroupContainer` creation keywords: `Control: GroupContainer`; required `Variant: AutoLayout`. Complete valid input property names: `BorderColor`, `BorderStyle`, `BorderThickness`, `ContentLanguage`, `DropShadow`, `EnableChildFocus`, `Fill`, `Height`, `RadiusBottomLeft`, `RadiusBottomRight`, `RadiusTopLeft`, `RadiusTopRight`, `Visible`, `Width`, `X`, `Y`; AutoLayout additions: `LayoutAlignItems`, `LayoutDirection`, `LayoutGap`, `LayoutJustifyContent`, `LayoutOverflowX`, `LayoutOverflowY`, `LayoutWrap`, `PaddingBottom`, `PaddingLeft`, `PaddingRight`, `PaddingTop`; child-of-AutoLayout additions: `AlignInContainer`, `FillPortions`, `LayoutMaxHeight`, `LayoutMaxWidth`, `LayoutMinHeight`, `LayoutMinWidth`. Enums set: `LayoutDirection` (Enum name `LayoutDirection`; literals `=LayoutDirection.Vertical`, `=LayoutDirection.Horizontal`), `LayoutAlignItems` (Enum name `LayoutAlignItems`; literals `=LayoutAlignItems.Center`, `=LayoutAlignItems.Stretch`), `LayoutOverflowY` (Enum name `LayoutOverflow`; literal `=LayoutOverflow.Scroll`), `DropShadow` (Enum name `DropShadow`; literal `=DropShadow.None`). No other GroupContainer enum is planned.
- `Label` creation keyword: `Control: Label`. Complete valid input property names: `Align`, `AutoHeight`, `BorderColor`, `BorderStyle`, `BorderThickness`, `Color`, `ContentLanguage`, `DisabledBorderColor`, `DisabledColor`, `DisabledFill`, `DisplayMode`, `Fill`, `FocusedBorderColor`, `FocusedBorderThickness`, `Font`, `FontWeight`, `Height`, `HoverBorderColor`, `HoverColor`, `HoverFill`, `Italic`, `LineHeight`, `Live`, `OnSelect`, `Overflow`, `PaddingBottom`, `PaddingLeft`, `PaddingRight`, `PaddingTop`, `PressedBorderColor`, `PressedColor`, `PressedFill`, `Role`, `Size`, `Strikethrough`, `TabIndex`, `Text`, `Tooltip`, `Underline`, `VerticalAlign`, `Visible`, `Width`, `Wrap`, `X`, `Y`; child-of-AutoLayout additions: `AlignInContainer`, `FillPortions`, `LayoutMaxHeight`, `LayoutMaxWidth`, `LayoutMinHeight`, `LayoutMinWidth`. Enums set: `Align` (Enum name `Align`; literals `=Align.Left`, `=Align.Right`), `Font` (Enum name `Font`; literal `=Font.'Segoe UI'`), `FontWeight` (Enum name `FontWeight`; literals `=FontWeight.Bold`, `=FontWeight.Semibold`). No other Label enum is planned.
- `Classic/Button` creation keyword: `Control: Classic/Button`. Complete valid input property names: `Align`, `AutoDisableOnSelect`, `BorderColor`, `BorderStyle`, `BorderThickness`, `Color`, `ContentLanguage`, `DisabledBorderColor`, `DisabledColor`, `DisabledFill`, `DisplayMode`, `Fill`, `FocusedBorderColor`, `FocusedBorderThickness`, `Font`, `FontWeight`, `Height`, `HoverBorderColor`, `HoverColor`, `HoverFill`, `Italic`, `OnSelect`, `PaddingBottom`, `PaddingLeft`, `PaddingRight`, `PaddingTop`, `PressedBorderColor`, `PressedColor`, `PressedFill`, `RadiusBottomLeft`, `RadiusBottomRight`, `RadiusTopLeft`, `RadiusTopRight`, `Size`, `Strikethrough`, `TabIndex`, `Text`, `Tooltip`, `Underline`, `VerticalAlign`, `Visible`, `Width`, `X`, `Y`; child-of-AutoLayout additions: `AlignInContainer`, `FillPortions`, `LayoutMaxHeight`, `LayoutMaxWidth`, `LayoutMinHeight`, `LayoutMinWidth`. Enum set: `Font` (Enum name `Font`; literal `=Font.'Segoe UI'`). No other Classic/Button enum is planned.
- `ModernButton` creation keyword: `Control: ModernButton`. Complete valid input property names: `AccessibleLabel`, `Align`, `Appearance`, `BasePaletteColor`, `BorderColor`, `BorderStyle`, `BorderThickness`, `Color`, `ContentLanguage`, `DisplayMode`, `Font`, `FontWeight`, `Height`, `Icon`, `IconRotation`, `IconStyle`, `Italic`, `Layout`, `OnSelect`, `PaddingBottom`, `PaddingLeft`, `PaddingRight`, `PaddingTop`, `RadiusBottomLeft`, `RadiusBottomRight`, `RadiusTopLeft`, `RadiusTopRight`, `Size`, `Strikethrough`, `Text`, `Tooltip`, `Underline`, `VerticalAlign`, `Visible`, `Width`, `X`, `Y`; child-of-AutoLayout additions: `AlignInContainer`, `FillPortions`, `LayoutMaxHeight`, `LayoutMaxWidth`, `LayoutMinHeight`, `LayoutMinWidth`. Enums set: `Appearance` (Enum name `ButtonAppearance`; literals `=ButtonAppearance.Primary`, `=ButtonAppearance.Secondary`), `DisplayMode` (Enum name `DisplayMode`; literals `=DisplayMode.Edit`, `=DisplayMode.Disabled`), `Font` (Enum name `Font`; literal `=Font.'Segoe UI'`), `FontWeight` (Enum name `FontWeight`; literal `=FontWeight.Semibold`), `Layout` (Enum name `ButtonLayout`; literal `=ButtonLayout.TextOnly`). No other ModernButton enum is planned.
Existing `ctTI...`/`lblTI...` controls retain their current GroupContainer, Label, and Classic/Button types; the added `conInicioNav` is GroupContainer `AutoLayout`, `lblInicioBrand` is Label, and all `btnInicioNav...` controls are ModernButton.
