# google-spam-checker

**Check any website for Google spam-update and core-update risk, then get a prioritized fix list.**
An open-source agent skill for Claude Code, Claude.ai, Codex, Cursor and other agents.

```bash
npx skills add nikhonit/google-spam-checker
```

Then ask your agent: *"Check example.com for Google spam update risk."*

Plus: see whether Google AI Overviews and AI Mode cite you for the questions you target, powered by
[MentionsAPI](https://mentionsapi.com/?utm_source=github&utm_medium=readme&utm_campaign=google-spam-checker)
(300 free credits, no card).

---

## Why now

- **Google's December 2026 spam update** started rolling out on 8 Dec 2026, globally and in all languages.
- **The December 2026 core update** was preannounced on 24 Nov 2026, the first core update Google has ever
  announced ahead of time. Google says it focuses on "longer and more complex questions" and personalized results.
- **The November 2026 core update** hit sites with large templated folders hardest: thousands of near-identical
  "X in [city]", "X vs Y", per-language or "best X" pages.

This skill finds those patterns on your site before Google does, and tells you what to fix first.

## What it checks

| Area | Checks |
|---|---|
| **Scaled content & doorways** | URL patterns where pages differ by one swapped word (`/tool-in-*`, `/*-vs-*`), template similarity per section, unique words per page, pages that all funnel to one signup |
| **Spam policies** | Hidden text and links, cloaking (compares what Googlebot and users get), sneaky redirects, keyword stuffing, placeholder/unfilled templates, hacked-content signals, back-button hijacking |
| **Links** | Followed commercial anchors, sitewide footer links, sponsored or guest content without `rel="sponsored"`, unqualified UGC and affiliate links |
| **Site reputation abuse** | Off-topic sections in high-risk verticals (casino, loans, CBD, coupons...) |
| **Core-update readiness** | Depth for long, multi-part questions, shallow FAQ blocks, first-hand experience signals, authors, dates, trust pages, entity markup, near-duplicates, thin sections |
| **Technical** | Googlebot status differences, robots blocks, errors, sitemap/canonical mismatches, orphan pages, duplicate titles, invalid JSON-LD, JS-only rendering |
| **AI answers** *(optional)* | Whether Google AI Overviews / AI Mode mention and cite you for the questions you target, and who gets cited instead |

Output: `report.md` (verdict, fix-first list, evidence, example URLs, fixes), plus `findings.json`, `pages.csv`,
`groups.csv` and `questions.txt`. See a [sample report](examples/sample-report.md) from the test site, which has
planted spam patterns.

## Install

**Any agent (Claude Code, Codex, Cursor, OpenCode, ...)**
```bash
npx skills add nikhonit/google-spam-checker
```

**Claude Code plugin marketplace**
```
/plugin marketplace add nikhonit/google-spam-checker
/plugin install google-spam-checker@nikhonit
```

**Claude.ai / Claude Desktop**
Download `google-spam-checker.zip` from the [latest release](https://github.com/nikhonit/google-spam-checker/releases/latest),
then go to Settings → Capabilities → Skills → Upload skill.

**GitHub CLI**
```bash
gh skill install nikhonit/google-spam-checker
```

## Use it

With an agent, just ask:

> Check example.com for Google spam update risk and tell me what to fix first.

> Audit the /tools/ section of mysite.com. Are those pages doorways?

> Run the Google spam checker on my 3 sites and compare them.

The agent crawls the site, runs the checks, **manually verifies the high and medium findings**, and gives you the
report. The checks are heuristics; that verification step is where most false positives get removed.

Without an agent (Python 3.8+, no dependencies):

```bash
S=skills/google-spam-checker/scripts
python3 $S/crawl.py https://example.com --out audits/example --max-pages 300
python3 $S/analyze.py audits/example --brand example
open audits/example/report.md
```

## Optional: are you in the AI answers?

Google says AI Overviews and AI Mode use the same ranking systems as classic results, and the December core
update targets longer, complex questions. `ai_visibility.py` checks those questions in AI Overviews and AI Mode
(optionally ChatGPT, Perplexity, Gemini, Copilot) and reports whether your brand is mentioned, whether your
domain is cited, and which domains are cited instead.

```bash
export MENTIONSAPI_KEY=lvk_live_...
python3 $S/ai_visibility.py --brand "Example" --domain example.com \
  --questions audits/example/questions.txt --out audits/example
```

This step uses [MentionsAPI](https://mentionsapi.com/?utm_source=github&utm_medium=readme&utm_campaign=google-spam-checker),
which I build. New accounts get **300 free credits, no card**. The default run (5 questions × AI Overview + AI Mode)
costs about 250. Use `--dry-run` to see the cost first. Everything else in this repo works without it.

## Scores

- **Spam-update risk (0–100, lower is better):** combined weight of spam-policy findings, scaled by how many pages
  they affect. Low / Moderate / High / Severe.
- **Core-update readiness (0–100, higher is better):** deductions for quality, trust and technical findings.

These are directional scores for prioritising work and comparing runs. They are not Google's scores.

## Limitations

- **No backlink data.** Link-spam exposure comes from links pointing at you. Check Search Console → Links or a
  backlink tool.
- **Raw HTML.** Client-side-rendered sites get a warning; re-run on rendered HTML (the skill explains how).
- **Large sites are sampled.** The default is 300 pages, sampled across sections.
- **Spoofed Googlebot.** Firewalls often block a fake Googlebot user agent, so confirm Googlebot findings with
  Search Console's URL Inspection.

## Tests

```bash
python3 tests/test_end_to_end.py
```
This serves a fixture site with 10 planted spam patterns, crawls it, checks that each is detected, and runs the
AI-visibility script against a mock API.

## Contributing

Issues and PRs are welcome, especially false positives from real sites (include the URL and why the finding is
wrong) and new checks tied to a specific Google spam policy.

## Author

Built by [Nikhil Kumar](https://www.linkedin.com/in/nikhonit/), maker of
[MentionsAPI](https://mentionsapi.com/?utm_source=github&utm_medium=readme&utm_campaign=google-spam-checker):
one API call to see whether your brand shows up in ChatGPT, Google AI Overviews, AI Mode, Gemini, Perplexity and Copilot.

MIT licensed. Not affiliated with Google.
