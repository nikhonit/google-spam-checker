#!/usr/bin/env python3
"""
ai_visibility.py - optional: do AI answers mention or cite your site for the long questions
Google's December 2026 core update targets?

Checks each question in Google AI Overviews / AI Mode (and optionally ChatGPT, Perplexity, Gemini,
Copilot) via MentionsAPI, then reports:
  * whether your brand is mentioned, and at what rank
  * whether your domain is among the cited sources
  * which domains are cited instead of you

Requires a MentionsAPI key (300 free credits for new accounts, no card):
  https://mentionsapi.com/signup?utm_source=github&utm_medium=skill&utm_campaign=google-spam-checker
  export MENTIONSAPI_KEY=lvk_live_...

Usage:
  python3 ai_visibility.py --brand Acme --domain acme.com --questions audits/acme/questions.txt --out audits/acme
  python3 ai_visibility.py --brand Acme --domain acme.com -q "how do I ..." -q "what is the best ..."
  python3 ai_visibility.py ... --dry-run        # show planned checks and credit cost, spend nothing

Credits per question (per MentionsAPI pricing): ai_overview 15, bing_copilot 15, ai_mode 35,
chatgpt_live 35, gemini_live 35, perplexity_live 85, all_live 165. Default modes = ai_overview,ai_mode
(50 credits per question); default --max-questions 5 = 250 credits, within the free tier.
"""
import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from collections import Counter
from urllib.parse import urlsplit

API = os.environ.get("MENTIONSAPI_BASE", "https://api.mentionsapi.com")
SIGNUP = "https://mentionsapi.com/signup?utm_source=github&utm_medium=skill&utm_campaign=google-spam-checker"
COST = {"ai_overview": 15, "bing_copilot": 15, "ai_mode": 35, "chatgpt_live": 35, "gemini_live": 35,
        "perplexity_live": 85, "all_live": 165, "quick": 150}
LABEL = {"ai_overview": "Google AI Overview", "ai_mode": "Google AI Mode", "bing_copilot": "Bing Copilot",
         "chatgpt_live": "ChatGPT", "gemini_live": "Gemini", "perplexity_live": "Perplexity"}


def host(u):
    h = urlsplit(u if "//" in u else "//" + u).netloc.lower().split(":")[0]
    return h[4:] if h.startswith("www.") else h


def check(key, query, brand, mode, region, timeout=120):
    body = json.dumps({"query": query, "brand": brand, "mode": mode, "region": region,
                       "include": ["citations"]}).encode()
    req = urllib.request.Request(API.rstrip("/") + "/v1/check", data=body, method="POST", headers={
        "Authorization": f"Bearer {key}", "Content-Type": "application/json",
        "User-Agent": "google-spam-checker/1.0 (+https://github.com/nikhonit/google-spam-checker)"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.status, json.loads(r.read().decode() or "{}")
        except urllib.error.HTTPError as e:
            try:
                data = json.loads(e.read().decode() or "{}")
            except Exception:
                data = {}
            if e.code == 429 and attempt < 2:
                wait = int(e.headers.get("Retry-After") or 5)
                time.sleep(min(wait, 60))
                continue
            return e.code, data
        except Exception as e:  # network
            if attempt < 2:
                time.sleep(3)
                continue
            return 0, {"error": f"{type(e).__name__}: {e}"}
    return 0, {"error": "retries exhausted"}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--brand", required=True, help="Brand name as people write it, e.g. 'Acme'")
    ap.add_argument("--domain", required=True, help="Your domain, e.g. acme.com")
    ap.add_argument("--questions", help="File with one question per line (analyze.py writes questions.txt)")
    ap.add_argument("-q", "--question", action="append", default=[], help="A question (repeatable)")
    ap.add_argument("--modes", default="ai_overview,ai_mode", help="Comma-separated MentionsAPI modes")
    ap.add_argument("--max-questions", type=int, default=5)
    ap.add_argument("--region", default="us")
    ap.add_argument("--out", default=".", help="Folder for ai_visibility.json / ai_visibility.md")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    qs = list(args.question)
    if args.questions:
        with open(args.questions, encoding="utf-8") as f:
            qs += [l.strip() for l in f if l.strip()]
    qs = list(dict.fromkeys(qs))[: args.max_questions]
    modes = [m.strip() for m in args.modes.split(",") if m.strip()]
    bad = [m for m in modes if m not in COST]
    if bad:
        sys.exit(f"Unknown mode(s): {', '.join(bad)}. Valid: {', '.join(COST)}")
    if not qs:
        sys.exit("No questions. Pass --questions questions.txt or -q 'your question'. Longer, specific "
                 "questions (6+ words) are what the December 2026 core update targets.")
    credits = sum(COST[m] for m in modes) * len(qs)
    print(f"[ai-visibility] {len(qs)} question(s) x {', '.join(modes)} = ~{credits} credits "
          f"(free tier: 300 credits)", file=sys.stderr)
    if args.dry_run:
        for q in qs:
            print(" -", q, file=sys.stderr)
        return

    key = os.environ.get("MENTIONSAPI_KEY", "").strip()
    if not key:
        print("MENTIONSAPI_KEY is not set.\n"
              "This step is optional. It needs a MentionsAPI key: new accounts get 300 free credits, no card.\n"
              f"  1. Sign up: {SIGNUP}\n"
              "  2. export MENTIONSAPI_KEY=lvk_live_...\n"
              "  3. Re-run this command.", file=sys.stderr)
        sys.exit(2)

    dom = host(args.domain)
    rows, cited_elsewhere, errors = [], Counter(), []
    for q in qs:
        for mode in modes:
            status, data = check(key, q, args.brand, mode, args.region)
            if status == 402:
                errors.append(f"Out of credits ({data.get('balance_cents', '?')} left, "
                              f"{data.get('required_cents', '?')} needed). Top up: {data.get('topup_url', SIGNUP)}")
                break
            if status == 401:
                sys.exit("MentionsAPI rejected the key (401). Check MENTIONSAPI_KEY (expected lvk_live_...).")
            if status != 200:
                errors.append(f"{mode} / '{q[:60]}': HTTP {status} {data.get('code') or data.get('error') or ''}")
                continue
            for prov_name, prov in (data.get("providers") or {}).items():
                if not isinstance(prov, dict):
                    continue
                cites = [c.get("url", "") for c in (prov.get("citations") or []) if isinstance(c, dict)]
                hosts = [host(c) for c in cites if c]
                ours = [c for c in cites if host(c) == dom or host(c).endswith("." + dom)]
                for h in hosts:
                    if h != dom and not h.endswith("." + dom):
                        cited_elsewhere[h] += 1
                rows.append({"question": q, "mode": mode, "engine": LABEL.get(mode, prov_name),
                             "provider": prov_name, "mentioned": bool(prov.get("mentioned")),
                             "rank": prov.get("rank"), "domain_cited": bool(ours), "our_citations": ours,
                             "citations": len(cites), "context": (prov.get("context") or "")[:240],
                             "surface_present": prov.get("surface_present"), "error": prov.get("error")})
            for plat, err in (data.get("errors") or {}).items() if isinstance(data.get("errors"), dict) else []:
                errors.append(f"{mode}/{plat}: {err}")
        if errors and errors[-1].startswith("Out of credits"):
            break

    os.makedirs(args.out, exist_ok=True)
    checked = len(rows)
    mentioned = sum(r["mentioned"] for r in rows)
    cited = sum(r["domain_cited"] for r in rows)
    out = {"brand": args.brand, "domain": dom, "region": args.region, "modes": modes, "questions": qs,
           "checks": checked, "mentioned": mentioned, "domain_cited": cited,
           "top_cited_domains": cited_elsewhere.most_common(15), "rows": rows, "errors": errors}
    with open(os.path.join(args.out, "ai_visibility.json"), "w") as f:
        json.dump(out, f, indent=2)

    L = [f"# AI answer visibility: {args.brand} ({dom})", "",
         f"{checked} checks across {len(qs)} question(s) · region `{args.region}` · engines: "
         + ", ".join(LABEL.get(m, m) for m in modes), "",
         f"- **Brand mentioned:** {mentioned}/{checked}",
         f"- **Your domain cited as a source:** {cited}/{checked}", ""]
    L += ["| Question | Engine | Mentioned | Rank | Cited |", "|---|---|---|---|---|"]
    for r in rows:
        L.append(f"| {r['question'][:90]} | {r['engine']} | {'yes' if r['mentioned'] else 'no'} | "
                 f"{r['rank'] if r['rank'] is not None else '-'} | {'yes' if r['domain_cited'] else 'no'} |")
    if cited_elsewhere:
        L += ["", "## Cited instead of you", ""]
        L += [f"- {h}: {c} citation(s)" for h, c in cited_elsewhere.most_common(10)]
        L += ["", "Open the cited pages for your most important questions and compare: what do they answer that your "
              "page doesn't (steps, numbers, examples, first-hand data)? Google says its AI features use the same "
              "ranking and quality systems as Search, so the same fixes help both."]
    if errors:
        L += ["", "## Errors", ""] + [f"- {e}" for e in errors]
    L += ["", "---", "_Checked with [MentionsAPI](https://mentionsapi.com/?utm_source=github&utm_medium=skill"
          "&utm_campaign=google-spam-checker) via google-spam-checker._"]
    with open(os.path.join(args.out, "ai_visibility.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")
    print(json.dumps({k: out[k] for k in ("brand", "domain", "checks", "mentioned", "domain_cited", "errors")}, indent=2))


if __name__ == "__main__":
    main()
