# Phase 4 — Design System Specification

**Palette:** Graphite + Electric Violet (semantic tokens only — no hardcoded colors in views).

## Color Tokens
| Token | Dark Hex | Light Hex | Purpose |
|---|---|---|---|
| `canvas` | `#101114` | `#F5F6F8` | Primary workspace background |
| `sidebar` | `#15161A` | `#ECEEF2` | Navigation split sidebar |
| `surface` | `#191B20` | `#FFFFFF` | Cards, forms, inspector panels |
| `elevated` | `#242730` | `#E8EAF0` | Hover, selected chips, headers |
| `border` | `#30333C` | `#D4D7E0` | 1px dividers & panel borders |
| `textPrimary` | `#F1F2F5` | `#191B24` | Titles & primary body |
| `textSecondary` | `#A9ADB8` | `#505565` | Secondary metadata & descriptions |
| `textMuted` | `#858995` | `#626879` | Captions & placeholders |
| `accent` | `#8B7CF6` | `#5745C5` | Primary CTA, focus rings, selection |
| `onAccent` | `#101114` | `#FFFFFF` | Text/icon on accent background |
| `success` | `#65C998` | `#16734C` | Passed / Approved / Connected |
| `warning` | `#E8B65D` | `#865500` | Experimental / Retry / Research-Only |
| `error` | `#F08080` | `#B42332` | Failed / Blocked / Destructive |

## Typography, Spacing, Radius
- **Typography:** SF Pro (`24/semibold` workspace title, `17/semibold` section, `13/regular` body, `12/regular` secondary, `11/regular` metadata); SF Mono (`11–12`) for IDs, seeds, hashes, timings.
- **Spacing Scale:** `4, 8, 12, 16, 20, 24, 32 pt`.
- **Corner Radius:** `6 pt` controls, `8 pt` panels, `10 pt` preview containers.
- **Layout:** `1440×900` default, `1000×680` minimum. Sidebar `216 pt` (`180–260`), Inspector `300 pt` (`260–360`, collapsible), Status bar `28 pt`.
- **Motion:** `120–200 ms` layout transitions only, respecting `accessibilityReduceMotion`.
