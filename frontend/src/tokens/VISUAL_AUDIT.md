# Visual consistency audit

A checklist run against the actual code (`grep`, not sampling) whenever a new
screen is added.

## Method

```bash
# colors outside the token files
grep -rn "rgb(\|#[0-9a-fA-F]\{3,6\}" --include="*.css" --include="*.jsx" src/ \
  | grep -v "tokens/tokens.css\|tokens/tokens.js\|tokens/AUDIT.md"

# hardcoded px in CSS outside tokens.css
grep -rn "[0-9]px" --include="*.css" src/ | grep -v "tokens/tokens.css"

# inline spacing/color in JSX
grep -n "style={{" src/pages/*.jsx src/components/**/*.jsx
```

## Results

- **Color:** no hardcoded color outside `tokens/tokens.css` / `tokens/tokens.js`. Every component consumes `var(--color-*)` or `colors.*`, including the four semantic rating tokens used by the study session.
- **Inline styles:** pages and components no longer contain `style={{...}}` for visual styling; styles live in dedicated CSS files.
- **Spacing:** CSS uses only `var(--space-*)`. `Sidebar.css` keeps a structural `width: 240px`, which was reviewed and accepted as a layout measurement rather than a reusable token.
- **Typography:** fonts and sizes only via `var(--font-*)` / `typography.*`; "Outfit" is the only font family.
- **Border radius:** `Card` / `Button` use `var(--radius-card)` / `var(--radius-pill)`; no hardcoded `border-radius` outside `tokens.css`.
- **Shared surfaces:** `Card.css` is the single source of background, border, shadow and title for every `ui-card`; `RatingDistributionChart.css` owns the canvas, text summary and breakpoints for the Home and deck detail charts.
- **Layout:** the single structural breakpoint is `1024px`. A headless Chrome check at 1024×768 confirmed the centered login, the collapsed sidebar on Home, the two-column grid and no horizontal overflow.

The automated color audit runs together with `npm test`, `npm run lint` and
`npm run build`.
