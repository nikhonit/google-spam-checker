#!/usr/bin/env python3
"""
analyze.py - score a crawl for Google spam-update and core-update risk.

Standard library only. Reads the output of crawl.py (manifest.jsonl + pages/), or
any folder of saved .html files (--from-dir), and writes:

  report.md       prioritized human-readable report with fixes
  findings.json   every finding with severity, policy, evidence, affected URLs
  pages.csv       per-page metrics for your own filtering
  groups.csv      per-section (folder / URL-pattern) template analysis

Usage:
  python3 analyze.py audits/example
  python3 analyze.py --from-dir saved_html/ --site https://example.com --out audits/example
"""
import argparse
import csv
import json
import math
import os
import random
import re
import statistics
import sys
import time
import zlib
from collections import Counter, defaultdict
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit

# --------------------------------------------------------------------------------------
# Vocabularies and patterns
# --------------------------------------------------------------------------------------
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta",
        "param", "source", "track", "wbr", "keygen", "command"}
SKIP_TAGS = {"script", "style", "noscript", "template", "svg", "canvas", "iframe", "object", "select"}
BLOCK_TAGS = {"p", "li", "h1", "h2", "h3", "h4", "h5", "h6", "td", "th", "dd", "dt", "blockquote",
              "pre", "figcaption", "div", "section", "article", "tr", "ul", "ol", "table", "main",
              "header", "footer", "nav", "aside", "form", "label", "button", "summary", "details"}
BOILER_TAGS = {"nav", "header", "footer", "aside"}
BOILER_HINT = re.compile(
    r"(^|[\s_-])(nav|navbar|navigation|menu|footer|header|sidebar|breadcrumbs?|cookie|consent|"
    r"related|share|sharing|social|newsletter|subscribe|widget|masthead|topbar|toc|"
    r"advert|ads|promo|popup|modal)([\s_-]|$)", re.I)
COMMENT_HINT = re.compile(r"(^|[\s_-])(comments?|replies|reply|ugc|forum-post|user-content|disqus)([\s_-]|$)", re.I)
HIDDEN_STYLE = re.compile(
    r"display\s*:\s*none|visibility\s*:\s*hidden|font-size\s*:\s*0+(px|em|rem|pt|%)?\s*(;|!|$)|"
    r"opacity\s*:\s*0(\.0+)?\s*(;|!|$)|text-indent\s*:\s*-\d{3,}|(left|top)\s*:\s*-\d{3,}px", re.I)
STOP = set("""a about above after again against all also am an and any are aren't as at be because been
before being below between both but by can can't cannot could couldn't did didn't do does doesn't doing
don't down during each few for from further get got had hadn't has hasn't have haven't having he her here
hers herself him himself his how i if in into is isn't it it's its itself just let's me more most my
myself no nor not now of off on once only or other our ours ourselves out over own same she should so
some such than that that's the their theirs them themselves then there these they this those through to
too under until up us very was we were what when where which while who whom why will with would you your
yours yourself yourselves s t can will just don should now one use using used new like also may make get""".split())
AI_PHRASES = [
    "as an ai language model", "as of my last knowledge update", "as of my knowledge cutoff",
    "in today's fast-paced", "in today's digital age", "in today's digital landscape", "ever-evolving",
    "delve into", "let's delve", "it's important to note that", "it is important to note that",
    "it's worth noting that", "unlock the power", "unleash the power", "harness the power", "game-changer",
    "a testament to", "navigating the complexities", "whether you're a seasoned", "look no further",
    "embark on a journey", "rich tapestry", "elevate your", "seamlessly integrate", "in this comprehensive guide",
    "dive deep into", "plays a crucial role", "plays a pivotal role", "regenerate response",
    "certainly! here", "i hope this helps", "in the realm of", "when it comes to", "at the end of the day",
    "a myriad of", "cutting-edge", "revolutionize the way",
]
PLACEHOLDER = re.compile(r"lorem ipsum|\[insert|\{\{\s*\w|\{%|your[_ ]keyword|click here to edit|"
                         r"\bTODO:|\bundefined undefined\b|\bnull null\b|\[product name\]|\[city\]", re.I)
SPAM_TERMS = re.compile(
    r"\b(viagra|cialis|levitra|tramadol|xanax|phentermine|payday loans?|replica (?:watches|handbags)|"
    r"online casino|casino online|slot gacor|situs slot|slot online|judi online|togel|sbobet|poker online|"
    r"essay writing service|buy (?:instagram |tiktok )?followers|escort service|porn)\b", re.I)
RISKY_VERTICAL = re.compile(
    r"\b(casino|casinos|betting|bet|slots?|gambling|loans?|payday|cbd|vape|vpn|coupons?|promo codes?|"
    r"essay|crypto|forex|dating|escort|weight loss|keto|diet pills|followers)\b", re.I)
MONEY_ANCHOR = re.compile(
    r"\b(best|cheap|cheapest|buy|top|free|online|loans?|casino|bet|betting|cbd|vpn|essay|coupons?|discount|"
    r"deals?|crypto|forex|insurance|lawyer|attorney|seo|backlinks?|followers|reviews?|software|tools?|api|"
    r"services?|agency|near me|price|pricing|download)\b", re.I)
AFFILIATE = re.compile(
    r"amazon\.[a-z.]+/.*[?&]tag=|amzn\.to/|/go/|/recommends?/|/refer/|[?&](ref|aff|affid|affiliate|"
    r"aff_id|tracking_id|irclickid)=|shareasale\.com|awin1\.com|impact\.com|partnerize|clickbank|"
    r"hop\.clickbank|rstyle\.me|skimlinks|avantlink|anrdoezrs|jdoqocy|tkqlhce|dpbolvw|kqzyfj|"
    r"go\.redirectingat|linksynergy|pjtra|tradedoubler|admitad|cj\.com", re.I)
PAID_LABEL = re.compile(r"\b(sponsored (post|content|article)|guest post|write for us|submit a guest post|"
                        r"paid post|partner content|advertorial|this post is sponsored)\b", re.I)
SAFE_SITEWIDE = re.compile(
    r"(twitter|x|linkedin|facebook|instagram|youtube|github|tiktok|threads|medium|discord|reddit|"
    r"apps\.apple|play\.google|producthunt|g2|capterra|trustpilot|stripe|google|cloudflare|"
    r"wordpress|shopify|webflow|framer|vercel|netlify|wix|squarespace)\.", re.I)
QUESTION_START = re.compile(
    r"^(how|what|why|when|where|which|who|whom|whose|can|could|should|would|is|are|does|do|did|will|"
    r"was|were|has|have)\b", re.I)
REAL_QUESTION = re.compile(
    r"^(how (do|does|did|can|could|to|much|many|long|often|should|would|is|are)|what (is|are|was|does|do|should|can)|"
    r"why (do|does|did|is|are|was|should|can)|when (do|does|is|should|can)|where (do|does|is|can)|which|who (is|are)|"
    r"can|could|should|is|are|does|do|will|would)\b", re.I)
FIRST_HAND = re.compile(
    r"\b(we tested|i tested|we tried|i tried|our test|in our tests?|our data|our analysis|we analy[sz]ed|"
    r"we found|we measured|our research|our survey|case study|hands-on|we benchmarked|our benchmark|"
    r"in my experience|we built|our customers|screenshot)\b", re.I)
EXAMPLE_HINT = re.compile(r"\b(for example|for instance|e\.g\.|such as|step \d|example:)", re.I)
UTILITY_URL = re.compile(
    r"/(login|log-in|signin|sign-in|signup|sign-up|register|cart|checkout|account|dashboard|app|"
    r"contact|privacy|terms|legal|cookies?|gdpr|imprint|impressum|pricing|search|tags?|"
    r"author|authors|page/\d+|status|careers|jobs)(/|$)", re.I)
ARTICLE_URL = re.compile(r"/(blog|blogs|guide|guides|article|articles|post|posts|learn|resources|news|"
                         r"insights|academy|tutorials?|how-to|knowledge|kb|docs)(/|$)", re.I)
TRUST_PAGES = {
    "about": re.compile(r"/(about|about-us|company|who-we-are|team)(/|$)", re.I),
    "contact": re.compile(r"/(contact|contact-us|support|help)(/|$)|^mailto:", re.I),
    "privacy": re.compile(r"/(privacy|privacy-policy)(/|$)", re.I),
    "terms": re.compile(r"/(terms|terms-of-service|terms-and-conditions|tos|legal)(/|$)", re.I),
}
OBFUSCATION = re.compile(r"eval\s*\(\s*(atob|unescape|function\s*\(\s*p\s*,\s*a\s*,\s*c\s*,\s*k)|"
                         r"String\.fromCharCode\((\s*\d+\s*,){20,}|document\.write\s*\(\s*unescape", re.I)
JS_REDIRECT = re.compile(
    r"(?:window\.|document\.|top\.|self\.)?location(?:\.href)?\s*=\s*['\"]((?:https?:)?//[^'\"/\s]+)|"
    r"location\.(?:replace|assign)\(\s*['\"]((?:https?:)?//[^'\"/\s]+)", re.I)
CONDITIONAL_REDIRECT = re.compile(r"navigator\.userAgent|document\.referrer|googlebot|bingbot", re.I)

SEV_ORDER = {"high": 0, "medium": 1, "low": 2, "info": 3}


# --------------------------------------------------------------------------------------
# HTML parsing
# --------------------------------------------------------------------------------------
class PageParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []          # [tag, flags]
        self.chunks = []         # ("t", text, flags) | ("b",) block break | ("h", level, text)
        self.title = None
        self._in_title = False
        self._title_buf = []
        self.meta = {}
        self.canonical = None
        self.hreflang = []
        self.lang = ""
        self.links = []
        self._a = None
        self.images = []
        self.iframes = []
        self.scripts = []        # dicts: src, type, text
        self._script = None
        self.jsonld = []
        self.headings = []       # (level, text, flags)
        self._h = None
        self.paragraphs = []     # word counts of <p> in main content
        self._p = None
        self.times = []
        self.tables = 0
        self.ordered_lists = 0
        self.code_blocks = 0
        self.videos = 0
        self.forms = 0
        self.has_main = False
        self.rel_author = False

    # ---- flag helpers
    def flags(self):
        f = {"skip": False, "boiler": False, "hidden": False, "footer": False, "comment": False, "main": False}
        for _, fl in self.stack:
            for k, v in fl.items():
                if v:
                    f[k] = True
        return f

    def _own_flags(self, tag, a):
        cls = " ".join([a.get("class") or "", a.get("id") or ""])
        role = (a.get("role") or "").lower()
        style = a.get("style") or ""
        fl = {}
        if tag in SKIP_TAGS:
            fl["skip"] = True
        if tag in BOILER_TAGS or role in ("navigation", "banner", "contentinfo", "complementary") \
                or (cls.strip() and BOILER_HINT.search(cls)):
            fl["boiler"] = True
        if tag == "footer" or role == "contentinfo" or re.search(r"footer", cls, re.I):
            fl["footer"] = True
        if "hidden" in a or HIDDEN_STYLE.search(style):
            fl["hidden"] = True
        if cls.strip() and COMMENT_HINT.search(cls):
            fl["comment"] = True
        if tag in ("main", "article") or role == "main":
            fl["main"] = True
            self.has_main = True
        return fl

    def _block(self):
        self.chunks.append(("b",))

    # ---- parser callbacks
    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        a = {k.lower(): (v if v is not None else "") for k, v in attrs}
        if tag == "html":
            self.lang = a.get("lang", "").lower()
        if tag == "meta":
            name = (a.get("name") or a.get("property") or a.get("http-equiv") or "").lower()
            if name:
                self.meta.setdefault(name, a.get("content", ""))
            return
        if tag == "link":
            rel = (a.get("rel") or "").lower()
            if "canonical" in rel and a.get("href"):
                self.canonical = a["href"]
            if "alternate" in rel and a.get("hreflang"):
                self.hreflang.append((a["hreflang"].lower(), a.get("href", "")))
            if rel == "author":
                self.rel_author = True
            return
        if tag == "img":
            fl = self.flags()
            self.images.append({"src": a.get("src") or a.get("data-src") or "", "alt": a.get("alt"),
                                "boiler": fl["boiler"]})
            return
        if tag == "br":
            self._block()
            return
        if tag in VOID:
            return
        if tag == "title" and self.title is None and not any(t == "svg" for t, _ in self.stack):
            self._in_title = True
        own = self._own_flags(tag, a)
        if tag == "script":
            self._script = {"src": a.get("src", ""), "type": (a.get("type") or "").lower(), "text": []}
        if tag == "iframe":
            self.iframes.append({"src": a.get("src", ""), "width": a.get("width", ""), "height": a.get("height", ""),
                                 "hidden": bool(own.get("hidden") or self.flags()["hidden"])})
            if re.search(r"youtube|vimeo|wistia|loom", a.get("src", ""), re.I):
                self.videos += 1
        if tag == "video":
            self.videos += 1
        if tag == "table":
            self.tables += 1
        if tag == "ol":
            self.ordered_lists += 1
        if tag == "pre":
            self.code_blocks += 1
        if tag == "form":
            self.forms += 1
        if tag == "time" and a.get("datetime"):
            self.times.append(a["datetime"])
        if tag in BLOCK_TAGS:
            self._block()
        self.stack.append([tag, own])
        fl = self.flags()
        if tag == "a":
            self._a = {"href": a.get("href", ""), "rel": (a.get("rel") or "").lower(), "text": [],
                       "hidden": fl["hidden"], "footer": fl["footer"], "boiler": fl["boiler"],
                       "comment": fl["comment"], "main": fl["main"], "img": False}
        if tag == "img" and self._a is not None:
            self._a["img"] = True
        if re.fullmatch(r"h[1-6]", tag):
            self._h = {"level": int(tag[1]), "text": [], "flags": fl}
        if tag == "p" and not fl["skip"]:
            self._p = {"text": [], "flags": fl}

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag.lower() not in VOID:
            self.handle_endtag(tag)

    def _finalize(self, tag):
        if tag == "a" and self._a is not None:
            self._a["text"] = " ".join(" ".join(self._a["text"]).split())
            self.links.append(self._a)
            self._a = None
        elif re.fullmatch(r"h[1-6]", tag) and self._h is not None:
            text = " ".join(" ".join(self._h["text"]).split())
            self.headings.append((self._h["level"], text, self._h["flags"]))
            if not self._h["flags"]["skip"]:
                self.chunks.append(("h", self._h["level"], text, self._h["flags"]))
            self._h = None
        elif tag == "p" and self._p is not None:
            text = " ".join(" ".join(self._p["text"]).split())
            fl = self._p["flags"]
            if text and not fl["boiler"] and not fl["hidden"]:
                self.paragraphs.append(len(text.split()))
            self._p = None
        elif tag == "script" and self._script is not None:
            text = "".join(self._script["text"])
            self._script["text"] = text
            if "ld+json" in self._script["type"]:
                self.jsonld.append(text)
            self.scripts.append(self._script)
            self._script = None
        elif tag == "title" and self._in_title:
            self.title = " ".join("".join(self._title_buf).split())
            self._in_title = False

    def handle_endtag(self, tag):
        tag = tag.lower()
        if tag in VOID:
            return
        idx = None
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i][0] == tag:
                idx = i
                break
        if idx is None:
            if tag == "title":
                self._finalize("title")
            return
        while len(self.stack) > idx:
            t, _ = self.stack.pop()
            self._finalize(t)
            if t in BLOCK_TAGS:
                self._block()

    def handle_data(self, data):
        if self._script is not None and self.stack and self.stack[-1][0] == "script":
            self._script["text"].append(data)
            return
        if self._in_title:
            self._title_buf.append(data)
            return
        if not data.strip():
            return
        fl = self.flags()
        if fl["skip"]:
            return
        if self._a is not None:
            self._a["text"].append(data)
        if self._h is not None:
            self._h["text"].append(data)
            return  # heading text is emitted as an "h" chunk
        if self._p is not None:
            self._p["text"].append(data)
        self.chunks.append(("t", data, fl))

    def close(self):
        try:
            super().close()
        except Exception:
            pass
        while self.stack:
            t, _ = self.stack.pop()
            self._finalize(t)
        if self._in_title:
            self._finalize("title")


def words_of(text):
    return re.findall(r"[^\W_]+(?:'[^\W_]+)?", text.lower())


def cjk_share(text):
    if not text:
        return 0.0
    cjk = len(re.findall(r"[぀-ヿ一-鿿가-힯]", text))
    return cjk / max(1, len(text))


def norm_host(h):
    h = (h or "").lower().split(":")[0]
    return h[4:] if h.startswith("www.") else h


def registrable(h):
    parts = norm_host(h).split(".")
    if len(parts) >= 3 and parts[-2] in ("co", "com", "org", "net", "gov", "ac", "edu") and len(parts[-1]) == 2:
        return ".".join(parts[-3:])
    return ".".join(parts[-2:])


# --------------------------------------------------------------------------------------
# Per-page extraction
# --------------------------------------------------------------------------------------
def build_text(p):
    """Return (main_lines, all_lines, hidden_words, sections) using the best available content scope."""
    def collect(pred):
        lines, cur = [], []
        for c in p.chunks:
            if c[0] == "b":
                if cur:
                    lines.append(" ".join(" ".join(cur).split()))
                    cur = []
            elif c[0] == "h":
                if cur:
                    lines.append(" ".join(" ".join(cur).split()))
                    cur = []
                if pred(c[3]):
                    lines.append(c[2])
            elif pred(c[2]):
                cur.append(c[1])
        if cur:
            lines.append(" ".join(" ".join(cur).split()))
        return [l for l in lines if l]

    visible = lambda f: not f["hidden"]
    strict = collect(lambda f: visible(f) and f["main"] and not f["boiler"])
    nonboiler = collect(lambda f: visible(f) and not f["boiler"])
    everything = collect(visible)
    wc = lambda ls: sum(len(words_of(l)) for l in ls)
    if p.has_main and wc(strict) >= 50:
        main, scope = strict, "main"
    elif wc(nonboiler) >= 0.2 * max(1, wc(everything)) and wc(nonboiler) > 0:
        main, scope = nonboiler, "nonboiler"
    else:
        main, scope = everything, "all"

    hidden_words = 0
    for c in p.chunks:
        if c[0] == "t" and c[2]["hidden"]:
            hidden_words += len(words_of(c[1]))

    # sections: words following each heading, within the chosen scope
    pred = {"main": lambda f: visible(f) and f["main"] and not f["boiler"],
            "nonboiler": lambda f: visible(f) and not f["boiler"],
            "all": visible}[scope]
    sections, cur = [], None
    for c in p.chunks:
        if c[0] == "h" and pred(c[3]):
            cur = {"level": c[1], "heading": c[2], "words": 0}
            sections.append(cur)
        elif c[0] == "t" and cur is not None and pred(c[2]):
            cur["words"] += len(words_of(c[1]))
    return main, everything, hidden_words, sections, scope


def parse_jsonld(blocks):
    items, errors = [], 0
    for b in blocks:
        b = b.strip()
        if not b:
            continue
        try:
            data = json.loads(b)
        except Exception:
            errors += 1
            continue
        stack = [data]
        while stack:
            x = stack.pop()
            if isinstance(x, list):
                stack.extend(x)
            elif isinstance(x, dict):
                if "@type" in x:
                    items.append(x)
                for v in x.values():
                    if isinstance(v, (list, dict)):
                        stack.append(v)
    return items, errors


def types_of(item):
    t = item.get("@type")
    return [t] if isinstance(t, str) else [x for x in (t or []) if isinstance(x, str)]


def analyze_page(rec, html, site_host, brand_tokens):
    p = PageParser()
    try:
        p.feed(html)
    except Exception:
        pass
    p.close()
    url = rec["url"]
    main_lines, all_lines, hidden_words, sections, scope = build_text(p)
    main_text = "\n".join(main_lines)
    words = words_of(main_text)
    n_words = len(words) + int(len(re.findall(r"[぀-ヿ一-鿿]", main_text)) / 2)
    content_words = [w for w in words if w not in STOP and len(w) > 2 and not w.isdigit()]
    m = {"url": url, "status": rec.get("status"), "words": n_words, "scope": scope,
         "title": p.title or "", "lang": p.lang}

    # --- indexability
    robots_meta = (p.meta.get("robots", "") + "," + p.meta.get("googlebot", "")).lower()
    xrt = (rec.get("x_robots_tag") or "").lower()
    m["noindex"] = "noindex" in robots_meta or "noindex" in xrt
    canon = urljoin(rec.get("final_url") or url, p.canonical) if p.canonical else ""
    m["canonical"] = canon
    canon_norm = canon.rstrip("/").split("#")[0]
    final_norm = (rec.get("final_url") or url).rstrip("/").split("#")[0].split("?")[0]
    m["canonical_other"] = bool(canon) and canon_norm.split("?")[0] != final_norm
    m["canonical_offsite"] = bool(canon) and norm_host(urlsplit(canon).netloc) != site_host
    m["indexable"] = (rec.get("status") == 200 and not m["noindex"] and not m["canonical_other"]
                      and norm_host(urlsplit(rec.get("final_url") or url).netloc) == site_host)
    m["meta_description"] = p.meta.get("description", "").strip()
    m["h1"] = [h[1] for h in p.headings if h[0] == 1 and h[1]]
    m["hreflang_count"] = len(p.hreflang)
    m["utility"] = bool(UTILITY_URL.search(urlsplit(url).path))

    # --- keyword stuffing
    cnt = Counter(w for w in content_words if w not in brand_tokens)
    top_word, top_n = (cnt.most_common(1)[0] if cnt else ("", 0))
    m["top_word"] = top_word
    m["top_word_density"] = round(top_n / max(1, len(content_words)), 4)
    tri = Counter()
    for i in range(len(words) - 2):
        g = words[i:i + 3]
        if sum(1 for w in g if w in STOP) <= 1 and not any(w in brand_tokens for w in g):
            tri[" ".join(g)] += 1
    top_tri, top_tri_n = (tri.most_common(1)[0] if tri else ("", 0))
    m["top_trigram"], m["top_trigram_count"] = top_tri, top_tri_n
    list_lines = 0
    for line in main_lines:
        segs = [s.strip() for s in re.split(r"[,|•·;]", line) if s.strip()]
        if len(segs) >= 20 and statistics.mean(len(s.split()) for s in segs) <= 3:
            list_lines += 1
    m["keyword_list_blocks"] = list_lines
    m["phone_numbers"] = len(re.findall(r"\+?\d[\d\s().-]{8,}\d", main_text))

    # --- paragraphs / chunking / depth
    paras = p.paragraphs
    m["paragraphs"] = len(paras)
    m["avg_para_words"] = round(statistics.mean(paras), 1) if paras else 0
    m["short_para_share"] = round(sum(1 for x in paras if x < 12) / len(paras), 2) if paras else 0
    main_heads = [s for s in sections]
    m["headings"] = len(main_heads)
    m["headings_per_100w"] = round(100 * len(main_heads) / max(1, n_words), 2)
    q_secs = [s for s in sections if s["heading"].strip().endswith("?") or QUESTION_START.match(s["heading"].strip())]
    m["question_headings"] = len(q_secs)
    m["question_list"] = [s["heading"].strip() for s in q_secs if 3 <= len(s["heading"].split()) <= 25
                          and (s["heading"].strip().endswith("?") or REAL_QUESTION.match(s["heading"].strip()))]
    m["shallow_answers"] = sum(1 for s in q_secs if s["words"] < 40)
    m["median_answer_words"] = int(statistics.median([s["words"] for s in q_secs])) if q_secs else 0
    m["tables"], m["ordered_lists"], m["code_blocks"], m["videos"] = p.tables, p.ordered_lists, p.code_blocks, p.videos
    m["first_hand_hits"] = len(FIRST_HAND.findall(main_text))
    m["example_hits"] = len(EXAMPLE_HINT.findall(main_text))
    content_imgs = [i for i in p.images if not i["boiler"]]
    m["images"] = len(content_imgs)
    m["images_missing_alt"] = sum(1 for i in p.images if i["alt"] is None)

    # --- AI / placeholder / hacked signals
    low = main_text.lower()
    m["ai_phrases"] = sorted({ph for ph in AI_PHRASES if ph in low})
    m["placeholders"] = len(PLACEHOLDER.findall(main_text))
    full_visible = "\n".join(all_lines)
    m["spam_terms"] = sorted({t.lower() for t in SPAM_TERMS.findall(full_visible + " " + (p.title or ""))})
    m["cjk_share"] = round(cjk_share(full_visible), 3)
    m["paid_label"] = bool(PAID_LABEL.search(full_visible))

    # --- links
    page_host = site_host
    ext, internal = [], []
    for ln in p.links:
        href = (ln["href"] or "").strip()
        if not href or href.startswith(("#", "javascript:", "mailto:", "tel:")):
            if href.startswith("mailto:"):
                internal.append({**ln, "abs": href})
            continue
        absu = urljoin(rec.get("final_url") or url, href)
        host = norm_host(urlsplit(absu).netloc)
        item = {**ln, "abs": absu, "host": host}
        if host == page_host or host.endswith("." + page_host):
            internal.append(item)
        elif host:
            ext.append(item)
    m["internal_links"] = [l["abs"].split("#")[0] for l in internal]
    m["external_links"] = len(ext)
    def followed(l):
        return not re.search(r"nofollow|sponsored|ugc", l["rel"])
    m["ext_followed"] = sum(1 for l in ext if followed(l))
    m["hidden_ext_links"] = [l["abs"] for l in ext if l["hidden"]]
    m["hidden_words"] = hidden_words
    m["one_char_ext_anchors"] = [l["abs"] for l in ext if len(l["text"].strip()) == 1 and not l["img"]]
    brand_re = re.compile("|".join(re.escape(b) for b in brand_tokens) or r"^\b$", re.I)

    def commercial(l):
        t = l["text"].strip()
        if len(t.split()) < 2 or l["img"]:
            return False
        dom_tokens = re.split(r"[.-]", l["host"])
        if any(tok and len(tok) > 3 and tok in t.lower().replace(" ", "") for tok in dom_tokens):
            # anchor contains the target's own brand/domain -> branded, not exact-match
            if not re.search(r"\b(best|cheap|buy|top)\b", t, re.I):
                return False
        return bool(MONEY_ANCHOR.search(t))
    m["commercial_followed_ext"] = [{"url": l["abs"], "anchor": l["text"][:80]} for l in ext
                                    if followed(l) and commercial(l) and not l["boiler"] and not l["footer"]]
    m["footer_ext"] = [{"host": l["host"], "url": l["abs"], "anchor": l["text"][:80], "followed": followed(l)}
                       for l in ext if (l["footer"] or l["boiler"])]
    m["ugc_unqualified"] = sum(1 for l in ext if l["comment"] and followed(l))
    aff = [l for l in ext + internal if AFFILIATE.search(l.get("abs", ""))]
    m["affiliate_links"] = len(aff)
    m["affiliate_unqualified"] = sum(1 for l in aff if "sponsored" not in l["rel"] and "nofollow" not in l["rel"])
    main_links = [l["abs"].split("#")[0] for l in internal + ext if not l["boiler"] and not l["hidden"]]
    m["main_links"] = main_links

    # --- scripts / redirects / hidden iframes
    inline = [s["text"] for s in p.scripts if not s["src"] and "ld+json" not in s["type"]]
    m["scripts"] = len(p.scripts)
    js_redirects, cond = [], False
    for s in inline:
        for mm in JS_REDIRECT.finditer(s):
            target = (mm.group(1) or mm.group(2) or "").lstrip("/")
            th = norm_host(target.replace("https:", "").replace("http:", "").lstrip("/"))
            if th and th != site_host and not th.endswith("." + site_host):
                js_redirects.append(th)
                if CONDITIONAL_REDIRECT.search(s):
                    cond = True
    m["js_redirect_hosts"] = sorted(set(js_redirects))
    m["conditional_redirect"] = cond
    refresh = p.meta.get("refresh", "")
    rm = re.search(r"url\s*=\s*['\"]?([^'\";]+)", refresh, re.I)
    m["meta_refresh_offsite"] = bool(rm) and norm_host(urlsplit(urljoin(url, rm.group(1).strip())).netloc) not in ("", site_host)
    m["obfuscated_js"] = sum(1 for s in inline if OBFUSCATION.search(s) or re.search(r"[A-Za-z0-9+/]{3000,}={0,2}", s))
    m["back_button_js"] = any(("pushState" in s or "replaceState" in s) and "popstate" in s for s in inline)
    m["hidden_iframes"] = [f["src"] for f in p.iframes if f["hidden"] or (f["width"] in ("0", "1") and f["height"] in ("0", "1"))]

    # --- structured data / E-E-A-T
    items, ld_errors = parse_jsonld(p.jsonld)
    tset = set(t for it in items for t in types_of(it))
    m["schema_types"] = sorted(tset)
    m["jsonld_errors"] = ld_errors
    m["is_article"] = bool(tset & {"Article", "BlogPosting", "NewsArticle", "TechArticle", "HowTo"}) or \
        bool(ARTICLE_URL.search(urlsplit(url).path))
    m["has_author"] = bool(p.meta.get("author") or p.rel_author or
                           any("author" in it for it in items) or
                           re.search(r'class="[^"]*(author|byline)', html[:200000], re.I))
    dates = [it.get(k) for it in items for k in ("dateModified", "datePublished") if isinstance(it.get(k), str)]
    dates += [p.meta.get(k) for k in ("article:modified_time", "article:published_time") if p.meta.get(k)]
    dates += p.times
    m["dates"] = sorted({d[:10] for d in dates if d and re.match(r"\d{4}-\d{2}-\d{2}", d)})
    faq_qs = []
    for it in items:
        if "FAQPage" in types_of(it):
            for q in (it.get("mainEntity") or []):
                if isinstance(q, dict) and isinstance(q.get("name"), str):
                    faq_qs.append(q["name"])
    vis_norm = re.sub(r"\W+", " ", full_visible.lower())
    m["faq_schema_questions"] = len(faq_qs)
    m["faq_schema_not_visible"] = sum(1 for q in faq_qs if re.sub(r"\W+", " ", q.lower()).strip()[:60] not in vis_norm)
    m["self_serving_rating"] = any("aggregateRating" in it and set(types_of(it)) & {"Organization", "LocalBusiness", "Corporation"}
                                   for it in items)
    org = [it for it in items if set(types_of(it)) & {"Organization", "Corporation", "LocalBusiness", "SoftwareApplication",
                                                       "WebApplication", "Product"}]
    m["org_schema"] = bool(org)
    m["same_as"] = sum(len(it.get("sameAs") or []) if isinstance(it.get("sameAs"), list) else (1 if it.get("sameAs") else 0)
                       for it in items)
    m["_main_lines"] = main_lines
    m["_content_words"] = content_words
    return m


# --------------------------------------------------------------------------------------
# Site-level helpers
# --------------------------------------------------------------------------------------
NUM_PERM = 64
_P = (1 << 61) - 1
_rnd = random.Random(42)
_A = [_rnd.randrange(1, _P) for _ in range(NUM_PERM)]
_B = [_rnd.randrange(0, _P) for _ in range(NUM_PERM)]


def minhash(words, k=5):
    if len(words) < k:
        sh = {" ".join(words)} if words else set()
    else:
        sh = {" ".join(words[i:i + k]) for i in range(len(words) - k + 1)}
    if not sh:
        return None
    hs = [zlib.crc32(s.encode("utf-8")) for s in sh]
    return [min((a * h + b) % _P for h in hs) for a, b in zip(_A, _B)]


def mh_sim(a, b):
    if a is None or b is None:
        return 0.0
    return sum(1 for x, y in zip(a, b) if x == y) / NUM_PERM


def slug_tokens(url):
    path = urlsplit(url).path.rstrip("/")
    last = path.split("/")[-1] if path else ""
    last = re.sub(r"\.(html?|php|aspx?)$", "", last)
    return path.rsplit("/", 1)[0] if "/" in path else "", [t for t in re.split(r"[-_]", last.lower()) if t]


def skeletons(url):
    prefix, toks = slug_tokens(url)
    out = []
    if not 2 <= len(toks) <= 12:
        return out
    for i in range(len(toks)):
        t = toks[:]
        t[i] = "*"
        if any(len(x) >= 2 and x != "*" for x in t):
            out.append((prefix + "/" + "-".join(t), 1))
    if len(toks) <= 6:
        for i in range(len(toks)):
            for j in range(i + 1, len(toks)):
                t = toks[:]
                t[i] = t[j] = "*"
                fixed = [x for x in t if x != "*"]
                if fixed and any(len(x) >= 2 for x in fixed):
                    out.append((prefix + "/" + "-".join(t), 2))
    return out


def folder_of(url):
    path = urlsplit(url).path.strip("/")
    if not path:
        return "(home)"
    return "/" + path.split("/")[0] + "/" if "/" in path else "(root pages)"


def cosine(c1, c2):
    keys = set(c1) | set(c2)
    dot = sum(c1.get(k, 0) * c2.get(k, 0) for k in keys)
    n1 = math.sqrt(sum(v * v for v in c1.values()))
    n2 = math.sqrt(sum(v * v for v in c2.values()))
    return dot / (n1 * n2) if n1 and n2 else 0.0


# --------------------------------------------------------------------------------------
# Findings
# --------------------------------------------------------------------------------------
class Findings:
    def __init__(self):
        self.items = []

    def add(self, fid, area, severity, title, policy, pages, evidence, fix, confidence="medium"):
        pages = list(dict.fromkeys(pages))
        self.items.append({"id": fid, "area": area, "severity": severity, "title": title, "policy": policy,
                           "pages_affected": len(pages), "examples": pages[:8], "evidence": evidence,
                           "fix": fix, "confidence": confidence})


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("crawl_dir", nargs="?", help="Output folder of crawl.py")
    ap.add_argument("--from-dir", help="Folder of saved .html files (no manifest needed)")
    ap.add_argument("--site", help="Site origin when using --from-dir, e.g. https://example.com")
    ap.add_argument("--out", help="Where to write the report (default: crawl_dir)")
    ap.add_argument("--thin-words", type=int, default=250)
    ap.add_argument("--min-group", type=int, default=8, help="Minimum pages for a section/pattern analysis")
    ap.add_argument("--brand", action="append", default=[], help="Brand words to ignore in keyword density")
    args = ap.parse_args()

    # ---------- load pages
    recs, meta = [], {}
    if args.from_dir:
        base_dir = args.from_dir
        out_dir = args.out or base_dir
        site = args.site
        url_map = {}
        map_path = os.path.join(base_dir, "_urls.json")
        if os.path.exists(map_path):
            url_map = json.load(open(map_path))
        for fn in sorted(os.listdir(base_dir)):
            if not fn.lower().endswith((".html", ".htm")):
                continue
            html = open(os.path.join(base_dir, fn), encoding="utf-8", errors="replace").read()
            m = re.search(r'<link[^>]+rel=["\']canonical["\'][^>]*href=["\']([^"\']+)', html, re.I) or \
                re.search(r'<meta[^>]+property=["\']og:url["\'][^>]*content=["\']([^"\']+)', html, re.I)
            if fn in url_map:
                url = url_map[fn]
            elif m:
                url = m.group(1)
            else:  # file name convention: path with "__" for "/", "index" for the homepage
                stem = fn.rsplit(".", 1)[0]
                path = "" if stem == "index" else stem.replace("__", "/")
                url = (site.rstrip("/") + "/" + path) if site else fn
            recs.append({"id": fn, "url": url, "final_url": url, "status": 200, "file": fn, "in_sitemap": None,
                         "x_robots_tag": "", "googlebot": None, "_html": html})
        if not site and recs:
            site = "{0.scheme}://{0.netloc}".format(urlsplit(recs[0]["url"]))
        meta = {"origin": site, "site_host": norm_host(urlsplit(site or "").netloc), "mode": "from-dir",
                "sitemap_url_count": 0}
    else:
        if not args.crawl_dir:
            sys.exit("Give a crawl directory or --from-dir")
        base_dir = args.crawl_dir
        out_dir = args.out or base_dir
        meta = json.load(open(os.path.join(base_dir, "crawl_meta.json")))
        for line in open(os.path.join(base_dir, "manifest.jsonl")):
            r = json.loads(line)
            if r.get("file"):
                r["_html"] = open(os.path.join(base_dir, r["file"]), encoding="utf-8", errors="replace").read()
            recs.append(r)
    os.makedirs(out_dir, exist_ok=True)
    site_host = norm_host(meta.get("site_host") or "")
    brand_tokens = set(t for t in re.split(r"[.-]", site_host) if len(t) > 2 and t not in ("www", "com", "net", "org", "app", "pro", "dev", "xyz"))
    brand_tokens |= {b.lower() for b in args.brand}
    print(f"[analyze] {len(recs)} records for {site_host}", file=sys.stderr)

    pages = []
    for r in recs:
        if not r.get("_html"):
            continue
        m = analyze_page(r, r["_html"], site_host, brand_tokens)
        m["in_sitemap"] = r.get("in_sitemap")
        m["depth"] = r.get("depth")
        m["final_url"] = r.get("final_url")
        m["_rec"] = r
        pages.append(m)
    if not pages:
        sys.exit("No HTML pages to analyze.")
    ok = [p for p in pages if p["status"] == 200]
    idx = [p for p in ok if p["indexable"]]
    content_pages = [p for p in idx if not p["utility"]]
    F = Findings()
    N = max(1, len(idx))

    # ---------- render check
    med_words = statistics.median([p["words"] for p in ok]) if ok else 0
    med_scripts = statistics.median([p["scripts"] for p in ok]) if ok else 0
    js_rendered = med_words < 60 and med_scripts >= 4
    if js_rendered:
        F.add("render", "technical", "high", "Pages look client-side rendered: the raw HTML has almost no text",
              "Crawlability / JavaScript SEO",
              [p["url"] for p in ok][:8],
              f"Median visible words in raw HTML: {med_words}; median scripts: {med_scripts}.",
              "Results for content checks are unreliable until you re-run on rendered HTML (see SKILL.md, "
              "rendered fallback). For Google: serve the main content in the initial HTML (SSR/SSG/prerender); "
              "Googlebot renders JS but with delay and less reliably, and many AI crawlers do not render at all.",
              "high")

    # ---------- line document frequency (boilerplate vs unique text)
    df = Counter()
    for p in pages:
        seen = set()
        for l in p["_main_lines"]:
            k = " ".join(l.lower().split())
            if len(k.split()) >= 4 and k not in seen:
                seen.add(k)
                df[k] += 1
    for p in pages:
        uniq = 0
        for l in p["_main_lines"]:
            k = " ".join(l.lower().split())
            if df.get(k, 1) <= 2:
                uniq += len(words_of(l))
        p["unique_words"] = uniq
        p["unique_share"] = round(uniq / max(1, p["words"]), 2)
        p["_mh"] = minhash(words_of(" ".join(p["_main_lines"])))

    # ---------- groups: folders + URL-pattern skeletons
    groups = defaultdict(list)
    for p in idx:
        groups[("folder", folder_of(p["url"]))].append(p)
    sk_count = Counter()
    page_sks = {}
    for p in idx:
        sks = skeletons(p["url"])
        page_sks[p["url"]] = sks
        for s, _ in sks:
            sk_count[s] += 1
    for p in idx:
        best = None
        for s, wild in page_sks[p["url"]]:
            if sk_count[s] >= args.min_group:
                key = (sk_count[s], -wild)
                if best is None or key > best[0]:
                    best = (key, s)
        if best:
            groups[("pattern", best[1])].append(p)

    group_rows = []
    rnd = random.Random(3)
    flagged_by_pattern = set()
    for (kind, name), gp in sorted(groups.items(), key=lambda kv: (kv[0][0] != "pattern", -len(kv[1]))):
        n = len(gp)
        if n < (args.min_group if kind == "pattern" else max(3, args.min_group // 2)):
            continue
        sample = gp if n <= 60 else rnd.sample(gp, 60)
        sims = []
        for i in range(len(sample)):
            for j in range(i + 1, len(sample)):
                sims.append(mh_sim(sample[i]["_mh"], sample[j]["_mh"]))
        med_sim = statistics.median(sims) if sims else 0
        med_w = statistics.median([x["words"] for x in gp])
        med_u = statistics.median([x["unique_words"] for x in gp])
        # funnel: share of pages whose main links all point at one common target
        tgt = Counter()
        for x in gp:
            for t in set(l for l in x["main_links"] if l.rstrip("/") != x["url"].rstrip("/")):
                tgt[t] += 1
        top_t, top_c = (tgt.most_common(1)[0] if tgt else ("", 0))
        funnel = top_c / n if n else 0
        avg_main_links = statistics.mean([len(set(x["main_links"])) for x in gp])
        in_sitemap_share = sum(1 for x in gp if x.get("in_sitemap")) / n
        row = {"kind": kind, "name": name, "pages": n, "median_similarity": round(med_sim, 2),
               "median_words": int(med_w), "median_unique_words": int(med_u),
               "funnel_target": top_t, "funnel_share": round(funnel, 2),
               "avg_main_links": round(avg_main_links, 1), "in_sitemap_share": round(in_sitemap_share, 2),
               "verdict": "ok"}
        urls = [x["url"] for x in gp]
        templated = med_sim >= 0.45 and n >= args.min_group
        covered = kind == "folder" and sum(1 for u in urls if u in flagged_by_pattern) >= 0.8 * n
        if covered:
            row["verdict"] = "see pattern finding"
        elif kind == "pattern" and templated:
            flagged_by_pattern.update(urls)
            row["verdict"] = "doorway-like pattern"
            sev = "high" if (med_u < 150 or funnel >= 0.8) else "medium"
            F.add(f"doorway:{name}", "spam", sev,
                  f"URL pattern {name} = {n} near-identical pages with one word swapped",
                  "Doorway abuse / Scaled content abuse",
                  urls, f"Median similarity {med_sim:.2f}; median unique words {int(med_u)}; "
                        f"{int(funnel*100)}% of pages funnel to {top_t or 'n/a'}.",
                  "Pick the 10-20% of variants with real demand and genuinely different answers (data, examples, "
                  "local/specific facts) and make each substantially unique. Merge the rest into one strong hub page "
                  "(301 or noindex the variants), and link variants from a browsable hierarchy instead of relying on "
                  "the sitemap. Google's November 2026 core update losses were concentrated in exactly these "
                  "templated folders.", "high" if med_sim >= 0.6 else "medium")
        elif kind == "folder" and templated and n >= 20:
            row["verdict"] = "templated at scale"
            sev = "high" if med_u < 120 else "medium"
            F.add(f"scaled:{name}", "spam", sev,
                  f"Section {name}: {n} pages built from one template with little unique text",
                  "Scaled content abuse",
                  urls, f"Median similarity {med_sim:.2f}; median words {int(med_w)}, of which unique {int(med_u)}.",
                  "Audit the section as a unit: keep pages that have their own data, analysis or utility; enrich "
                  "or merge the rest; noindex pages that exist only to catch a keyword variant. Put any remaining "
                  "experimental programmatic pages in a clearly separated folder so a hit stays contained.",
                  "high" if med_sim >= 0.6 else "medium")
        elif n >= 20 and med_w < args.thin_words:
            row["verdict"] = "thin section"
            F.add(f"thin-section:{name}", "core", "medium",
                  f"Section {name}: {n} indexable pages with a median of {int(med_w)} words",
                  "Helpful content / page quality", urls,
                  f"Median words {int(med_w)}, median unique words {int(med_u)}.",
                  "If these are tool or listing pages, add the explanation people need around the tool (what it does, "
                  "limits, examples, FAQs answered properly). If they are placeholders, noindex them until they have "
                  "substance.")
        group_rows.append(row)

    # near-duplicate pairs across the whole site
    dupes = []
    pool = idx if len(idx) <= 700 else rnd.sample(idx, 700)
    for i in range(len(pool)):
        for j in range(i + 1, len(pool)):
            a, b = pool[i], pool[j]
            if a["words"] < 80 or b["words"] < 80:
                continue
            s = mh_sim(a["_mh"], b["_mh"])
            if s >= 0.85:
                dupes.append((s, a["url"], b["url"]))
    if dupes:
        dupes.sort(reverse=True)
        involved = [u for _, a, b in dupes for u in (a, b)]
        F.add("near-duplicates", "core", "medium" if len(dupes) >= 5 else "low",
              f"{len(dupes)} pairs of near-duplicate indexable pages",
              "Duplicate content / Doorway abuse (when intentional)", involved,
              "Top pairs: " + "; ".join(f"{a} = {b} ({s:.2f})" for s, a, b in dupes[:5]),
              "Consolidate each pair: keep the stronger URL, 301 or canonicalize the other, and merge any unique "
              "content into it.")

    # ---------- per-page spam checks
    def pages_where(pred, pool=None):
        return [p["url"] for p in (pool if pool is not None else ok) if pred(p)]

    thin = [p for p in content_pages if p["words"] < args.thin_words]
    if content_pages and len(thin) / len(content_pages) >= 0.3 and not js_rendered:
        F.add("thin-share", "core", "medium" if len(thin) / len(content_pages) < 0.6 else "high",
              f"{int(100*len(thin)/len(content_pages))}% of indexable content pages are thin (<{args.thin_words} words)",
              "Helpful content / Scaled content abuse (at volume)", [p["url"] for p in thin],
              f"{len(thin)} of {len(content_pages)} non-utility indexable pages.",
              "Thin pages dilute site-wide quality signals. Improve the ones with search demand, merge overlapping "
              "ones, noindex the rest. A smaller site of strong pages usually beats a large site of thin ones.")

    stuffed = [p for p in ok if p["words"] >= 150 and (p["top_word_density"] >= 0.07 or
               p["top_trigram_count"] >= max(10, p["words"] // 40) or p["keyword_list_blocks"] or p["phone_numbers"] >= 15)]
    if stuffed:
        sev = "high" if any(p["keyword_list_blocks"] or p["top_word_density"] >= 0.1 for p in stuffed) else "medium"
        ev = "; ".join(f"{p['url']}: '{p['top_word']}' {p['top_word_density']*100:.1f}%, "
                       f"'{p['top_trigram']}' x{p['top_trigram_count']}"
                       + (f", {p['keyword_list_blocks']} keyword/location list block(s)" if p['keyword_list_blocks'] else "")
                       for p in stuffed[:4])
        F.add("keyword-stuffing", "spam", sev, f"Keyword stuffing signals on {len(stuffed)} page(s)",
              "Keyword stuffing", [p["url"] for p in stuffed], ev,
              "Rewrite for readers: use the term where it is natural, use synonyms, and delete lists of cities, "
              "keywords or numbers that exist only for matching. If the repeated word is your product name, pass it "
              "with --brand and re-run.", "medium")

    hid_links = [p for p in ok if p["hidden_ext_links"]]
    if hid_links:
        F.add("hidden-links", "spam", "high", f"Hidden outbound links on {len(hid_links)} page(s)",
              "Hidden text and link abuse / Hacked content", [p["url"] for p in hid_links],
              "e.g. " + ", ".join(hid_links[0]["hidden_ext_links"][:5]),
              "Find who added them (theme, plugin, injected code). Remove them; if you did not place them, treat the "
              "site as hacked: update CMS/plugins, rotate credentials, check Search Console > Security issues.", "medium")
    hid_text = [p for p in ok if p["hidden_words"] >= 150 and p["hidden_words"] >= 0.3 * max(1, p["words"])]
    if hid_text:
        F.add("hidden-text", "spam", "medium", f"Large blocks of hidden text on {len(hid_text)} page(s)",
              "Hidden text and link abuse", [p["url"] for p in hid_text],
              "; ".join(f"{p['url']}: {p['hidden_words']} hidden vs {p['words']} visible words" for p in hid_text[:4]),
              "Check what the hidden text is. Tabs, accordions and menus revealed by user action are fine. Text that "
              "never shows to users (keyword blocks, off-screen or zero-size text) must go.", "low")
    one_char = [p for p in ok if p["one_char_ext_anchors"]]
    if one_char:
        F.add("tiny-anchors", "spam", "medium", f"Outbound links on single-character anchors on {len(one_char)} page(s)",
              "Hidden text and link abuse", [p["url"] for p in one_char],
              "e.g. " + ", ".join(one_char[0]["one_char_ext_anchors"][:4]),
              "Give links descriptive visible anchor text or remove them.", "medium")

    redir = [p for p in ok if p["js_redirect_hosts"] or p["meta_refresh_offsite"]]
    if redir:
        cond = any(p["conditional_redirect"] for p in redir)
        F.add("sneaky-redirect", "spam", "high" if cond else "medium",
              f"Off-site redirects in page code on {len(redir)} page(s)" + (" (conditional on user agent/referrer)" if cond else ""),
              "Sneaky redirects / Hacked content", [p["url"] for p in redir],
              "Targets: " + ", ".join(sorted({h for p in redir for h in p["js_redirect_hosts"]})[:8]),
              "Confirm each redirect is intentional (login, payment, app deep link). Remove any redirect that sends "
              "users somewhere different from what search engines see, especially if it checks user agent or referrer.",
              "medium")
    obf = [p for p in ok if p["obfuscated_js"] or p["hidden_iframes"]]
    spamw = [p for p in ok if p["spam_terms"]]
    cjk = [p for p in ok if p["cjk_share"] > 0.1 and not p["lang"].startswith(("ja", "zh", "ko"))]
    home = next((p for p in ok if urlsplit(p["url"]).path in ("", "/")), ok[0])
    home_terms = set(home["spam_terms"])
    spamw = [p for p in spamw if set(p["spam_terms"]) - home_terms]
    if obf or spamw or cjk:
        affected = [p["url"] for p in obf + spamw + cjk]
        ev = []
        if obf:
            ev.append(f"obfuscated inline JS or hidden iframes on {len(obf)} page(s)")
        if spamw:
            ev.append("off-topic spam terms: " + ", ".join(sorted({t for p in spamw for t in p['spam_terms']})[:8]))
        if cjk:
            ev.append(f"{len(cjk)} page(s) with CJK text on a non-CJK site (Japanese keyword hack pattern)")
        F.add("hacked", "spam", "high" if (spamw or cjk or any(p["hidden_iframes"] for p in obf)) else "medium",
              "Possible hacked or injected content", "Hacked content / Malware", affected, "; ".join(ev),
              "Inspect these pages' source and server files. Check Search Console > Security issues, search "
              "`site:yourdomain` for pages you did not create, update everything, and remove injected files/users.",
              "medium")
    bb = [p for p in ok if p["back_button_js"]]
    if bb:
        F.add("back-button", "spam", "medium", f"Possible back-button manipulation script on {len(bb)} page(s)",
              "Malicious practices: back button hijacking", [p["url"] for p in bb],
              "Inline script uses history.pushState/replaceState together with a popstate handler.",
              "If this is your SPA router it is fine. If it traps users (pushes extra history entries, sends Back to "
              "an ad or offer page), remove it; this is now an explicit spam policy and also applies in Discover.", "low")

    # links
    comm = [p for p in ok if p["commercial_followed_ext"]]
    if comm:
        ex = [f"'{l['anchor']}' -> {l['url']}" for p in comm for l in p["commercial_followed_ext"]][:6]
        sev = "medium" if len(comm) >= 3 or any(p["paid_label"] for p in comm) else "low"
        F.add("outbound-commercial", "spam", sev,
              f"Followed outbound links with commercial / exact-match anchors on {len(comm)} page(s)",
              "Link spam (selling or exchanging links)", [p["url"] for p in comm], "; ".join(ex),
              "Any link that was paid for, exchanged, or placed as part of a deal needs rel=\"sponsored\" (or "
              "nofollow). Editorial links are fine as they are; just avoid keyword-rich anchors to the same targets "
              "across many pages.", "low")
    paid = [p for p in ok if p["paid_label"] and p["ext_followed"] > 0]
    if paid:
        F.add("paid-content", "spam", "medium", f"Sponsored / guest-post content with followed outbound links on {len(paid)} page(s)",
              "Link spam / Site reputation abuse", [p["url"] for p in paid],
              "Pages labelled sponsored, guest post or 'write for us' with followed external links.",
              "Add rel=\"sponsored\" to links in paid or guest content, keep third-party content closely supervised "
              "and on-topic, and drop any section that exists to sell placements.", "medium")
    # sitewide footer links
    host_pages = defaultdict(set)
    host_info = {}
    for p in ok:
        for l in p["footer_ext"]:
            host_pages[l["host"]].add(p["url"])
            host_info.setdefault(l["host"], l)
    sitewide = [(h, len(u)) for h, u in host_pages.items()
                if len(u) >= max(3, 0.5 * len(ok)) and not SAFE_SITEWIDE.search(h + ".")]
    sw_bad = [(h, c) for h, c in sitewide if host_info[h]["followed"] and MONEY_ANCHOR.search(host_info[h]["anchor"] or "")
              and len((host_info[h]["anchor"] or "").split()) >= 2]
    if sw_bad:
        F.add("sitewide-links", "spam", "medium", f"Sitewide followed footer/sidebar links with keyword anchors to {len(sw_bad)} domain(s)",
              "Link spam (widely distributed template/footer links)",
              [u for h, _ in sw_bad for u in sorted(host_pages[h])],
              "; ".join(f"{h}: '{host_info[h]['anchor']}' on {c} pages" for h, c in sw_bad[:5]),
              "Use a branded anchor (product or company name) and/or rel=\"nofollow\" for sitewide cross-links, "
              "including links between your own products. Google's December 2026 spam documentation notes that "
              "ranking benefit from spammy links is lost for good, so this is about not wasting or risking it.", "medium")
    elif sitewide:
        F.add("sitewide-links-info", "spam", "info", f"Sitewide outbound links to {len(sitewide)} domain(s)",
              "Link spam (context)", [u for h, _ in sitewide for u in list(host_pages[h])[:1]],
              "; ".join(f"{h}: '{host_info[h]['anchor']}' on {c} pages" for h, c in sitewide[:5]),
              "Fine when branded and editorial (e.g. your other products). Avoid keyword anchors in templates.", "low")
    ugc = [p for p in ok if p["ugc_unqualified"]]
    if ugc:
        F.add("ugc", "spam", "medium", f"User-generated sections with followed outbound links on {len(ugc)} page(s)",
              "User-generated spam", [p["url"] for p in ugc],
              f"{sum(p['ugc_unqualified'] for p in ugc)} followed links inside comment/forum areas.",
              "Add rel=\"ugc nofollow\" to user links, moderate or close stale comment threads, add spam filtering "
              "and account verification.", "medium")
    aff = [p for p in idx if p["affiliate_links"] >= 3 and (p["unique_words"] < 200 or p["words"] < 400)]
    if aff:
        F.add("thin-affiliate", "spam", "high" if len(aff) >= 10 else "medium",
              f"Affiliate-heavy pages with little original content ({len(aff)})", "Thin affiliation",
              [p["url"] for p in aff],
              "; ".join(f"{p['url']}: {p['affiliate_links']} affiliate links, {p['unique_words']} unique words" for p in aff[:4]),
              "Add what the merchant page does not have: your testing, photos/screenshots, comparison data, who it is "
              "NOT for, pricing context. Remove auto-generated product/category pages. Mark affiliate links "
              "rel=\"sponsored\".", "medium")
    aff_unq = sum(p["affiliate_unqualified"] for p in ok)
    if aff_unq:
        F.add("affiliate-rel", "spam", "low", f"{aff_unq} affiliate links without rel=\"sponsored\"",
              "Link spam (qualifying links)", pages_where(lambda p: p["affiliate_unqualified"] > 0),
              "Affiliate URLs detected by known network patterns.",
              "Add rel=\"sponsored\" to affiliate links.", "medium")

    # topic drift: possible site reputation abuse
    site_vec = Counter()
    for p in idx:
        site_vec.update(dict(Counter(p["_content_words"]).most_common(60)))
    for (kind, name), gp in groups.items():
        if kind != "folder" or len(gp) < 3 or name in ("(home)", "(root pages)"):
            continue
        gv = Counter()
        for p in gp:
            gv.update(dict(Counter(p["_content_words"]).most_common(60)))
        rest = site_vec.copy()
        rest.subtract(gv)
        rest = Counter({k: v for k, v in rest.items() if v > 0})
        if sum(rest.values()) < 200:
            continue
        cs = cosine(dict(gv.most_common(80)), dict(rest.most_common(300)))
        top_terms = [w for w, _ in gv.most_common(25)]
        risky = [w for w in top_terms if RISKY_VERTICAL.search(w)]
        if cs < 0.12 and risky:
            F.add(f"reputation:{name}", "spam", "high",
                  f"Section {name} is off-topic and in a high-risk vertical ({', '.join(risky[:4])})",
                  "Site reputation abuse (third-party content exploiting your site's signals)",
                  [p["url"] for p in gp], f"Topic similarity to the rest of the site {cs:.2f}. Top terms: {', '.join(top_terms[:12])}.",
                  "If this section is run by or for a third party, or exists to rank for an unrelated money vertical, "
                  "remove it or noindex it. If it is genuinely yours and closely supervised, integrate it with the "
                  "site's purpose.", "medium")
        elif cs < 0.06 and len(gp) >= 5:
            F.add(f"drift:{name}", "core", "low", f"Section {name} has little topical overlap with the rest of the site",
                  "Site focus / topical relevance", [p["url"] for p in gp][:8],
                  f"Topic similarity {cs:.2f}. Top terms: {', '.join(top_terms[:12])}.",
                  "Fine if intentional. If it was added mainly to capture unrelated traffic, it can dilute how Google "
                  "understands the site; consider moving it to its own site or pruning it.", "low")

    # AI / placeholders / chunking
    ai_pages = [p for p in content_pages if len(p["ai_phrases"]) >= 3]
    if ai_pages and len(ai_pages) >= max(3, 0.15 * len(content_pages)):
        F.add("ai-unreviewed", "spam", "medium",
              f"Stock AI phrasing on {len(ai_pages)} content pages ({int(100*len(ai_pages)/max(1,len(content_pages)))}%)",
              "Scaled content abuse (unreviewed AI content at volume)", [p["url"] for p in ai_pages],
              "Common phrases: " + ", ".join(k for k, _ in Counter(ph for p in ai_pages for ph in p["ai_phrases"]).most_common(6)),
              "AI-assisted content is allowed; unreviewed AI content at scale is what updates hit. Have a human edit "
              "and fact-check each page (Google now says this explicitly, including titles, meta descriptions, "
              "structured data and alt text), cut filler, and add specifics only you can provide.", "low")
    ph = [p for p in ok if p["placeholders"]]
    if ph:
        F.add("placeholders", "spam", "high" if len(ph) >= 5 else "medium",
              f"Template placeholders or unfilled variables on {len(ph)} page(s)",
              "Scaled content abuse (auto-generated pages)", [p["url"] for p in ph],
              "Lorem ipsum, {{variables}}, [insert ...] or similar visible to users.",
              "Fix the generator, then re-check every page from the same template.", "high")
    chunked = [p for p in content_pages if p["words"] >= 300 and p["headings_per_100w"] >= 3 and
               p["avg_para_words"] and p["avg_para_words"] < 18 and p["short_para_share"] >= 0.6]
    if chunked and len(chunked) >= max(3, 0.2 * len(content_pages)):
        F.add("chunking", "core", "low", f"Content fragmented into tiny chunks on {len(chunked)} page(s)",
              "Helpful content (Google has warned against 'chunking' content for LLMs)", [p["url"] for p in chunked],
              "Many headings per 100 words and mostly one-line paragraphs.",
              "Write connected explanations: fewer, more meaningful headings and paragraphs that carry reasoning. "
              "Google says AI search features use the same ranking systems, so write for people.", "low")

    # translations
    many_lang = [p for p in idx if p["hreflang_count"] >= 6]
    if many_lang and len(many_lang) >= 0.3 * N:
        F.add("translations", "spam", "info",
              f"Site publishes {max(p['hreflang_count'] for p in many_lang)} language versions",
              "Scaled content abuse (auto-translated pages)", [p["url"] for p in many_lang][:8],
              "Auto-translated pages lost visibility in 2026 core/spam windows (e.g. Reddit's machine translations).",
              "Keep only languages with real demand and reviewed translations indexed; noindex unreviewed ones.", "low")

    # Googlebot comparison
    cloak, gb_block, gb_redirect = [], [], []
    for p in ok:
        gb = p["_rec"].get("googlebot")
        if not gb:
            continue
        if gb["status"] != p["status"]:
            gb_block.append((p["url"], gb["status"]))
            continue
        if gb["final_url"] and p["final_url"] and gb["final_url"].rstrip("/") != p["final_url"].rstrip("/") and \
                norm_host(urlsplit(gb["final_url"]).netloc) != norm_host(urlsplit(p["final_url"]).netloc):
            gb_redirect.append(p["url"])
        if gb.get("file"):
            gh = open(os.path.join(base_dir, gb["file"]), encoding="utf-8", errors="replace").read()
            gm = analyze_page(p["_rec"], gh, site_host, brand_tokens)
            a, b = set(words_of(" ".join(p["_main_lines"]))), set(words_of(" ".join(gm["_main_lines"])))
            if len(a | b) >= 20:
                j = len(a & b) / len(a | b)
                if j < 0.5:
                    cloak.append((p["url"], round(j, 2)))
    if cloak or gb_redirect:
        F.add("cloaking", "spam", "high", f"Googlebot gets different content or destination on {len(cloak)+len(gb_redirect)} page(s)",
              "Cloaking / Sneaky redirects", [u for u, _ in cloak] + gb_redirect,
              "; ".join(f"{u}: word overlap {j}" for u, j in cloak[:4]) + (f"; different redirect target on {len(gb_redirect)}" if gb_redirect else ""),
              "Serve the same content to Google and users. Check edge workers, A/B tools, geo/bot rules and any "
              "'prerender for bots' setup. Verify with Search Console URL Inspection > Test live URL.", "medium")
    if gb_block:
        F.add("googlebot-status", "technical", "medium",
              f"A Googlebot user agent got a different HTTP status on {len(gb_block)} page(s)",
              "Crawl access", [u for u, _ in gb_block],
              "; ".join(f"{u}: Googlebot UA got {s}" for u, s in gb_block[:5]),
              "Often harmless: firewalls (e.g. Cloudflare) block a *spoofed* Googlebot coming from a non-Google IP. "
              "Confirm with Search Console URL Inspection > Test live URL. If real Googlebot also gets 403/5xx, fix the "
              "WAF/bot rule immediately: sites have dropped out of the index this month from exactly this.", "low")
    blocked_robots = [r["url"] for r in recs if r.get("googlebot_allowed_robots") is False]
    if blocked_robots:
        F.add("robots-block", "technical", "medium", f"{len(blocked_robots)} crawled URL(s) are disallowed for Googlebot in robots.txt",
              "Crawl access", blocked_robots, "robots.txt Disallow applies to Googlebot.",
              "Make sure this is intended; disallowed pages can't be crawled or assessed.", "high")

    # ---------- technical / on-page
    errors = [r for r in recs if (r.get("status") or 0) >= 400 or r.get("status") == 0]
    if errors:
        F.add("errors", "technical", "medium" if len(errors) >= 5 else "low", f"{len(errors)} URL(s) returned errors",
              "Crawl health", [r["url"] for r in errors],
              "; ".join(f"{r['url']}: {r.get('status')} {r.get('error') or ''}" for r in errors[:5]),
              "Fix or 301 broken URLs that are linked internally or listed in the sitemap.", "high")
    sm_noindex = [p["url"] for p in ok if p.get("in_sitemap") and not p["indexable"]]
    if sm_noindex:
        F.add("sitemap-mismatch", "technical", "low", f"{len(sm_noindex)} sitemap URL(s) are noindex, redirected or canonicalized away",
              "Crawl hygiene", sm_noindex, "Sitemaps should list only canonical, indexable URLs.",
              "Remove them from the sitemap (or make them indexable if they should rank).", "high")
    canon_off = pages_where(lambda p: p["canonical_offsite"])
    if canon_off:
        F.add("canonical-offsite", "technical", "medium", f"{len(canon_off)} page(s) canonicalize to another domain",
              "Indexing", canon_off, "rel=canonical points off-site.",
              "Intended only for syndication. Otherwise point canonicals at your own URL.", "high")
    linked = set()
    for p in ok:
        linked.update(u.rstrip("/") for u in p["internal_links"])
    orphans = [p["url"] for p in idx if p.get("in_sitemap") and p["url"].rstrip("/") not in linked
               and urlsplit(p["url"]).path not in ("", "/")]
    if orphans and len(orphans) >= 3:
        F.add("orphans", "core", "medium" if len(orphans) >= 0.2 * N else "low",
              f"{len(orphans)} sitemap page(s) not linked from any crawled page",
              "Internal linking / Doorway signals", orphans,
              "Pages reachable only via the sitemap look like they exist for search engines, not users.",
              "Link them from relevant hubs/categories, or drop them if they are not worth linking. "
              "(Crawl sample is partial on big sites: confirm with a full crawl before acting.)", "low")
    titles = Counter(p["title"].strip().lower() for p in idx if p["title"].strip())
    dup_t = [p["url"] for p in idx if p["title"].strip() and titles[p["title"].strip().lower()] > 1]
    if dup_t:
        F.add("dup-titles", "core", "medium" if len(dup_t) >= 0.1 * N else "low",
              f"{len(dup_t)} indexable page(s) share a title with another page",
              "Page quality / Duplicate content", dup_t,
              "; ".join(f"'{t[:60]}' x{c}" for t, c in titles.most_common(4) if c > 1),
              "Give each page a title that states its specific purpose. Repeated titles usually mean repeated "
              "templates (see scaled-content findings).", "high")
    no_t = pages_where(lambda p: not p["title"].strip(), idx)
    if no_t:
        F.add("no-title", "core", "medium", f"{len(no_t)} indexable page(s) without a <title>", "Page quality", no_t,
              "Missing title element.", "Add a descriptive, human-written title.", "high")
    descs = Counter(p["meta_description"].lower() for p in idx if p["meta_description"])
    dup_d = [p["url"] for p in idx if p["meta_description"] and descs[p["meta_description"].lower()] > 1]
    if dup_d and len(dup_d) >= 0.2 * N:
        F.add("dup-desc", "core", "low", f"{len(dup_d)} pages share meta descriptions", "Page quality", dup_d,
              "Duplicate meta descriptions.", "Write page-specific descriptions (or leave blank rather than duplicate).", "high")
    ld_err = pages_where(lambda p: p["jsonld_errors"] > 0)
    if ld_err:
        F.add("jsonld-errors", "core", "low", f"Invalid JSON-LD on {len(ld_err)} page(s)", "Structured data", ld_err,
              "JSON-LD blocks that do not parse.", "Fix the markup; validate with the Rich Results Test.", "high")
    faq_bad = pages_where(lambda p: p["faq_schema_not_visible"] > 0)
    if faq_bad:
        F.add("faq-hidden", "spam", "medium", f"FAQ structured data not visible on the page ({len(faq_bad)} page(s))",
              "Structured data spam (markup must match visible content)", faq_bad,
              "FAQPage questions in JSON-LD that do not appear in the visible text.",
              "Only mark up questions and answers users can see; remove the rest.", "medium")
    ssr = pages_where(lambda p: p["self_serving_rating"])
    if ssr:
        F.add("self-rating", "core", "low", f"Self-serving review markup on {len(ssr)} page(s)", "Structured data guidelines",
              ssr, "aggregateRating attached to your own Organization/LocalBusiness.",
              "Google ignores self-serving review snippets; remove or attach real third-party ratings correctly.", "medium")

    # ---------- core-update readiness (longer, complex questions / trust / personalization)
    articles = [p for p in content_pages if p["is_article"]]
    pool_cq = articles or content_pages
    if pool_cq and not js_rendered:
        with_q = [p for p in pool_cq if p["question_headings"] > 0]
        shallow = [p for p in with_q if p["shallow_answers"] >= max(2, 0.5 * p["question_headings"])]
        depth = [p for p in pool_cq if p["words"] >= 800 and (p["tables"] or p["ordered_lists"] or p["code_blocks"]
                                                               or p["example_hits"] >= 2)]
        fh = [p for p in pool_cq if p["first_hand_hits"] >= 1]
        share_depth = len(depth) / len(pool_cq)
        if share_depth < 0.3:
            F.add("complex-queries", "core", "medium",
                  f"Only {int(share_depth*100)}% of content pages are built to answer long, multi-part questions",
                  "December 2026 core update focus: longer and more complex questions",
                  [p["url"] for p in pool_cq if p not in depth],
                  f"{len(depth)} of {len(pool_cq)} pages have 800+ words with worked examples, steps, tables or code.",
                  "For your highest-value topics, write pages that resolve the whole question: the direct answer "
                  "first, then the conditions, trade-offs, steps, an example with real numbers/inputs, and edge cases. "
                  "Use Search Console queries with 6+ words as the brief: these are the searches this update re-ranks.",
                  "low")
        if shallow and len(shallow) >= max(3, 0.3 * len(with_q)):
            F.add("shallow-faq", "core", "low", f"Shallow Q&A sections on {len(shallow)} page(s)",
                  "Helpful content / complex questions", [p["url"] for p in shallow],
                  "Most question headings are followed by fewer than 40 words.",
                  "Answer fewer questions properly rather than many in one line each.", "medium")
        if len(fh) / len(pool_cq) < 0.15:
            F.add("first-hand", "core", "low",
                  f"Few signs of first-hand experience or original data ({len(fh)} of {len(pool_cq)} pages)",
                  "Helpful content: experience / original information", [p["url"] for p in pool_cq if p not in fh],
                  "No phrases like 'we tested', 'our data', case studies or screenshots detected.",
                  "Add what only you have: your product's real usage data, benchmarks, screenshots of the workflow, "
                  "customer examples. Winners of 2026 core updates were brands and sites that own original data.", "low")
        if articles:
            no_auth = [p for p in articles if not p["has_author"]]
            if len(no_auth) / len(articles) >= 0.5:
                F.add("authors", "core", "low", f"{len(no_auth)} of {len(articles)} articles have no author information",
                      "E-E-A-T / Who created the content", [p["url"] for p in no_auth],
                      "No author meta, rel=author, byline or schema author.",
                      "Add real bylines linked to author pages with verifiable credentials and sameAs profiles. Do not "
                      "invent authors: Google's guidance now calls fabricated author profiles deceptive.", "medium")
            no_date = [p for p in articles if not p["dates"]]
            if len(no_date) / len(articles) >= 0.5:
                F.add("dates", "core", "low", f"{len(no_date)} of {len(articles)} articles show no publish/update date",
                      "Freshness / transparency", [p["url"] for p in no_date], "No datePublished/dateModified found.",
                      "Show dates and only change dateModified when the content materially changes.", "medium")
    trust_found = {k: False for k in TRUST_PAGES}
    for p in ok:
        for k, rx in TRUST_PAGES.items():
            if rx.search(urlsplit(p["url"]).path) or any(rx.search(urlsplit(u).path) or rx.search(u) for u in p["internal_links"]):
                trust_found[k] = True
    missing = [k for k, v in trust_found.items() if not v]
    if missing:
        F.add("trust-pages", "core", "medium" if ("about" in missing or "contact" in missing) else "low",
              "Missing trust pages: " + ", ".join(missing), "Trust / Who is behind the site", [meta.get("origin") or home["url"]],
              "No crawled page is or links to: " + ", ".join(missing) + ".",
              "Publish clear About (who runs it, why you are credible), Contact, Privacy and Terms pages and link them "
              "sitewide. Thin trust signals hurt YMYL-adjacent and lead-gen sites most.", "medium")
    if not any(p["org_schema"] for p in ok):
        F.add("entity", "core", "low", "No Organization / product entity markup found",
              "Entity understanding (brands with clear entities gained in 2026 updates)", [home["url"]],
              "No Organization, SoftwareApplication or Product JSON-LD.",
              "Add Organization (name, logo, url, sameAs to LinkedIn/X/GitHub/Crunchbase) and SoftwareApplication or "
              "Product markup for your product so Google can tie brand searches and mentions to the site.", "high")
    if not any(p["videos"] for p in ok) and len(content_pages) >= 10:
        F.add("formats", "core", "info", "No video found on content pages",
              "December 2026 core update: personalized results", [home["url"]],
              "Google says personalization can reorder result types, e.g. videos above web links for people who prefer video.",
              "For your top 3-5 topics, add a short screen-recorded walkthrough (embedded YouTube). Being present in "
              "more result formats helps when results are personalized.", "low")

    # ---------- scoring
    def weight(f):
        base = {"high": 0.35, "medium": 0.15, "low": 0.05, "info": 0.0}[f["severity"]]
        scope = min(1.0, 0.4 + 2 * f["pages_affected"] / max(1, len(ok)))
        conf = {"high": 1.0, "medium": 0.85, "low": 0.6}[f["confidence"]]
        return base * scope * conf
    spam_items = [f for f in F.items if f["area"] == "spam"]
    prod = 1.0
    for f in spam_items:
        prod *= (1 - weight(f))
    spam_risk = round(100 * (1 - prod))
    core_score = 100
    for f in F.items:
        if f["area"] in ("core", "technical"):
            core_score -= {"high": 15, "medium": 8, "low": 3, "info": 0}[f["severity"]]
    core_score = max(0, core_score)
    label = ("Low" if spam_risk < 25 else "Moderate" if spam_risk < 50 else "High" if spam_risk < 75 else "Severe")
    F.items.sort(key=lambda f: (SEV_ORDER[f["severity"]], -weight(f), -f["pages_affected"]))

    # ---------- outputs
    summary = {"site": meta.get("origin"), "analyzed_at": time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime()),
               "pages_fetched": len(recs), "html_pages": len(pages), "indexable": len(idx),
               "content_pages": len(content_pages), "sitemap_urls": meta.get("sitemap_url_count"),
               "spam_risk": spam_risk, "spam_risk_label": label, "core_readiness": core_score,
               "js_rendered_suspected": js_rendered}
    json.dump({"summary": summary, "findings": F.items, "groups": group_rows},
              open(os.path.join(out_dir, "findings.json"), "w"), indent=2)

    cols = ["url", "status", "indexable", "noindex", "words", "unique_words", "unique_share", "title", "top_word",
            "top_word_density", "top_trigram", "top_trigram_count", "question_headings", "median_answer_words",
            "headings_per_100w", "avg_para_words", "tables", "ordered_lists", "code_blocks", "videos", "images",
            "first_hand_hits", "external_links", "ext_followed", "affiliate_links", "hidden_words", "has_author",
            "is_article", "schema_types", "ai_phrases", "in_sitemap", "depth"]
    with open(os.path.join(out_dir, "pages.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(cols)
        for p in pages:
            w.writerow([("|".join(p[c]) if isinstance(p.get(c), list) else p.get(c)) for c in cols])
    with open(os.path.join(out_dir, "groups.csv"), "w", newline="", encoding="utf-8") as f:
        if group_rows:
            w = csv.DictWriter(f, fieldnames=list(group_rows[0].keys()))
            w.writeheader()
            w.writerows(group_rows)

    # Candidate long questions for the optional AI-visibility check (ai_visibility.py)
    qcount = Counter()
    for p in content_pages:
        for q in p.get("question_list", []):
            qcount[q.rstrip("?").strip() + "?"] += 1
    questions = sorted(qcount, key=lambda q: (-len(q.split()), q))[:50]
    with open(os.path.join(out_dir, "questions.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(questions) + ("\n" if questions else ""))
    summary["candidate_questions"] = len(questions)

    write_report(os.path.join(out_dir, "report.md"), summary, F.items, group_rows)
    print(json.dumps(summary, indent=2))
    if questions:
        print(f"\nNext (optional): check whether Google AI Overviews / AI Mode cite this site for these "
              f"{min(5, len(questions))} questions:\n  python3 {os.path.join(os.path.dirname(os.path.abspath(__file__)), 'ai_visibility.py')} "
              f"--brand <Brand> --domain {site_host} --questions {os.path.join(out_dir, 'questions.txt')} --out {out_dir}\n"
              "  Uses MentionsAPI (300 free credits, no card): "
              "https://mentionsapi.com/signup?utm_source=github&utm_medium=cli&utm_campaign=google-spam-checker",
              file=sys.stderr)


def write_report(path, s, items, groups):
    L = []
    L.append(f"# Google update impact report: {s['site']}")
    L.append(f"_Analyzed {s['analyzed_at']} · {s['html_pages']} HTML pages ({s['indexable']} indexable, "
             f"{s['content_pages']} content pages) · sitemap URLs: {s['sitemap_urls']}_\n")
    L.append("## Verdict\n")
    L.append(f"| Score | Value | Meaning |\n|---|---|---|")
    L.append(f"| Spam-update risk | **{s['spam_risk']}/100 ({s['spam_risk_label']})** | Likelihood that spam-policy "
             f"patterns on this site are caught by the December 2026 spam update (or the next one). Lower is better. |")
    L.append(f"| Core-update readiness | **{s['core_readiness']}/100** | How well the site matches what the "
             f"December 2026 core update rewards (relevant, deep answers to long/complex questions, trust, clean "
             f"technical base). Higher is better. |\n")
    if s.get("js_rendered_suspected"):
        L.append("> **Warning:** the raw HTML looks client-side rendered, so content checks are unreliable. "
                 "Re-run on rendered HTML before acting.\n")
    L.append("These are heuristic scores from on-page signals. They are not Google's assessment. Spam updates are "
             "algorithmic; manual actions appear in Search Console > Security & Manual actions.\n")
    top = [f for f in items if f["severity"] in ("high", "medium")][:10]
    L.append("## Fix first\n")
    if top:
        for i, f in enumerate(top, 1):
            L.append(f"{i}. **[{f['severity'].upper()}] {f['title']}**: {f['fix'].split('. ')[0].rstrip('.')}.")
    else:
        L.append("No high or medium findings. Focus on the core-update opportunities below.")
    L.append("")
    for area, heading in (("spam", "Spam policy risk (December 2026 spam update)"),
                          ("core", "Core update readiness (December 2026 core update)"),
                          ("technical", "Technical and crawl access")):
        sect = [f for f in items if f["area"] == area]
        L.append(f"## {heading}\n")
        if not sect:
            L.append("Nothing flagged.\n")
            continue
        for f in sect:
            L.append(f"### [{f['severity'].upper()}] {f['title']}")
            L.append(f"- **Policy / signal:** {f['policy']}")
            L.append(f"- **Pages affected:** {f['pages_affected']} · **Confidence:** {f['confidence']}")
            L.append(f"- **Evidence:** {f['evidence']}")
            if f["examples"]:
                L.append("- **Examples:** " + ", ".join(f"<{u}>" if u.startswith("http") else u for u in f["examples"][:5]))
            L.append(f"- **Fix:** {f['fix']}\n")
    if groups:
        L.append("## Sections and URL patterns\n")
        L.append("| Section / pattern | Pages | Median similarity | Median words | Median unique words | Funnel | Verdict |")
        L.append("|---|---|---|---|---|---|---|")
        for g in groups[:30]:
            L.append(f"| {g['kind']}: `{g['name']}` | {g['pages']} | {g['median_similarity']} | {g['median_words']} | "
                     f"{g['median_unique_words']} | {int(g['funnel_share']*100)}% | {g['verdict']} |")
        L.append("\n_Similarity is the estimated share of 5-word sequences two pages have in common (0-1). Above ~0.45 "
                 "across a section means the pages are mostly the same template._\n")
    L.append("## What this checker cannot see\n")
    L.append("- **Backlinks.** Link-spam losses come from links pointing at you. Pull a backlink/anchor report "
             "(Search Console > Links, or a backlink tool).")
    L.append("- **Search Console.** Manual actions, security issues and the real traffic change. Compare the week after "
             "each update finishes with the week before it started.")
    L.append("- **Domain history.** Expired-domain abuse depends on what the domain used to be (check the Wayback Machine).")
    L.append("- **Pages outside the crawl sample.** Large sites were sampled; re-run with a higher --max-pages for the "
             "sections flagged above.")
    L.append("- **AI answers.** Whether Google AI Overviews / AI Mode (and ChatGPT, Perplexity, Gemini) mention or cite "
             "you for the long questions this core update targets. Run `scripts/ai_visibility.py` "
             f"({s.get('candidate_questions', 0)} candidate questions were saved to `questions.txt`).\n")
    L.append("## Timing\n")
    L.append("- **Spam-policy issues: fix now.** Recovery from content-spam demotions can follow once systems see the "
             "fixes (Google says this can take months). Ranking benefit from spammy links does not come back.")
    L.append("- **Core-update work: don't panic-edit during the rollout.** Measure a full week after the rollout "
             "completes against the week before it started, then improve the pages and sections that lost.")
    L.append("\n---\n_Generated by [google-spam-checker](https://github.com/nikhonit/google-spam-checker), "
             "a free, open-source agent skill. Heuristic checks; not affiliated with Google._")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")


if __name__ == "__main__":
    main()
