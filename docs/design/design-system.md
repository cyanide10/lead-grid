# Design system

The code is the source of truth. This page says where each value lives, and where the sources disagree.

## Where tokens live

| Platform | File | Used by the app |
|---|---|---|
| Web | `web-frontend/src/theme/system.ts` | Yes. This is the Chakra theme passed to the app |
| Web | `web-frontend/src/config/design.constants.ts` | Yes. Page, card and button constants |
| Web | `web-frontend/src/theme/tokens.ts`, `semanticTokens.ts` | No. Only referenced inside `theme/` |
| Android | `app-frontend/app/src/main/java/too/good/crm/ui/theme/DesignTokens.kt` | Yes |
| Design files | [Universal tokens](design-tokens.universal.json), [Android tokens](design-tokens.android.json) | No. Reference exports; nothing reads them |

## The brand colour isn't settled

| Source | Primary |
|---|---|
| Android and the token files | Purple `#8B5CF6` |
| Web `system.ts`, `brand` scale | Blue `#2196F3` |
| Web buttons and headers | Gradient `#667EEA` to `#764BA2`, mostly hard-coded in components |

Pick one during the rework, define it in `system.ts`, and replace the hard-coded values. `#8B5CF6` is the closest to a shared choice, since the token files describe it as the brand colour for both platforms.

## Intended look

**Two modes.** Vendor and employee screens use purple. The client portal uses blue (`#3B82F6`).

**Status colours**

| Meaning | Colour | Examples |
|---|---|---|
| Success | `#22C55E` | Completed, resolved |
| Warning | `#F59E0B` | In progress, pending |
| Error | `#EF4444` | Failed, urgent |
| Info | `#3B82F6` | Open, scheduled |
| Neutral | `#6B7280` | Closed, cancelled, low priority |

**Spacing.** A 4-point grid: 4, 8, 12, 16, 20, 24, 32, 40, 48. Cards use 16 to 24, and sections are 20 to 24 apart.

**Corners**

| | Web | Android |
|---|---|---|
| Small | 2 px | 8 dp |
| Medium | 6 px | 12 dp |
| Large | 8 px | 16 dp |
| Cards | 12 px (`xl`) | 12 dp |

## Rules

- Use tokens or `colorPalette`, not hex values in components.
- Build pages from the shared components in `components/common` (web) and `ui/components` (Android).
- Don't rely on colour alone to show status. Add a label or an icon.
