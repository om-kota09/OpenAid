# Design tokens and components

Defined in `apps/web/src/app/globals.css` (`@theme`). Contrast measured with the WCAG relative-luminance formula (script in docs/VERIFICATION.md).

| Token | Value | Use | Contrast |
|---|---|---|---|
| canvas | #F7F8FA | page background | |
| surface | #FFFFFF | cards, header | |
| ink | #172B3A | body text | 14.55 on surface, 13.69 on canvas |
| ink-muted | #52616B | secondary text | 6.40 on surface, 6.02 on canvas |
| primary | #0F766E | primary buttons (white text) | 5.47 |
| primary-strong | #0B5F59 | links, headings on light | 7.51 on surface, 6.65 on primary-soft |
| focus | #1D4ED8 | 3px focus outline | 6.70 on surface |
| caution / caution-soft | #8A5A00 / #FDF3DC | demo banner, notices | 5.37 |
| danger / danger-soft | #B42318 / #FDECEA | real errors only | 5.75 |
| input border | #8A969E | form field borders | 3.03 (non-text, 3:1 required) |

Rules: 16px body, line-height 1.6; interactive targets `min-h-11` (44px); 12px card radius; borders over shadows; no flags for languages, no seals or "verified" badges. Fee states have distinct treatments: Free (teal pill), income-based/varies/paid (neutral pill), unknown (dashed outline, muted). Unknown values render in muted italic with a plain explanation.

Components: `SearchForm`, `Results` (sidebar at ≥1024px, drawer below), `ResultCardView`, `FeeBadge`, `CorrectionForm`, `LanguageSwitcher`. Every card shows fee state, provider languages, coverage, mode, "why this is shown" and the check date.
