# Google update impact report: https://testkit.example
_Analyzed 2026-12-09 03:20 UTC · 55 HTML pages (53 indexable, 50 content pages) · sitemap URLs: 53_

## Verdict

| Score | Value | Meaning |
|---|---|---|
| Spam-update risk | **85/100 (Severe)** | Likelihood that spam-policy patterns on this site are caught by the December 2026 spam update (or the next one). Lower is better. |
| Core-update readiness | **58/100** | How well the site matches what the December 2026 core update rewards (relevant, deep answers to long/complex questions, trust, clean technical base). Higher is better. |

These are heuristic scores from on-page signals. They are not Google's assessment. Spam updates are algorithmic; manual actions appear in Search Console > Security & Manual actions.

## Fix first

1. **[HIGH] 90% of indexable content pages are thin (<250 words)**: Thin pages dilute site-wide quality signals.
2. **[HIGH] URL pattern /tools/youtube-transcript-in-* = 30 near-identical pages with one word swapped**: Pick the 10-20% of variants with real demand and genuinely different answers (data, examples, local/specific facts) and make each substantially unique.
3. **[HIGH] Keyword stuffing signals on 6 page(s)**: Rewrite for readers: use the term where it is natural, use synonyms, and delete lists of cities, keywords or numbers that exist only for matching.
4. **[HIGH] Possible hacked or injected content**: Inspect these pages' source and server files.
5. **[HIGH] Section /partners/ is off-topic and in a high-risk vertical (casino, betting, slots, payday)**: If this section is run by or for a third party, or exists to rank for an unrelated money vertical, remove it or noindex it.
6. **[HIGH] Hidden outbound links on 1 page(s)**: Find who added them (theme, plugin, injected code).
7. **[HIGH] Off-site redirects in page code on 1 page(s) (conditional on user agent/referrer)**: Confirm each redirect is intentional (login, payment, app deep link).
8. **[HIGH] Googlebot gets different content or destination on 1 page(s)**: Serve the same content to Google and users.
9. **[MEDIUM] Sitewide followed footer/sidebar links with keyword anchors to 1 domain(s)**: Use a branded anchor (product or company name) and/or rel="nofollow" for sitewide cross-links, including links between your own products.
10. **[MEDIUM] 11 pairs of near-duplicate indexable pages**: Consolidate each pair: keep the stronger URL, 301 or canonicalize the other, and merge any unique content into it.

## Spam policy risk (December 2026 spam update)

### [HIGH] URL pattern /tools/youtube-transcript-in-* = 30 near-identical pages with one word swapped
- **Policy / signal:** Doorway abuse / Scaled content abuse
- **Pages affected:** 30 · **Confidence:** medium
- **Evidence:** Median similarity 0.56; median unique words 67; 100% of pages funnel to https://testkit.example/app/signup.
- **Examples:** <https://testkit.example/tools/youtube-transcript-in-hindi>, <https://testkit.example/tools/youtube-transcript-in-spanish>, <https://testkit.example/tools/youtube-transcript-in-french>, <https://testkit.example/tools/youtube-transcript-in-german>, <https://testkit.example/tools/youtube-transcript-in-italian>
- **Fix:** Pick the 10-20% of variants with real demand and genuinely different answers (data, examples, local/specific facts) and make each substantially unique. Merge the rest into one strong hub page (301 or noindex the variants), and link variants from a browsable hierarchy instead of relying on the sitemap. Google's November 2026 core update losses were concentrated in exactly these templated folders.

### [HIGH] Keyword stuffing signals on 6 page(s)
- **Policy / signal:** Keyword stuffing
- **Pages affected:** 6 · **Confidence:** medium
- **Evidence:** https://testkit.example/stuffed: 'cheap' 30.5%, 'cheap transcript service' x25, 1 keyword/location list block(s); https://testkit.example/partners/best-online-casino-bonus: 'casino' 13.5%, 'online casino bonus' x7; https://testkit.example/partners/top-betting-sites: 'casino' 12.9%, 'casino bonus offers' x7; https://testkit.example/partners/casino-free-spins-guide: 'casino' 13.5%, 'casino bonus offers' x7
- **Examples:** <https://testkit.example/stuffed>, <https://testkit.example/partners/best-online-casino-bonus>, <https://testkit.example/partners/top-betting-sites>, <https://testkit.example/partners/casino-free-spins-guide>, <https://testkit.example/partners/slots-real-money>
- **Fix:** Rewrite for readers: use the term where it is natural, use synonyms, and delete lists of cities, keywords or numbers that exist only for matching. If the repeated word is your product name, pass it with --brand and re-run.

### [HIGH] Possible hacked or injected content
- **Policy / signal:** Hacked content / Malware
- **Pages affected:** 5 · **Confidence:** medium
- **Evidence:** off-topic spam terms: online casino, payday loans
- **Examples:** <https://testkit.example/partners/best-online-casino-bonus>, <https://testkit.example/partners/top-betting-sites>, <https://testkit.example/partners/casino-free-spins-guide>, <https://testkit.example/partners/slots-real-money>, <https://testkit.example/partners/payday-loans-fast>
- **Fix:** Inspect these pages' source and server files. Check Search Console > Security issues, search `site:yourdomain` for pages you did not create, update everything, and remove injected files/users.

### [HIGH] Section /partners/ is off-topic and in a high-risk vertical (casino, betting, slots, payday)
- **Policy / signal:** Site reputation abuse (third-party content exploiting your site's signals)
- **Pages affected:** 5 · **Confidence:** medium
- **Evidence:** Topic similarity to the rest of the site 0.04. Top terms: casino, bonus, betting, offers, online, free, spins, slots, payday, loans, fast, sites.
- **Examples:** <https://testkit.example/partners/best-online-casino-bonus>, <https://testkit.example/partners/top-betting-sites>, <https://testkit.example/partners/casino-free-spins-guide>, <https://testkit.example/partners/slots-real-money>, <https://testkit.example/partners/payday-loans-fast>
- **Fix:** If this section is run by or for a third party, or exists to rank for an unrelated money vertical, remove it or noindex it. If it is genuinely yours and closely supervised, integrate it with the site's purpose.

### [HIGH] Hidden outbound links on 1 page(s)
- **Policy / signal:** Hidden text and link abuse / Hacked content
- **Pages affected:** 1 · **Confidence:** medium
- **Evidence:** e.g. https://casino-spam.example.org/
- **Examples:** <https://testkit.example/hidden>
- **Fix:** Find who added them (theme, plugin, injected code). Remove them; if you did not place them, treat the site as hacked: update CMS/plugins, rotate credentials, check Search Console > Security issues.

### [HIGH] Off-site redirects in page code on 1 page(s) (conditional on user agent/referrer)
- **Policy / signal:** Sneaky redirects / Hacked content
- **Pages affected:** 1 · **Confidence:** medium
- **Evidence:** Targets: scam-offers.example.ru
- **Examples:** <https://testkit.example/redirect>
- **Fix:** Confirm each redirect is intentional (login, payment, app deep link). Remove any redirect that sends users somewhere different from what search engines see, especially if it checks user agent or referrer.

### [HIGH] Googlebot gets different content or destination on 1 page(s)
- **Policy / signal:** Cloaking / Sneaky redirects
- **Pages affected:** 1 · **Confidence:** medium
- **Evidence:** https://testkit.example/cloaked: word overlap 0.03
- **Examples:** <https://testkit.example/cloaked>
- **Fix:** Serve the same content to Google and users. Check edge workers, A/B tools, geo/bot rules and any 'prerender for bots' setup. Verify with Search Console URL Inspection > Test live URL.

### [MEDIUM] Sitewide followed footer/sidebar links with keyword anchors to 1 domain(s)
- **Policy / signal:** Link spam (widely distributed template/footer links)
- **Pages affected:** 53 · **Confidence:** medium
- **Evidence:** cheap-seo-tools.example.net: 'best cheap SEO tools' on 53 pages
- **Examples:** <https://testkit.example/>, <https://testkit.example/about>, <https://testkit.example/ai-post>, <https://testkit.example/blog/>, <https://testkit.example/blog/article-1>
- **Fix:** Use a branded anchor (product or company name) and/or rel="nofollow" for sitewide cross-links, including links between your own products. Google's December 2026 spam documentation notes that ranking benefit from spammy links is lost for good, so this is about not wasting or risking it.

### [MEDIUM] Sponsored / guest-post content with followed outbound links on 5 page(s)
- **Policy / signal:** Link spam / Site reputation abuse
- **Pages affected:** 5 · **Confidence:** medium
- **Evidence:** Pages labelled sponsored, guest post or 'write for us' with followed external links.
- **Examples:** <https://testkit.example/partners/best-online-casino-bonus>, <https://testkit.example/partners/top-betting-sites>, <https://testkit.example/partners/casino-free-spins-guide>, <https://testkit.example/partners/slots-real-money>, <https://testkit.example/partners/payday-loans-fast>
- **Fix:** Add rel="sponsored" to links in paid or guest content, keep third-party content closely supervised and on-topic, and drop any section that exists to sell placements.

### [MEDIUM] Template placeholders or unfilled variables on 1 page(s)
- **Policy / signal:** Scaled content abuse (auto-generated pages)
- **Pages affected:** 1 · **Confidence:** high
- **Evidence:** Lorem ipsum, {{variables}}, [insert ...] or similar visible to users.
- **Examples:** <https://testkit.example/placeholder-page>
- **Fix:** Fix the generator, then re-check every page from the same template.

### [MEDIUM] Outbound links on single-character anchors on 1 page(s)
- **Policy / signal:** Hidden text and link abuse
- **Pages affected:** 1 · **Confidence:** medium
- **Evidence:** e.g. https://linkfarm.example.com/x
- **Examples:** <https://testkit.example/hidden>
- **Fix:** Give links descriptive visible anchor text or remove them.

### [MEDIUM] FAQ structured data not visible on the page (1 page(s))
- **Policy / signal:** Structured data spam (markup must match visible content)
- **Pages affected:** 1 · **Confidence:** medium
- **Evidence:** FAQPage questions in JSON-LD that do not appear in the visible text.
- **Examples:** <https://testkit.example/ai-post>
- **Fix:** Only mark up questions and answers users can see; remove the rest.

### [MEDIUM] Followed outbound links with commercial / exact-match anchors on 5 page(s)
- **Policy / signal:** Link spam (selling or exchanging links)
- **Pages affected:** 5 · **Confidence:** low
- **Evidence:** 'best casino bonus offers' -> https://casino-affiliate.example.com/?aff=123; 'best casino bonus offers' -> https://casino-affiliate.example.com/?aff=123; 'best casino bonus offers' -> https://casino-affiliate.example.com/?aff=123; 'best casino bonus offers' -> https://casino-affiliate.example.com/?aff=123; 'best casino bonus offers' -> https://casino-affiliate.example.com/?aff=123
- **Examples:** <https://testkit.example/partners/best-online-casino-bonus>, <https://testkit.example/partners/top-betting-sites>, <https://testkit.example/partners/casino-free-spins-guide>, <https://testkit.example/partners/slots-real-money>, <https://testkit.example/partners/payday-loans-fast>
- **Fix:** Any link that was paid for, exchanged, or placed as part of a deal needs rel="sponsored" (or nofollow). Editorial links are fine as they are; just avoid keyword-rich anchors to the same targets across many pages.

### [MEDIUM] Large blocks of hidden text on 1 page(s)
- **Policy / signal:** Hidden text and link abuse
- **Pages affected:** 1 · **Confidence:** low
- **Evidence:** https://testkit.example/hidden: 245 hidden vs 133 visible words
- **Examples:** <https://testkit.example/hidden>
- **Fix:** Check what the hidden text is. Tabs, accordions and menus revealed by user action are fine. Text that never shows to users (keyword blocks, off-screen or zero-size text) must go.

### [LOW] 5 affiliate links without rel="sponsored"
- **Policy / signal:** Link spam (qualifying links)
- **Pages affected:** 5 · **Confidence:** medium
- **Evidence:** Affiliate URLs detected by known network patterns.
- **Examples:** <https://testkit.example/partners/best-online-casino-bonus>, <https://testkit.example/partners/top-betting-sites>, <https://testkit.example/partners/casino-free-spins-guide>, <https://testkit.example/partners/slots-real-money>, <https://testkit.example/partners/payday-loans-fast>
- **Fix:** Add rel="sponsored" to affiliate links.

## Core update readiness (December 2026 core update)

### [HIGH] 90% of indexable content pages are thin (<250 words)
- **Policy / signal:** Helpful content / Scaled content abuse (at volume)
- **Pages affected:** 45 · **Confidence:** medium
- **Evidence:** 45 of 50 non-utility indexable pages.
- **Examples:** <https://testkit.example/>, <https://testkit.example/about>, <https://testkit.example/blog/>, <https://testkit.example/tools/>, <https://testkit.example/stuffed>
- **Fix:** Thin pages dilute site-wide quality signals. Improve the ones with search demand, merge overlapping ones, noindex the rest. A smaller site of strong pages usually beats a large site of thin ones.

### [MEDIUM] 11 pairs of near-duplicate indexable pages
- **Policy / signal:** Duplicate content / Doorway abuse (when intentional)
- **Pages affected:** 9 · **Confidence:** medium
- **Evidence:** Top pairs: https://testkit.example/redirect = https://testkit.example/cloaked (0.94); https://testkit.example/hidden = https://testkit.example/redirect (0.94); https://testkit.example/about = https://testkit.example/redirect (0.94); https://testkit.example/about = https://testkit.example/cloaked (0.92); https://testkit.example/partners/best-online-casino-bonus = https://testkit.example/partners/top-betting-sites (0.91)
- **Examples:** <https://testkit.example/redirect>, <https://testkit.example/cloaked>, <https://testkit.example/hidden>, <https://testkit.example/about>, <https://testkit.example/partners/best-online-casino-bonus>
- **Fix:** Consolidate each pair: keep the stronger URL, 301 or canonicalize the other, and merge any unique content into it.

### [MEDIUM] 36 sitemap page(s) not linked from any crawled page
- **Policy / signal:** Internal linking / Doorway signals
- **Pages affected:** 36 · **Confidence:** low
- **Evidence:** Pages reachable only via the sitemap look like they exist for search engines, not users.
- **Examples:** <https://testkit.example/stuffed>, <https://testkit.example/hidden>, <https://testkit.example/redirect>, <https://testkit.example/ai-post>, <https://testkit.example/placeholder-page>
- **Fix:** Link them from relevant hubs/categories, or drop them if they are not worth linking. (Crawl sample is partial on big sites: confirm with a full crawl before acting.)

### [INFO] No video found on content pages
- **Policy / signal:** December 2026 core update: personalized results
- **Pages affected:** 1 · **Confidence:** low
- **Evidence:** Google says personalization can reorder result types, e.g. videos above web links for people who prefer video.
- **Examples:** <https://testkit.example/>
- **Fix:** For your top 3-5 topics, add a short screen-recorded walkthrough (embedded YouTube). Being present in more result formats helps when results are personalized.

## Technical and crawl access

### [MEDIUM] A Googlebot user agent got a different HTTP status on 1 page(s)
- **Policy / signal:** Crawl access
- **Pages affected:** 1 · **Confidence:** low
- **Evidence:** https://testkit.example/contact: Googlebot UA got 403
- **Examples:** <https://testkit.example/contact>
- **Fix:** Often harmless: firewalls (e.g. Cloudflare) block a *spoofed* Googlebot coming from a non-Google IP. Confirm with Search Console URL Inspection > Test live URL. If real Googlebot also gets 403/5xx, fix the WAF/bot rule immediately: sites have dropped out of the index this month from exactly this.

### [LOW] 2 URL(s) returned errors
- **Policy / signal:** Crawl health
- **Pages affected:** 2 · **Confidence:** high
- **Evidence:** https://testkit.example/authors/nikhil: 404 ; https://testkit.example/app/signup: 404 
- **Examples:** <https://testkit.example/authors/nikhil>, <https://testkit.example/app/signup>
- **Fix:** Fix or 301 broken URLs that are linked internally or listed in the sitemap.

## Sections and URL patterns

| Section / pattern | Pages | Median similarity | Median words | Median unique words | Funnel | Verdict |
|---|---|---|---|---|---|---|
| pattern: `/tools/youtube-transcript-in-*` | 30 | 0.56 | 133 | 67 | 100% | doorway-like pattern |
| folder: `/tools/` | 30 | 0.56 | 133 | 67 | 100% | see pattern finding |
| folder: `(root pages)` | 12 | 0.0 | 81 | 81 | 8% | ok |
| folder: `/blog/` | 5 | 0.29 | 842 | 825 | 100% | ok |
| folder: `/partners/` | 5 | 0.85 | 171 | 5 | 100% | ok |

_Similarity is the estimated share of 5-word sequences two pages have in common (0-1). Above ~0.45 across a section means the pages are mostly the same template._

## What this checker cannot see

- **Backlinks.** Link-spam losses come from links pointing at you. Pull a backlink/anchor report (Search Console > Links, or a backlink tool).
- **Search Console.** Manual actions, security issues and the real traffic change. Compare the week after each update finishes with the week before it started.
- **Domain history.** Expired-domain abuse depends on what the domain used to be (check the Wayback Machine).
- **Pages outside the crawl sample.** Large sites were sampled; re-run with a higher --max-pages for the sections flagged above.
- **AI answers.** Whether Google AI Overviews / AI Mode (and ChatGPT, Perplexity, Gemini) mention or cite you for the long questions this core update targets. Run `scripts/ai_visibility.py` (2 candidate questions were saved to `questions.txt`).

## Timing

- **Spam-policy issues: fix now.** Recovery from content-spam demotions can follow once systems see the fixes (Google says this can take months). Ranking benefit from spammy links does not come back.
- **Core-update work: don't panic-edit during the rollout.** Measure a full week after the rollout completes against the week before it started, then improve the pages and sections that lost.

---
_Generated by [google-spam-checker](https://github.com/nikhonit/google-spam-checker), a free, open-source agent skill. Heuristic checks; not affiliated with Google._
