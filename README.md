<p align="center">
  <img src="assets/banner.svg" alt="google-spam-checker: find what Google's spam and core updates will hit" width="100%">
</p>

<p align="center">
  <a href="https://github.com/nikhonit/google-spam-checker/stargazers"><img src="https://img.shields.io/github/stars/nikhonit/google-spam-checker?style=flat-square&labelColor=121212&color=d7f75b" alt="GitHub stars"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-f5f5f0?style=flat-square&labelColor=121212" alt="MIT license"></a>
  <img src="https://img.shields.io/badge/python-3.8%2B%20%C2%B7%20zero%20deps-f5f5f0?style=flat-square&labelColor=121212" alt="Python 3.8+, zero dependencies">
  <img src="https://img.shields.io/badge/works%20with-Claude%20Code%20%C2%B7%20Codex%20%C2%B7%20Cursor%20%C2%B7%20Claude.ai-f5f5f0?style=flat-square&labelColor=121212" alt="Works with Claude Code, Codex, Cursor, Claude.ai">
  <a href="https://mentionsapi.com/?utm_source=github&utm_medium=readme&utm_campaign=google-spam-checker"><img src="https://img.shields.io/badge/AI%20answers-MentionsAPI-d7f75b?style=flat-square&labelColor=121212" alt="AI answer checks by MentionsAPI"></a>
</p>

<p align="center">
  <a href="#install">Install</a> ·
  <a href="#what-it-checks">What it checks</a> ·
  <a href="#are-you-in-the-ai-answers">AI answers</a> ·
  <a href="examples/sample-report.md">Sample report</a>
</p>

```bash
npx skills add nikhonit/google-spam-checker
```

<p align="center">Then ask your agent: <b>"Check example.com for Google spam update risk."</b></p>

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
Download [google-spam-checker.zip](https://github.com/nikhonit/google-spam-checker/raw/main/dist/google-spam-checker.zip),
then go to Settings → Capabilities → Skills → Upload skill.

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

## Are you in the AI answers?

<a href="https://mentionsapi.com/?utm_source=github&utm_medium=readme&utm_campaign=google-spam-checker"><img src="assets/mentionsapi.svg" alt="MentionsAPI" height="44"></a>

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
