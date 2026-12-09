# What analyze.py checks, and how to verify each finding

Every finding is a heuristic. Before you put one in front of the user, open 2–3 example URLs and confirm it.
Downgrade or drop false positives and say so.

| Finding id | Area | What it measures | Common false positives | How to verify |
|---|---|---|---|---|
| `doorway:<pattern>` | spam | ≥8 URLs whose slugs differ by one or two words (e.g. `/x-in-*`), median 5-gram similarity ≥0.45 | Real product variants with distinct specs; docs pages sharing boilerplate | Read two variants side by side: does anything besides the swapped word change? |
| `scaled:<folder>` | spam | ≥20 pages in a folder, median similarity ≥0.45, little unique text | Legit listings/catalogs with real data per item | Does each page carry its own facts/data/utility? |
| `thin-section:<folder>` / `thin-share` | core | Indexable pages under `--thin-words` (default 250) | Tool/app pages where the tool is the value | Is the page useful without more text? If yes, fine; still add context. |
| `near-duplicates` | core | Page pairs with ≥0.85 similarity | Paginated lists, print views | Check canonicals; consolidate. |
| `keyword-stuffing` | spam | Top word ≥7% of content words, a trigram repeated ≥max(10, words/40), comma lists of ≥20 short items, ≥15 phone numbers | Product/brand name (pass `--brand`), glossary pages | Read the page aloud: does it sound written for people? |
| `hidden-links` | spam | External links inside `display:none`, `visibility:hidden`, zero font/opacity, off-screen | Dropdown menus styled inline (rare), modals | View source; is the link ever shown to users? |
| `hidden-text` | spam | ≥150 hidden words and ≥30% of visible words | Tabs, accordions, mobile menus | Accordions/tabs are allowed by Google. Keyword blocks are not. |
| `tiny-anchors` | spam | External links whose anchor is one character | Icon fonts | Check if an icon is rendered. |
| `sneaky-redirect` | spam | Inline JS / meta refresh redirecting off-site; worse if conditioned on user agent/referrer | OAuth/payment redirects, app deep links | Is the redirect intended and the same for every visitor? |
| `cloaking` | spam | Word overlap <0.5 between browser and Googlebot fetch, or different redirect target | Personalized/random content blocks, geo-IP | Search Console URL Inspection > Test live URL > View crawled page. |
| `hacked` | spam | Obfuscated inline JS, hidden iframes, pharma/casino/slot terms not on the homepage, CJK text on non-CJK sites | Sites that legitimately cover those topics | Search Console > Security issues; `site:` search for unknown pages. |
| `back-button` | spam | Inline script with pushState/replaceState and a popstate handler | SPA routers, galleries | Click into the page and press Back: do you leave normally? |
| `outbound-commercial` | spam | Followed links in main content with commercial / exact-match anchors | Editorial recommendations | Were any paid, exchanged or part of a deal? Those need rel=sponsored. |
| `sitewide-links` | spam | Followed keyword-anchor links in footer/sidebar on ≥50% of pages | Links to your own other products | Use branded anchors and/or nofollow for cross-links. |
| `paid-content` | spam | Pages labelled sponsored/guest post with followed external links | Disclosed partnerships already using rel=sponsored on the key links | Check rel on each external link. |
| `ugc` | spam | Followed external links in comment/forum areas | — | Add rel="ugc nofollow". |
| `thin-affiliate` / `affiliate-rel` | spam | ≥3 affiliate links with <200 unique or <400 total words; affiliate links without rel=sponsored | Coupon/deal pages with real value | Does the page add testing, data or comparison beyond the merchant's page? |
| `reputation:<folder>` | spam | Folder topically unrelated to the site (cosine <0.12) AND in a high-risk vertical | A real new product line | Who writes and controls this section, and why does it exist? |
| `drift:<folder>` | core | Folder with very little topical overlap | Careers, legal | Only matters if it exists to capture unrelated traffic. |
| `ai-unreviewed` | spam | ≥15% of content pages with ≥3 stock AI phrases | Some human writing uses these phrases | Read a few: are there errors, filler, no specifics? |
| `placeholders` | spam | Visible lorem ipsum, `{{var}}`, `[insert` | Code docs showing template syntax | Check if it's inside a code sample. |
| `chunking` | core | ≥3 headings per 100 words and mostly one-line paragraphs | Reference/spec pages | Does it read as connected explanation? |
| `translations` | spam/info | ≥6 hreflang versions on ≥30% of pages | Professionally localized sites | Are translations reviewed by people? |
| `faq-hidden` | spam | FAQPage questions not in visible text | Questions rendered by JS | Check rendered page. |
| `complex-queries` | core | <30% of content pages have 800+ words plus examples/steps/tables/code | Sites that answer in other formats (tools, video) | Compare with the long queries in Search Console. |
| `shallow-faq` | core | Most Q&A sections have <40 words | — | — |
| `first-hand` | core | <15% of content pages show first-hand/original-data phrases | Experience shown via images/video only | Look for original screenshots, data, examples. |
| `authors` / `dates` | core | ≥50% of articles lack author / dates | Docs pages | — |
| `trust-pages` / `entity` | core | No About/Contact/Privacy/Terms; no Organization/product JSON-LD | Linked from JS-only menus | Check the rendered footer. |
| `formats` | core/info | No video on content pages | — | Personalization can favour video for some users. |
| `googlebot-status` | technical | Googlebot UA got a different HTTP status | WAF blocking spoofed Googlebot (very common) | URL Inspection live test. |
| `render` | technical | Raw HTML has almost no text | — | Re-run with rendered HTML (see SKILL.md). |
| `errors`, `sitemap-mismatch`, `canonical-offsite`, `orphans`, `dup-titles`, `no-title`, `dup-desc`, `jsonld-errors`, `self-rating`, `robots-block` | technical/core | Crawl and on-page hygiene | Orphans on sampled crawls | Confirm with a full crawl. |

## Scores

- **Spam-update risk (0–100, lower is better):** 1 − Π(1 − wᵢ) over spam findings, where w is 0.35 high /
  0.15 medium / 0.05 low, scaled by the share of pages affected and by confidence. 0–24 Low, 25–49 Moderate,
  50–74 High, 75+ Severe.
- **Core-update readiness (0–100, higher is better):** 100 minus 15/8/3 per high/medium/low core or technical finding.

Both are directional, for prioritising work and comparing runs. Neither is Google's score.
