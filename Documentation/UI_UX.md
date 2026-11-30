# PENNYWISE — UI/UX Design System

**Document:** `UI_UX.md`  
**Version:** 1.0  
**Status:** Initial design specification  
**Product:** Pennywise — Personal Financial Intelligence Platform  
**Platform:** Responsive web application  
**Languages:** Bahasa Indonesia and English  
**Visual direction:** 8-bit retro RPG / pixel-art interface

---

## 1. Design Vision

Pennywise uses an **8-bit retro RPG** visual identity to make personal and household finance feel approachable, engaging, and understandable.

The interface takes inspiration from classic pixel-art role-playing games: status screens, inventory menus, quests, maps, progress bars, and character-style guidance. These metaphors are used as visual language only. Pennywise remains a serious financial management product, and financial information must always be clear, accurate, accessible, and easy to interpret.

### Design statement

> Make money management feel like progressing through a game, without turning financial decisions into a game of chance.

### Design principles

1. **Clarity before decoration** — balances, dates, and financial values must be immediately readable.
2. **Pixel-inspired, not pixel-obstructed** — use pixel art for icons, illustrations, and accents; use readable typography for data and longer text.
3. **Progress without pressure** — goals and achievements should encourage users without shaming them.
4. **Consistent game metaphors** — use the same metaphor for the same feature throughout the product.
5. **Accessible by default** — support keyboard navigation, sufficient contrast, reduced motion, and responsive layouts.
6. **Trustworthy financial UX** — no misleading animations, fake urgency, random rewards, or manipulative streak mechanics.

---

## 2. Brand and Product Language

### Product identity

- **Product name:** PENNYWISE
- **Product category:** Personal Financial Intelligence
- **Tagline:** *Know your money. Understand your behavior. Shape your future.*
- **Short descriptor:** A smarter way to track, understand, and improve your financial habits.

### Optional game-inspired microcopy

| Standard finance term | Pennywise UI label | Usage |
|---|---|---|
| Dashboard | Status Screen | Main overview page |
| Account balance | Gold Balance / Balance | Only as a decorative label; always show real currency |
| Savings goal | Quest / Savings Quest | Goal progress |
| Budget | Spending Limit / Budget Quest | Budget planning |
| Transactions | Activity Log | Transaction history |
| Categories | Inventory Categories | Category navigation, not transaction data model |
| Analytics | Stats / Financial Stats | Charts and analysis |
| Insights | Advisor Notes | Explanations and recommendations |
| Import | Import Records | File import flow |
| Workspace | Realm / Workspace | Workspace switcher; prefer “Workspace” in critical controls |

Avoid replacing every standard term with fantasy language. Use familiar finance terms in page titles, forms, tables, confirmations, and accessibility labels. Game-inspired terms may appear as secondary labels.

---

## 3. Visual Direction

### Overall style

- Classic 8-bit / 16-bit pixel-art influence.
- Compact, structured panels inspired by RPG status screens.
- Clear rectangular containers and deliberate pixel borders.
- Limited color palette with strong semantic meaning.
- Pixel-art illustrations for empty states, achievements, and onboarding.
- Subtle texture only in decorative areas; never behind dense financial data.

### Visual balance

Recommended ratio:
- 75–85% functional UI and readable data.
- 10–20% pixel-art details and decorative elements.
- 5% playful copy or achievements.

Do not use pixel fonts for long paragraphs, transaction descriptions, numeric tables, or legal/privacy content.

---

## 4. Color System

The default theme is a dark retro interface. A light theme may be added later, but the initial implementation should establish the dark theme consistently.

### Core palette

| Token | Hex | Purpose |
|---|---|---|
| `color-bg` | `#101B2D` | Main application background |
| `color-surface` | `#192840` | Cards and panels |
| `color-surface-raised` | `#223652` | Raised panels, menus |
| `color-border` | `#456080` | Pixel borders and separators |
| `color-primary` | `#3978D8` | Primary actions and selected states |
| `color-success` | `#62C7A5` | Positive cash flow, completed goals |
| `color-warning` | `#F2B84B` | Budget warnings and attention |
| `color-danger` | `#E45B61` | Expenses, destructive actions, errors |
| `color-text` | `#F4F1DE` | Main text |
| `color-text-muted` | `#A7B7CF` | Secondary text |
| `color-info` | `#78B7E8` | Informational states |
| `color-purple` | `#A78BDA` | Secondary data series or special labels |

### Semantic rules

- Green indicates positive or completed states, not generic decoration.
- Red indicates expense outflow, destructive actions, or errors. Do not imply that ordinary spending is morally bad.
- Yellow indicates caution, approaching budget limits, or attention.
- Blue is the primary interaction color.
- Purple is reserved for secondary analytics or optional achievement accents.
- Never rely on color alone; pair status colors with text, icons, or patterns.

### Example CSS variables

```css
:root {
  color-scheme: dark;
  --color-bg: #101B2D;
  --color-surface: #192840;
  --color-surface-raised: #223652;
  --color-border: #456080;
  --color-primary: #3978D8;
  --color-success: #62C7A5;
  --color-warning: #F2B84B;
  --color-danger: #E45B61;
  --color-text: #F4F1DE;
  --color-text-muted: #A7B7CF;
  --color-info: #78B7E8;
  --color-purple: #A78BDA;
}
```

---

## 5. Typography

Use two complementary font roles.

### UI and body font
- Preferred: **Plus Jakarta Sans**
- Fallback: `Inter`, system sans-serif
- Use for navigation, body text, forms, labels, tables, and financial values.

### Pixel display font
- Suggested: **Press Start 2P** or a similarly legible pixel display font.
- Use sparingly for small decorative headings, level labels, badges, or tiny game-style accents.
- Do not use for body copy, long headings, transaction data, or large currency values.

### Type scale

| Role | Suggested size | Weight |
|---|---:|---|
| Display title | 28–36 px | 700 |
| Page title | 24–28 px | 700 |
| Section heading | 18–20 px | 700 |
| Card heading | 14–16 px | 700 |
| Body | 14–16 px | 400–500 |
| Supporting text | 12–13 px | 400 |
| Pixel label | 9–11 px | 400 |

Financial amounts should use tabular numerals where supported:

```css
.financial-value {
  font-variant-numeric: tabular-nums;
  font-family: "Plus Jakarta Sans", Inter, sans-serif;
  font-weight: 700;
}
```

---

## 6. Pixel Border, Shape, and Spacing

### Borders

- Use 1–2 px borders for standard cards.
- Use stepped or pixel-corner borders only for prominent panels, dialogs, and achievement cards.
- Avoid excessive nested borders.
- Use a visible focus outline for keyboard navigation.

### Radius

The visual language should feel squared-off:
- Standard card: 4–8 px.
- Input and button: 4–6 px.
- Modal: 6–8 px.
- Avoid highly rounded, pill-shaped cards except for small status chips.

### Spacing

Use a consistent 4 px base spacing scale:
- 4 px: micro spacing.
- 8 px: compact spacing.
- 12 px: control spacing.
- 16 px: standard component spacing.
- 24 px: section spacing.
- 32 px: page section spacing.

### Shadows

Prefer hard, subtle offset shadows over blurred neumorphic shadows. Shadows must not reduce contrast or make panels look disabled.

---

## 7. Iconography and Pixel Art

### Icon rules

- Use a consistent pixel-art icon family where possible.
- Standard functional icons may use a consistent outline icon set if pixel equivalents are unclear.
- Do not mix multiple unrelated icon styles within one screen.
- Icons must have text labels or accessible names when meaning is not obvious.

### Suggested icon concepts

| Feature | Icon concept |
|---|---|
| Dashboard | Pixel castle / status panel |
| Income | Coin pouch / upward arrow |
| Expense | Coin leaving wallet / downward arrow |
| Savings | Treasure chest |
| Budget | Shield / meter |
| Transactions | Ledger / scroll |
| Analytics | Pixel chart |
| Household | Small pixel house |
| Import | Chest with upload arrow |
| Settings | Pixel gear |
| Insights | Advisor / speech bubble |

Use original or properly licensed assets. Keep asset files organized under `frontend/public/assets/pixel/` and record source/license details in `ASSETS.md` if third-party assets are used.

---

## 8. Application Layout

### Desktop layout

Recommended structure:
- Left sidebar: 220–248 px.
- Main content: flexible width.
- Optional right insight rail: 280–320 px on selected dashboard layouts only.
- Top bar: workspace switcher, period selector, language switcher, profile menu.

### Navigation

1. Status Screen (Dashboard)
2. Transactions
3. Budgets
4. Savings Quests
5. Financial Stats
6. Advisor Notes (Insights)
7. Import Records
8. Workspace Settings

Do not hide important finance features behind game-like menus. Navigation must remain conventional and predictable.

### Responsive behavior

- Desktop: persistent sidebar.
- Tablet: collapsible sidebar or compact navigation.
- Mobile: bottom navigation for the 4–5 most important destinations, with remaining pages in a clearly labeled More menu.
- Tables should become stacked transaction cards or horizontally scrollable data tables with clear affordances.
- Import mapping must remain usable on narrow screens.

---

## 9. Key Screen Specifications

### 9.1 Dashboard — Status Screen

Purpose: provide a quick and accurate overview of the selected workspace and period.

Required components:
- Workspace switcher (Personal / Household).
- Date or month selector.
- Total income.
- Total expenses.
- Remaining cash flow / net cash flow.
- Savings-rate indicator, with a tooltip explaining its formula.
- Income vs. expense trend.
- Expense category breakdown.
- Budget utilization.
- Savings-goal progress.
- A small number of explainable insights.

Suggested layout:

```text
+-----------------------------------------------------------+
| PENNYWISE              Workspace   Month   Language  User |
+-------------------+---------------------------------------+
| Status Screen     | FINANCIAL STATUS                      |
| Transactions      | +-------------+ +-------------------+ |
| Budgets           | | Income      | | Expenses          | |
| Savings Quests    | | Rp ...      | | Rp ...            | |
| Financial Stats   | +-------------+ +-------------------+ |
| Advisor Notes     |                                       |
| Import Records    | [Income vs Expense Trend]             |
| Settings          |                                       |
|                   | [Category Breakdown] [Budget Status]  |
|                   |                                       |
|                   | [Savings Quest] [Advisor Notes]       |
+-------------------+---------------------------------------+
```

Design rules:
- Show actual currency values, not fictional game currency.
- Do not label the user's real balance as “Gold” without also showing the currency.
- Distinguish income, expenses, and net cash flow.
- Every chart includes a title, legend, period, and accessible summary.
- Avoid gamified scores that imply a universal measure of financial worth.

### 9.2 Transactions — Activity Log

Required:
- Search and filters.
- Date, description, category, account, type, amount.
- Add transaction action.
- Edit and delete actions with confirmation.
- Pagination or progressive loading.
- Clear income/expense/transfer labels.

Visual treatment:
- Use a compact ledger/table.
- Small pixel category icons are optional.
- Use real category names and readable dates.
- Expense and income colors must also have text labels or directional indicators.

### 9.3 Add Transaction

Fields:
- Transaction type: Income / Expense / Transfer.
- Amount.
- Currency.
- Date.
- Account.
- Category (not required for transfers).
- Description.
- Optional notes.

UX:
- Amount field receives initial focus only when appropriate.
- Numeric keyboard on mobile.
- Show validation inline.
- Preserve user input if validation fails.
- Confirm before destructive actions.
- Do not add playful sound effects to financial form submission.

### 9.4 Import Records

Wizard steps:
1. Select CSV/XLSX file.
2. Select sheet and header row (XLSX).
3. Map columns.
4. Preview normalized records.
5. Review invalid rows and possible duplicates.
6. Confirm import.
7. Show import summary.

Visual treatment:
- Use a pixel-art upload chest as a decorative empty-state illustration.
- Keep mapping controls conventional.
- Show row numbers and specific validation messages.
- Clearly distinguish “ready to import,” “invalid,” and “possible duplicate.”
- Never commit imported transactions without explicit confirmation.

### 9.5 Budgets

Required:
- Overall monthly budget.
- Optional category budgets.
- Used amount, remaining amount, and utilization.
- Period selection.
- Alerts at configurable thresholds.

Game-inspired treatment:
- A budget may be called a “quest” in secondary copy.
- Progress bars may resemble RPG meters.
- The primary label must remain “Budget” or “Spending Limit.”
- Reaching a budget limit should be informative, not punitive.

### 9.6 Savings Goals — Savings Quests

Required:
- Goal name.
- Target amount.
- Current allocated contributions.
- Target date.
- Progress percentage.
- Contribution history.
- Estimated required contribution per period.

Game-inspired treatment:
- Treasure chest or map illustration.
- Quest progress meter.
- Optional milestone badges.
- No randomized loot, paid boosts, or streak pressure.

### 9.7 Financial Stats

Required:
- Period comparison.
- Category spending.
- Income/expense trends.
- Spending frequency.
- Saving-rate history.
- Household vs. personal context only when user has access.

Charts:
- Use readable axes and currency labels.
- Avoid 3D charts.
- Avoid decorative chart backgrounds.
- Provide tooltips and textual summaries.
- Show missing-data gaps instead of inventing zero values.

### 9.8 Advisor Notes — Insights

Each insight should show:
- Short title.
- Observation.
- Evidence and period.
- Why it matters.
- Optional action the user can take.
- Dismiss or feedback action.

Example:
> Food spending was 14% higher than the previous month. This comparison uses recorded food-category transactions from both complete months.

Do not state causal explanations unless supported by an appropriate study. Use phrases such as “the data shows,” “may indicate,” or “consider reviewing.”

---

## 10. Components

Build reusable components with consistent states.

| Component | Required states |
|---|---|
| `AppShell` | desktop, tablet, mobile |
| `Sidebar` | expanded, collapsed, active |
| `Topbar` | default, workspace menu, profile menu |
| `MetricCard` | default, positive, warning, negative, loading |
| `PixelProgressBar` | empty, in progress, complete, over limit |
| `TransactionTable` | loading, populated, empty, error |
| `TransactionForm` | create, edit, validation error |
| `BudgetCard` | safe, approaching limit, exceeded |
| `GoalCard` | active, paused, completed |
| `InsightCard` | new, read, dismissed |
| `ImportWizard` | upload, mapping, preview, errors, complete |
| `LanguageSwitcher` | Indonesian, English |
| `ConfirmDialog` | open, submitting, error |

All components should support keyboard interaction and visible focus states.

---

## 11. Motion and Interaction

Use restrained motion:
- Short transitions for menu opening and tab changes.
- Small progress-bar transitions when values update.
- Optional subtle pixel-art animation in onboarding or empty states.
- Respect `prefers-reduced-motion`.
- Never animate rapidly changing currency values in a way that obscures the final amount.
- No flashing, forced sound, or reward mechanics that pressure users.

Suggested transition duration:
- Hover/focus: 100–150 ms.
- Panel/menu: 150–200 ms.
- Progress: 250–400 ms, only when helpful.

---

## 12. Bilingual UX

Supported locales:
- `id` — Bahasa Indonesia (default).
- `en` — English.

Requirements:
- All interface copy must come from translation dictionaries.
- Do not hard-code labels inside components.
- Use locale-aware date and number formatting.
- Currency remains explicit (e.g. `Rp1.250.000` for IDR).
- Avoid translating category IDs or database enum values.
- Ensure text expansion does not break pixel-styled buttons or navigation.

Suggested translation structure:

```text
frontend/src/i18n/
  id.json
  en.json
```

Example keys:

```json
{
  "dashboard.title": "Status Keuangan",
  "dashboard.income": "Pemasukan",
  "dashboard.expenses": "Pengeluaran",
  "dashboard.netCashFlow": "Arus Kas Bersih",
  "transactions.title": "Transaksi",
  "budgets.title": "Anggaran",
  "goals.title": "Target Tabungan",
  "insights.title": "Wawasan Keuangan"
}
```

English equivalents should be maintained in `en.json`.

---

## 13. Accessibility

- Target WCAG 2.2 AA where practical.
- Ensure text contrast meets accessible contrast requirements.
- Never use pixel fonts for small essential text.
- All controls must be keyboard accessible.
- Provide visible focus outlines.
- Charts need text summaries or accessible data tables.
- Inputs require persistent labels; placeholders are not labels.
- Status must not be communicated by color alone.
- Respect reduced-motion preferences.
- Provide sufficient touch target size on mobile (aim for at least 44 × 44 CSS px).
- Screen-reader labels must use standard finance terminology, even if visible microcopy uses RPG metaphors.

---

## 14. Empty, Loading, and Error States

### Empty state
Use small pixel-art illustrations with a clear next action.

Examples:
- No transactions: “Your ledger is empty. Add your first transaction.”
- No budget: “Set a spending limit to start tracking your budget.”
- No goal: “Create a savings goal and track your progress.”
- No history for ML: “Not enough history for a reliable forecast yet. Keep recording transactions.”

### Loading
- Use skeleton panels with stable dimensions.
- Avoid long looping pixel animations.
- Preserve layout to reduce visual shift.

### Error
- Explain what happened in plain language.
- Offer a recovery action when possible.
- Do not use jokes for financial-data errors or import failures.

---

## 15. Data Visualization Rules

- Use consistent semantic colors across all charts.
- Income and expense must be distinguishable without color alone.
- Show units and currency.
- Use appropriate scales; avoid truncated axes that exaggerate differences.
- Do not show forecast values as actual values.
- Visually distinguish historical data from forecast periods.
- Show uncertainty intervals when available and meaningful.
- Display the selected period and data coverage.
- Include a concise text summary for each key chart.

---

## 16. Responsive Breakpoints

Suggested breakpoints (adjust after testing):

| Breakpoint | Width | Layout |
|---|---:|---|
| Mobile | `< 640px` | Single column, bottom navigation |
| Tablet | `640–1023px` | Compact sidebar or drawer |
| Desktop | `>= 1024px` | Sidebar and multi-column dashboard |
| Wide desktop | `>= 1440px` | Wider content with capped max width |

Do not force desktop-style tables onto mobile screens without a usable alternative.

---

## 17. Asset Guidelines

- Prefer SVG for simple icons and interface graphics.
- Use PNG/WebP for pixel-art illustrations requiring raster detail.
- Export raster assets at 2× where appropriate for high-density screens.
- Keep decorative assets optimized; aim for under 200 KB per asset where feasible.
- Use transparent backgrounds for standalone icons.
- Keep source files and license attribution where required.
- Suggested directory:

```text
frontend/
  public/
    assets/
      pixel/
        icons/
        characters/
        empty-states/
        decorations/
```

Do not use third-party assets without checking their license and attribution requirements.

---

## 18. Implementation Priorities

### Phase 1 — Design foundation
- [ ] Establish color tokens and CSS variables.
- [ ] Add Plus Jakarta Sans and selected pixel display font.
- [ ] Create spacing, border, and typography tokens.
- [ ] Build AppShell, Sidebar, Topbar, buttons, inputs, cards.
- [ ] Implement Indonesian/English localization foundation.

### Phase 2 — Core financial screens
- [ ] Dashboard / Status Screen.
- [ ] Transactions / Activity Log.
- [ ] Add/Edit Transaction.
- [ ] Budgets.
- [ ] Savings Goals.
- [ ] Import Wizard.
- [ ] Workspace switcher.

### Phase 3 — Analytics and intelligence
- [ ] Financial Stats.
- [ ] Insights / Advisor Notes.
- [ ] Forecast chart treatment.
- [ ] Anomaly review states.
- [ ] Data-sufficiency and empty states.

### Phase 4 — Quality
- [ ] Responsive layout testing.
- [ ] Keyboard and screen-reader review.
- [ ] Contrast review.
- [ ] Reduced-motion review.
- [ ] Localization overflow testing.
- [ ] Asset optimization and license audit.

---

## 19. Definition of Done

The UI/UX implementation is ready when:

- The application consistently follows the 8-bit retro visual direction.
- Financial data remains more prominent than decorative game elements.
- Personal and household workspaces are visually distinguishable.
- Core finance screens work on mobile, tablet, and desktop.
- Indonesian and English are supported across all MVP screens.
- Pixel typography is limited to decorative use.
- Charts show accurate units, periods, and accessible summaries.
- Forms, import previews, errors, and confirmations are clear.
- Keyboard focus, contrast, and reduced-motion behavior are verified.
- No game mechanic misleads users about their financial position.

---

## 20. Final Design Direction

Pennywise should feel like opening a polished retro RPG status menu: structured panels, pixel-art details, familiar navigation, and a sense of progress.

The game aesthetic is the product's personality. Financial clarity, privacy, and user control remain its foundation.
