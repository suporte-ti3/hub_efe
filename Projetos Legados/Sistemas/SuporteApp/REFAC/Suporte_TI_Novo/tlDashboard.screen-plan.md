# Screen Plan: tlDashboard

## Assignment
- Action: Create
- Target file: `C:\Users\YsaakLupino\Documents\GitHub\automacoes_grupoefe\Sistemas\SuporteApp\REFAC\Suporte_TI_Novo\tlDashboard.pa.yaml`
- YAML key: tlDashboard
- Control name prefix: Painel

## Specification
- Purpose: Retain the BASE dashboard intent (`Dashboard interno - Grupo EFE`) without embedding the BASE Power BI URL or fabricating data.
- Layout: shared root and navigation; header `Dashboard interno - Grupo EFE`; simple central card with `Painel de indicadores do suporte` and prominent `Dados não conectados nesta prévia.`; explanatory text that no live metrics are available. No charts, KPI numbers, iframe, web viewer, fake metrics, or external connector.
- Narrow-width layout: centered responsive card full width with 20px gutters under 760px; text wraps; root scrolls. No fixed-height content beyond fit budget.
- Responsive budget: shared nav is 76px desktop / 372px below 1024. The dashboard placeholder is a single vertical card 300px desktop / 360px phone (20px phone side gutters); title 44px, section heading 32px, no-data notice 64px, explanatory text 88px, plus gaps and 24px inner padding. The root scrolls; no charts, grids, or horizontal content rows.
- Palette and type hierarchy per shared plan; no custom HTML.
- Navigation: shared nav with Dashboard current and the six destinations in shared order.
- State/data: none.
- Accessibility and static-only notice: use `ModernText` for every content text control named `lblPainel...` below; keep those exact descriptive names. Give each the exact full visible `Text` as its `AccessibleLabel`. The card remains a static-only preview: no data source is queried and no live metrics are claimed.

## Controls
- Shared prefix instances: `conPainelRoot`, `conPainelNav`, `lblPainelBrand`, `btnPainelNavHome`, `btnPainelNavNew`, `btnPainelNavAdmin`, `btnPainelNavUser`, `btnPainelNavDashboard`, `btnPainelNavPreview`.
- Dashboard placeholder: `lblPainelTitle`, `lblPainelSectionTitle`, `conPainelNoData`, `lblPainelNoDataNotice`, `lblPainelNoDataDetail`.

## Accessible Text Values
Each value below is both the visible `Text` and the exact `AccessibleLabel` for that `ModernText` control. `lblPainelBrand` is the shared brand string. Keep navigation buttons, destinations, order, and current-screen styling unchanged.

| Control | Exact `Text` and `AccessibleLabel` |
|---------|------------------------------------|
| `lblPainelBrand` | `SUPORTE TI` |
| `lblPainelTitle` | `Dashboard interno - Grupo EFE` |
| `lblPainelSectionTitle` | `Painel de indicadores do suporte` |
| `lblPainelNoDataNotice` | `Dados não conectados nesta prévia.` |
| `lblPainelNoDataDetail` | `Esta demonstração estática não consulta fontes de dados e não apresenta métricas ao vivo.` |

## Required Actions
| Action | Preconditions | Entry point and event | Source and stable ID | Transition and postcondition | Mutation write set | Receipt proof set | Observer and evidence |
|--------|---------------|-----------------------|----------------------|------------------------------|--------------------|-------------------|-----------------------|
| View dashboard placeholder | Dashboard screen loaded | Static informational card | N/A | No data is read or calculated | N/A | N/A | No-live-data notice visible |
| Navigate | Dashboard loaded | Shared ModernButton nav | Screen name | Direct Navigate to destination | N/A | N/A | Target title and current nav style |
| Open static confirmation preview | Dashboard loaded | `btnPainelNavPreview.OnSelect` (`Prévia estática`) | Screen name | Direct navigation to `tlChamadoAberto` | N/A | N/A | No-ticket-created preview message |

## Functional Test Scenarios
| Scenario | Given | When | Then | Evidence surface | Boundary or negative case |
|----------|-------|------|------|------------------|---------------------------|
| Dashboard-no-source | Target has no discovered sources/APIs | Open `tlDashboard` | Dashboard intent remains visible and explicitly states no live metrics are connected | Placeholder card | No Power BI iframe or fabricated metrics |
| Dashboard-phone | Viewport 390px | Inspect dashboard | Full notice and heading fit/wrap; palette foregrounds remain readable | Root card | No horizontal overflow |
| Dashboard-nav | Dashboard visible | Choose `Início` | `tlBoaVindas` is shown | Welcome title | All other nav destinations follow their named target |
| Nav-confirm-preview | Dashboard visible | Select `btnPainelNavPreview` (`Prévia estática`) | Current screen becomes `tlChamadoAberto` without implying submission | Static-preview card says no ticket was created | Preview route is distinct from ticket submit |

## Relevant Data Source Schemas
None.

## Relevant API Details
None. BASE CodeComponent IFrame and Power BI URL are excluded.

## Required Variants
- `GroupContainer` -> `AutoLayout`.

## Control Definitions
- `GroupContainer` creation keywords: `Control: GroupContainer`; required `Variant: AutoLayout`. Complete valid input property names: `BorderColor`, `BorderStyle`, `BorderThickness`, `ContentLanguage`, `DropShadow`, `EnableChildFocus`, `Fill`, `Height`, `RadiusBottomLeft`, `RadiusBottomRight`, `RadiusTopLeft`, `RadiusTopRight`, `Visible`, `Width`, `X`, `Y`; AutoLayout additions: `LayoutAlignItems`, `LayoutDirection`, `LayoutGap`, `LayoutJustifyContent`, `LayoutOverflowX`, `LayoutOverflowY`, `LayoutWrap`, `PaddingBottom`, `PaddingLeft`, `PaddingRight`, `PaddingTop`; child-of-AutoLayout additions: `AlignInContainer`, `FillPortions`, `LayoutMaxHeight`, `LayoutMaxWidth`, `LayoutMinHeight`, `LayoutMinWidth`. Enums set: `LayoutDirection` (Enum name `LayoutDirection`; literals `=LayoutDirection.Vertical`, `=LayoutDirection.Horizontal`), `LayoutAlignItems` (Enum name `LayoutAlignItems`; literal `=LayoutAlignItems.Stretch`), `LayoutOverflowY` (Enum name `LayoutOverflow`; literal `=LayoutOverflow.Scroll`), `DropShadow` (Enum name `DropShadow`; literal `=DropShadow.None`).
- `ModernText` creation keyword: `Control: ModernText`. Complete relevant input property names confirmed for this screen: `AccessibleLabel`, `Text`, `Color`, `Font`, `FontWeight`, `Size`, `Height`, `Width`, `Wrap`, `PaddingBottom`, `PaddingLeft`, `PaddingRight`, `PaddingTop`; child-of-AutoLayout additions: `AlignInContainer`, `FillPortions`, `LayoutMaxHeight`, `LayoutMaxWidth`, `LayoutMinHeight`, `LayoutMinWidth`. Enum properties set: `Font` (Enum name `Font`; literal `=Font.'Segoe UI'`), `FontWeight` (Enum name `FontWeight`; literals `=FontWeight.Bold`, `=FontWeight.Semibold`). Use the exact text/accessibility values in `## Accessible Text Values`; do not set unsupported Label-only properties such as `Align`, `AutoHeight`, or `VerticalAlign`.
- `ModernButton` creation keyword: `Control: ModernButton`. Complete valid input property names: `AccessibleLabel`, `Align`, `Appearance`, `BasePaletteColor`, `BorderColor`, `BorderStyle`, `BorderThickness`, `Color`, `ContentLanguage`, `DisplayMode`, `Font`, `FontWeight`, `Height`, `Icon`, `IconRotation`, `IconStyle`, `Italic`, `Layout`, `OnSelect`, `PaddingBottom`, `PaddingLeft`, `PaddingRight`, `PaddingTop`, `RadiusBottomLeft`, `RadiusBottomRight`, `RadiusTopLeft`, `RadiusTopRight`, `Size`, `Strikethrough`, `Text`, `Tooltip`, `Underline`, `VerticalAlign`, `Visible`, `Width`, `X`, `Y`; child-of-AutoLayout additions: `AlignInContainer`, `FillPortions`, `LayoutMaxHeight`, `LayoutMaxWidth`, `LayoutMinHeight`, `LayoutMinWidth`. Enums set: `Appearance` (Enum name `ButtonAppearance`; literals `=ButtonAppearance.Primary`, `=ButtonAppearance.Secondary`), `DisplayMode` (Enum name `DisplayMode`; literals `=DisplayMode.Edit`, `=DisplayMode.Disabled`), `Font` (Enum name `Font`; literal `=Font.'Segoe UI'`), `FontWeight` (Enum name `FontWeight`; literal `=FontWeight.Semibold`), `Layout` (Enum name `ButtonLayout`; literal `=ButtonLayout.TextOnly`).
- All `conPainel...` instances are `GroupContainer` with `Variant: AutoLayout`; all `lblPainel...` instances named above are `ModernText`; all `btnPainel...` are `ModernButton`. Keep the existing navigation ModernButtons and their direct `Navigate(...)` actions unchanged.
No `HtmlViewer`, `CodeComponent`, chart, or source-backed visual is planned.
