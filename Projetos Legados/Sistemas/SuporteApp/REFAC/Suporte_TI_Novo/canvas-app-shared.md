# Canvas App Shared Plan

## Aesthetic Direction
- Palette: institutional EFE burgundy/red on neutral warm-gray surfaces; retain the existing target welcome layout and its understated card composition.
- Primary dark: `varTemaEFE.Vinho = RGBA(89;0;0;1)`
- Primary action: `varTemaEFE.Primaria = RGBA(164;38;44;1)`
- Secondary accent: `varTemaEFE.Bordo = RGBA(143;30;30;1)`
- Page background: `varTemaEFE.Fundo = RGBA(234;234;234;1)`
- Surface: `varTemaEFE.Card = RGBA(255;255;255;1)`
- Soft selection/surface: `varTemaEFE.FundoSuave = RGBA(250;244;244;1)`
- Title: `varTemaEFE.Titulo = RGBA(25;25;25;1)`
- Body: `varTemaEFE.Texto = RGBA(51;51;51;1)`
- Secondary text: `varTemaEFE.TextoSecundario = RGBA(119;119;119;1)`
- Border: `varTemaEFE.Borda = RGBA(232;215;215;1)`
- Typography: Segoe UI. Main title 24–30px bold, section title 16–18px semibold, body 12–15px regular, caption 11–12px.

## Visual Contract
- Keep the target `tlBoaVindas` content order and existing welcome/card wording. Change only the palette and required responsive root sizing/scroll behavior if needed.
- Pages use `Fundo`; header bands use `Vinho` with white text; card surfaces use `Card` with `Borda`; primary action uses `Primaria` with white foreground; secondary controls use `FundoSuave` with `Vinho`/`Texto`.
- No dark-on-dark text. Every colored surface explicitly sets contrast-appropriate text color.
- Shared action disclaimer: `Demonstração estática — nenhuma alteração será salva.` Keep it adjacent to mock-only buttons or fields.
- Buttons named as backend actions are disabled or plainly marked “(demonstração)”; no icon-only action buttons.

## Layout Strategy
- Responsive breakpoints: 640px phone; 1024px tablet. Derive responsive formulas directly from `App.Width`, `Parent.Width`, or `Self.Width`; do not initialize layout state in `OnVisible`.
- Every nonblank screen has one sole root `GroupContainer` AutoLayout under `Children`, exact `Width: =Parent.Width`, `Height: =Parent.Height`, `LayoutMinWidth: =0`, `LayoutMinHeight: =0`, vertical direction, and `LayoutOverflowY: =LayoutOverflow.Scroll`. All visible sections are nested beneath that root.
- Use AutoLayout for all responsive containers. Rows wrap (`LayoutWrap: =true`) or stack using `If(Parent.Width < 640, LayoutDirection.Vertical, LayoutDirection.Horizontal)`. All interactive-size visuals, even disabled, remain at least 44px tall.
- Keep each field label and corresponding input in a vertical field container before any row stack. Text containers use `LayoutAlignItems: =LayoutAlignItems.Stretch`.
- At widths below 1024px, repeated navigation stacks vertically; below 640px the same full-width stack remains. Substantive content cards stack; status categories stack; action summaries use vertical card layout. Avoid clipped horizontal tables.
- Desktop content max-width 1160px; tablet/phone full available width with responsive gutters (40px desktop, 20px below 760px), matching target home screen.
- For bounded sample galleries, size to all sample rows with source count and rely on root scroll; no nested gallery scroll. Use explicit template height sufficient for identity, summary, category/status and mock-only note.

## Named State
- Existing target state remains `varUsuarioAtual` and `isAdmin` set by existing `App.OnStart`.
- Add only centralized `varTemaEFE` in `App.OnStart`, using the ten exact palette fields. No mock collection, source, backend variable, or invented ticket ID.
- Existing target welcome screen's user name and role-dependent card copy may continue reading existing `User().FullName` / `isAdmin`; do not alter existing initialization semantics.

## Control Naming
- Control names are unique across the full app. Use the dispatch prefix plus conventional abbreviation: `conInicioRoot`, `btnEnviarSubmit`, `lblAdminTitle`, `conMeusDemoTicket01`, etc.
- Repeated navigation is a pattern instantiated under the unique screen prefix; never reuse literal control names.
- Nav naming pattern: `con<Prefix>Nav`, `lbl<Prefix>Brand`, `btn<Prefix>NavHome`, `btn<Prefix>NavNew`, `btn<Prefix>NavAdmin`, `btn<Prefix>NavUser`, `btn<Prefix>NavDashboard`, `btn<Prefix>NavPreview`. Each actual name substitutes the dispatch prefix; each button uses its text as the visible label.
- Retain the target welcome screen's existing `ctTI...` names to preserve its structure. New controls on that screen use `Inicio` prefix.

## Cross-Screen Contracts
- Repeated navigation destinations and order: `Início` → `tlBoaVindas`; `Abrir chamado` → `tlEnviarTicket`; `Gerenciar chamados` → `tlTicketsAdmin`; `Meus chamados` → `tlTicketsUser`; `Dashboard` → `tlDashboard`; `Prévia estática` → `tlChamadoAberto`. The final item is an explicit static-preview route and is not evidence that a ticket was submitted. `Screen1` remains intentionally absent from navigation.
- Each ModernButton uses direct `OnSelect: =Navigate(<screen>; ScreenTransition.Fade)`. On home, role-specific queue destination is the appropriate existing `isAdmin` branch. `ModernButton` has no `Fill` input property: approximate the requested current/non-current surface using supported `Appearance` plus exact `BasePaletteColor`, and set foreground `Color` explicitly. Current screen: `Appearance: =ButtonAppearance.Primary`, `BasePaletteColor: =varTemaEFE.Vinho`, `Color: =varTemaEFE.Card`. Non-current: `Appearance: =ButtonAppearance.Secondary`, `BasePaletteColor: =varTemaEFE.FundoSuave`, `Color: =varTemaEFE.Vinho`. This is the documented, control-supported approximation; do not write `Fill` on ModernButton.
- Pattern values: brand string `SUPORTE TI`; responsive breakpoint `App.Width < 1024`; `LayoutDirection: =If(App.Width < 1024; LayoutDirection.Vertical; LayoutDirection.Horizontal)`; `LayoutAlignItems: =LayoutAlignItems.Center`; horizontal padding left/right 40px, phone padding left/right 20px, top/bottom padding 16px; gap 8px; `LayoutWrap: =false`; height `=If(App.Width < 1024; 372; 76)`; `FillPortions: =0`. Exact `LayoutMinWidth` / `Width` formulas in order: brand `=If(App.Width < 1024; Parent.Width - Parent.PaddingLeft - Parent.PaddingRight; 140)`; Home `=If(App.Width < 1024; Parent.Width - Parent.PaddingLeft - Parent.PaddingRight; 90)`; New `=If(App.Width < 1024; Parent.Width - Parent.PaddingLeft - Parent.PaddingRight; 120)`; Admin `=If(App.Width < 1024; Parent.Width - Parent.PaddingLeft - Parent.PaddingRight; 145)`; User `=If(App.Width < 1024; Parent.Width - Parent.PaddingLeft - Parent.PaddingRight; 115)`; Dashboard `=If(App.Width < 1024; Parent.Width - Parent.PaddingLeft - Parent.PaddingRight; 100)`; Preview `=If(App.Width < 1024; Parent.Width - Parent.PaddingLeft - Parent.PaddingRight; 120)`. Horizontal desktop budget: 140+90+120+145+115+100+120 + six 8px gaps + 80px horizontal padding = 958px, within the 1024px breakpoint width; at wider widths it remains within the 1160px content maximum. Vertical tablet/phone budget: brand 28px + six 8px gaps + six 44px buttons + 32px vertical padding = 372px; the nav section is content-height and the root scrolls. The current/non-current formulas above are identical on every screen except which destination is current.
- `ModernTabList` is not used: navigation goes between separate screen files. No fake record detail screen is added; row detail actions remain explicitly disabled/static.

## YAML Conventions
- Formula values start with `=`; multiline formulas use `|-` and put `=` on the first content line.
- Use the target app locale's semicolon separators for Power Fx and decimal comma only when required by locale.
- Quote any YAML scalar containing `: ` and quote Power Fx record literals as needed.
- Planned control types and required creation keywords: `GroupContainer` with `Variant: AutoLayout`, `Label` where already planned without an AccessibleLabel requirement, `ModernText` (`Control: ModernText`) for the content text controls in `tlTicketsUser` and `tlDashboard` that require accessible names, `Classic/Button` on the existing welcome screen, and `ModernButton` for screen navigation and disabled mock actions. `Label` does not expose `AccessibleLabel`; do not assign that property to a Label. Retain the descriptive `lbl...` control names when using ModernText, and set each `AccessibleLabel` to the exact full visible `Text` value specified in the relevant screen brief. The ModernText screen briefs list the supported input properties and enum names/literals used there. `ModernButton` does not expose `Fill`; the exact supported styling approximation is documented above. Per-screen briefs include complete input-property-name lists and enum names/literals for properties they set.
- Do not embed BASE backend formulas, `GET_*` flows, SharePoint table references, Office 365 profile lookups, Power BI iframe links, or BASE component references.
- `Screen1` remains intentionally blank; it is the only screen with no root container/children.
