# Design token audit

Every value below was taken from a third-party reference template used during
the visual design phase (the template itself is not redistributed in this
repository). Values were measured from its stylesheet, not guessed.

## Color

| Token | Value | Usage |
|---|---|---|
| `accent` | `rgb(255, 152, 0)` | Highlight / hover / CTA color |
| `textPrimary` | `rgb(0, 0, 0)` | Primary text |
| `textSecondary` | `rgba(0, 0, 0, 0.5)` | Secondary text, captions |
| `border` | `rgba(0, 0, 0, 0.1)` | Light dividers and borders |
| `bgLight` | `rgb(242, 242, 242)` | Light section background |
| `bgDark` | `rgb(0, 0, 0)` | Dark surfaces (sidebar) |
| `textOnDark` | `rgba(255, 255, 255, 0.9)` | Navigation text on dark backgrounds |
| `overlay` | `rgba(0, 0, 0, 0.5)` | Dialog backdrop |
| `ratingAgain` / `ratingHard` / `ratingGood` / `ratingEasy` | red / amber / blue / green | Semantic study-rating colors |

## Typography

| Token | Value |
|---|---|
| `fontFamily` | `"Outfit", sans-serif` |
| `fontSizeBase` | `16px` |
| `lineHeightBase` | `150%` |
| `fontSizeUpper` | `12px` (uppercase overline) |
| `letterSpacingUpper` | `2px` (uppercase overline) |

The reference headlines range from 86px to 34px — a portfolio hero scale that
is out of proportion for a dashboard. We kept the **ratio** (large title >
subtitle > body), not the literal pixels: `fontSizeXl` / `fontSizeLg` /
`fontSizeMd` use a smaller scale anchored on the same relative steps.

## Spacing

The scale comes from the `padding` / `margin` / `gap` values actually used by
the reference (not an arbitrary 4/8/16 scale):

| Token | Value |
|---|---|
| `spaceXs` | `10px` |
| `spaceSm` | `15px` |
| `spaceMd` | `30px` (most common spacing in the reference) |
| `spaceLg` | `50px` |
| `spaceXl` | `60px` |

## Border radius

| Token | Value | Intended use |
|---|---|---|
| `radiusPill` | `70px` | Buttons, badges |
| `radiusCard` | `40px` → `16px` | Cards (adapted, see note) |
| `radiusCircle` | `50%` | Avatars, circular icons |

**Note on `radiusCard`:** the original 40px was designed for full-width
portfolio cards. On small dashboard cards (statistics, last deck) it would
look almost circular, so we kept the *language* (clearly rounded corners, not
a generic 4px corporate radius) at `16px`, proportional to the component's
real size.
