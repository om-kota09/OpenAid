# Design tokens and components

Defined in `apps/web/src/app/globals.css` (`@theme`). Contrast measured with the WCAG relative-luminance formula (script in docs/VERIFICATION.md).

| Token | Value | Use | Contrast |
|---|---|---|---|
| canvas | #F6F7F5 | page background | |
| primary-tint | #F2F8F7 | home hero band, notes | |
| surface | #FFFFFF | cards, header | |
| ink | #172B3A | body text | 14.55 on surface, 13.54 on canvas |
| ink-muted | #52616B | secondary text | 6.40 on surface, 5.96 on canvas and primary-tint |
| primary | #0F766E | primary buttons (white text) | 5.47 |
| primary-strong | #0B5F59 | links, headings on light | 7.51 on surface, 6.63 on primary-soft (#E8F3F1) |
| focus | #1D4ED8 | 3px focus outline | 6.70 on surface |
| caution / caution-soft | #8A5A00 / #FDF3DC | demo banner, notices | 5.37 |
| danger / danger-soft | #B42318 / #FDECEA | real errors only | 5.75 |
| field | #8A969E | form field borders | 3.03 (non-text, 3:1 required) |
| placeholder | #6B7780 | placeholder text | 4.59 on surface |

Type: Public Sans for Latin text and Noto Sans Arabic for Arabic, both self-hosted through `next/font`. Rules: 16px body, line-height 1.6; interactive targets `min-h-11` (44px); 16px card radius and 10px control radius; cards are a 1px border plus a very light shadow (`.card`), and only linked cards lift 2px on hover (`.card-link`, pointer devices only); buttons press to 97% on click; the home hero fades in once and everything stops for reduced motion; no flags for languages, no seals or "verified" badges. Fee states have distinct treatments: Free (teal pill), income-based/varies/paid (neutral pill), unknown (dashed outline, muted). Unknown values render in muted italic with a plain explanation.

Components: `SearchForm` (one rounded bar: what you need, where, Search), `Results` (topic chips above the list, other filters in a sidebar at ≥1024px and a drawer below), `ResultCardView`, `FeeBadge`, `CorrectionForm`, `LanguageSwitcher`, `AccountLink`, `QuickExit`. Quick exit is on every page and is the first stop after the skip link: it blanks the page, clears everything the tab keeps (search words, guest plan, sign-in), and replaces the page with a weather search, so Back does not return to it. It cannot clear browser history; its description and the privacy page say so. It is a solid ink button (white on ink, 14.55), calm but easy to find, with no keyboard shortcut (Shift is also a screen reader's pause key). Every card shows its topic and fee state, a one-sentence summary cut from the listing's own description, the provider's languages, coverage, modes and distance where known, one line naming what the provider did not list, "why this is shown" as chips, a Call button when there is a phone number, and the check date.

Layout: the header and every page share one `max-w-6xl` container, so left and right edges line up. The header is one row from 1280px; below that it is two (logo and settings, then the nav beside Quick exit). The nav's column may shrink, so a long nav scrolls inside its own row with a fade instead of pushing the page sideways. The home page is one task first (the search bar), then topics, then the two other ways in (guided search and Ask), then what OpenAid covers. On phones the topic chips scroll sideways inside their own row; the page itself never scrolls sideways.
