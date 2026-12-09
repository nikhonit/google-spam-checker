#!/usr/bin/env python3
"""
crawl.py - fetch a website's pages for the google-spam-checker.

Standard library only. Collects:
  * robots.txt and sitemap URLs (sitemap indexes followed, .gz supported)
  * up to --max-pages HTML pages (stratified sample of the sitemap + link discovery)
  * a second copy of a sample of pages fetched with a Googlebot user agent,
    so analyze.py can compare what users and crawlers receive

Output layout (in --out):
  manifest.jsonl        one JSON line per fetched page
  pages/<id>.html       HTML as served to a browser user agent
  googlebot/<id>.html   HTML as served to a Googlebot user agent (sample)
  crawl_meta.json       start URL, host, counts, robots.txt text
  sitemap_urls.txt      every URL found in sitemaps

Usage:
  python3 crawl.py https://example.com --out audits/example --max-pages 300
"""
import argparse
import gzip
import hashlib
import json
import os
import random
import re
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import urllib.robotparser
import xml.etree.ElementTree as ET
import zlib
from collections import defaultdict, deque
from html.parser import HTMLParser

BROWSER_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
GOOGLEBOT_UA = ("Mozilla/5.0 (Linux; Android 6.0.1; Nexus 5X Build/MMB29P) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36 "
                "(compatible; Googlebot/2.1; +http://www.google.com/bot.html)")

SKIP_EXT = re.compile(
    r"\.(jpe?g|png|gif|webp|avif|svg|ico|bmp|pdf|zip|gz|tgz|rar|7z|mp4|mp3|wav|webm|avi|mov|"
    r"css|js|mjs|map|json|xml|txt|csv|xlsx?|docx?|pptx?|woff2?|ttf|otf|eot|rss|atom|exe|dmg|apk)$",
    re.I)


def make_ssl_context(insecure):
    if insecure:
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        return ctx
    cafile = os.environ.get("SSL_CERT_FILE") or os.environ.get("REQUESTS_CA_BUNDLE")
    return ssl.create_default_context(cafile=cafile) if cafile else ssl.create_default_context()


def fetch(url, ua, timeout, ctx, max_bytes=6_000_000):
    """Fetch a URL following redirects. Never raises; returns a dict."""
    req = urllib.request.Request(url, headers={
        "User-Agent": ua,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Encoding": "gzip, deflate",
        "Accept-Language": "en-US,en;q=0.9",
    })
    t0 = time.time()
    try:
        resp = urllib.request.urlopen(req, timeout=timeout, context=ctx)
        status, final, headers = resp.status, resp.geturl(), resp.headers
        raw = resp.read(max_bytes)
    except urllib.error.HTTPError as e:
        status, final, headers = e.code, (e.geturl() or url), e.headers
        try:
            raw = e.read(max_bytes)
        except Exception:
            raw = b""
    except Exception as e:  # DNS, TLS, timeout, proxy refusal...
        return {"url": url, "status": 0, "final_url": url, "headers": {}, "body": b"",
                "error": f"{type(e).__name__}: {e}", "elapsed": round(time.time() - t0, 3)}
    enc = (headers.get("Content-Encoding") or "").lower()
    try:
        if "gzip" in enc or raw[:2] == b"\x1f\x8b":
            raw = gzip.decompress(raw)
        elif "deflate" in enc:
            try:
                raw = zlib.decompress(raw)
            except zlib.error:
                raw = zlib.decompress(raw, -zlib.MAX_WBITS)
    except Exception:
        pass
    return {"url": url, "status": status, "final_url": final,
            "headers": {k.lower(): v for k, v in headers.items()}, "body": raw,
            "error": None, "elapsed": round(time.time() - t0, 3)}


def decode_body(body, content_type):
    m = re.search(r"charset=([\w-]+)", content_type or "", re.I)
    charset = m.group(1) if m else None
    if not charset:
        m = re.search(rb"<meta[^>]+charset=[\"']?([\w-]+)", body[:4096], re.I)
        charset = m.group(1).decode("ascii", "ignore") if m else "utf-8"
    try:
        return body.decode(charset, errors="replace")
    except LookupError:
        return body.decode("utf-8", errors="replace")


def norm_host(host):
    host = (host or "").lower()
    return host[4:] if host.startswith("www.") else host


def normalize(url, base=None, keep_query=False):
    if base:
        url = urllib.parse.urljoin(base, url)
    p = urllib.parse.urlsplit(url.strip())
    if p.scheme not in ("http", "https"):
        return None
    netloc = p.netloc.lower()
    if netloc.endswith(":80") and p.scheme == "http":
        netloc = netloc[:-3]
    if netloc.endswith(":443") and p.scheme == "https":
        netloc = netloc[:-4]
    path = p.path or "/"
    path = re.sub(r"/{2,}", "/", path)
    query = p.query if keep_query else ""
    return urllib.parse.urlunsplit((p.scheme, netloc, path, query, ""))


class LinkParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.links = []
        self.base = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "a" and a.get("href"):
            # nofollow internal links are still followed: we want to see every page Google can reach
            self.links.append(a["href"])
        elif tag == "base" and a.get("href"):
            self.base = a["href"]
        elif tag == "link" and (a.get("rel") or "").lower() in ("next", "prev") and a.get("href"):
            self.links.append(a["href"])


def parse_sitemap(xml_bytes):
    """Return (is_index, [locs])."""
    try:
        root = ET.fromstring(xml_bytes)
    except ET.ParseError:
        # some sitemaps have junk before the XML declaration
        m = re.search(rb"<\?xml|<urlset|<sitemapindex", xml_bytes)
        if not m:
            return False, []
        try:
            root = ET.fromstring(xml_bytes[m.start():])
        except ET.ParseError:
            return False, []
    is_index = root.tag.lower().endswith("sitemapindex")
    locs = [el.text.strip() for el in root.iter() if el.tag.lower().endswith("loc") and el.text]
    return is_index, locs


def first_folder(url):
    path = urllib.parse.urlsplit(url).path.strip("/")
    return path.split("/")[0] if "/" in path else ("(root)" if path else "(home)")


def stratified_sample(urls, k, seed=7):
    """Round-robin across first-level folders so big programmatic folders are sampled
    without crowding out the rest of the site."""
    if len(urls) <= k:
        return list(urls)
    rnd = random.Random(seed)
    buckets = defaultdict(list)
    for u in urls:
        buckets[first_folder(u)].append(u)
    for b in buckets.values():
        rnd.shuffle(b)
    out, keys = [], sorted(buckets, key=lambda x: -len(buckets[x]))
    while len(out) < k:
        progressed = False
        for key in keys:
            if buckets[key]:
                out.append(buckets[key].pop())
                progressed = True
                if len(out) >= k:
                    break
        if not progressed:
            break
    return out


def page_id(url):
    return hashlib.sha1(url.encode("utf-8")).hexdigest()[:16]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("url", help="Start URL, e.g. https://example.com")
    ap.add_argument("--out", required=True, help="Output directory")
    ap.add_argument("--max-pages", type=int, default=300)
    ap.add_argument("--googlebot-sample", type=int, default=25,
                    help="How many pages to also fetch with a Googlebot UA (0 to skip)")
    ap.add_argument("--delay", type=float, default=0.25, help="Seconds between requests")
    ap.add_argument("--timeout", type=float, default=20)
    ap.add_argument("--keep-query", action="store_true", help="Treat ?query URLs as distinct pages")
    ap.add_argument("--ignore-robots", action="store_true", help="Crawl URLs disallowed for '*'")
    ap.add_argument("--insecure", action="store_true", help="Skip TLS verification (last resort)")
    ap.add_argument("--sitemap", action="append", default=[], help="Extra sitemap URL(s)")
    args = ap.parse_args()

    ctx = make_ssl_context(args.insecure)
    start = normalize(args.url if "://" in args.url else "https://" + args.url)
    if not start:
        sys.exit("Invalid start URL")
    os.makedirs(os.path.join(args.out, "pages"), exist_ok=True)
    os.makedirs(os.path.join(args.out, "googlebot"), exist_ok=True)

    # Resolve the canonical origin (http->https, apex->www redirects)
    first = fetch(start, BROWSER_UA, args.timeout, ctx)
    if first["status"] == 0:
        sys.exit(f"Could not reach {start}: {first['error']}\n"
                 "If this environment blocks outbound requests, use the --from-dir fallback "
                 "described in SKILL.md.")
    origin_url = normalize(first["final_url"]) or start
    origin = urllib.parse.urlsplit(origin_url)
    site_host = norm_host(origin.netloc)
    base = f"{origin.scheme}://{origin.netloc}"
    print(f"[crawl] origin {base} (status {first['status']})", file=sys.stderr)

    def same_site(u):
        return norm_host(urllib.parse.urlsplit(u).netloc) == site_host

    # robots.txt
    robots_txt, rp, rp_google = "", None, None
    r = fetch(base + "/robots.txt", BROWSER_UA, args.timeout, ctx)
    if r["status"] == 200 and r["body"]:
        robots_txt = decode_body(r["body"], r["headers"].get("content-type"))
        rp = urllib.robotparser.RobotFileParser()
        rp.parse(robots_txt.splitlines())
    sitemap_candidates = list(args.sitemap)
    sitemap_candidates += re.findall(r"(?im)^\s*sitemap:\s*(\S+)", robots_txt)
    if not sitemap_candidates:
        sitemap_candidates = [base + "/sitemap.xml", base + "/sitemap_index.xml"]

    # sitemaps
    sitemap_urls, seen_sm, sm_queue = [], set(), deque(sitemap_candidates)
    while sm_queue and len(seen_sm) < 60 and len(sitemap_urls) < 100_000:
        sm = sm_queue.popleft()
        if sm in seen_sm:
            continue
        seen_sm.add(sm)
        res = fetch(sm, BROWSER_UA, args.timeout, ctx, max_bytes=60_000_000)
        if res["status"] != 200 or not res["body"]:
            continue
        is_index, locs = parse_sitemap(res["body"])
        if is_index:
            sm_queue.extend(locs)
        else:
            sitemap_urls.extend(locs)
        time.sleep(args.delay)
    sitemap_set = []
    seen = set()
    for u in sitemap_urls:
        n = normalize(u, keep_query=args.keep_query)
        if n and same_site(n) and n not in seen and not SKIP_EXT.search(urllib.parse.urlsplit(n).path):
            seen.add(n)
            sitemap_set.append(n)
    with open(os.path.join(args.out, "sitemap_urls.txt"), "w") as f:
        f.write("\n".join(sitemap_set))
    print(f"[crawl] sitemap URLs: {len(sitemap_set)}", file=sys.stderr)

    # Seeds: homepage, then a stratified sitemap sample (70% of budget), rest by discovery
    sm_budget = int(args.max_pages * 0.7)
    seeds = [origin_url] + [u for u in stratified_sample(sitemap_set, sm_budget) if u != origin_url]
    queue = deque((u, 0 if u == origin_url else None) for u in seeds)
    queued = set(seeds)
    sitemap_lookup = set(sitemap_set)

    manifest_path = os.path.join(args.out, "manifest.jsonl")
    manifest = open(manifest_path, "w")
    fetched, records = 0, []
    while queue and fetched < args.max_pages:
        url, depth = queue.popleft()
        allowed_star = True if (rp is None or args.ignore_robots) else rp.can_fetch("*", url)
        if not allowed_star:
            continue
        res = fetch(url, BROWSER_UA, args.timeout, ctx)
        fetched += 1
        ctype = res["headers"].get("content-type", "")
        is_html = "html" in ctype.lower() or (res["body"][:500].lower().find(b"<html") >= 0)
        pid = page_id(url)
        rec = {
            "id": pid, "url": url, "final_url": normalize(res["final_url"], keep_query=True) or res["final_url"],
            "status": res["status"], "error": res["error"], "content_type": ctype,
            "x_robots_tag": res["headers"].get("x-robots-tag", ""),
            "elapsed": res["elapsed"], "depth": depth, "in_sitemap": url in sitemap_lookup,
            "googlebot_allowed_robots": (rp.can_fetch("Googlebot", url) if rp else True),
            "bytes": len(res["body"]), "file": None, "googlebot": None,
        }
        if is_html and res["body"]:
            html = decode_body(res["body"], ctype)
            fpath = os.path.join("pages", pid + ".html")
            with open(os.path.join(args.out, fpath), "w", encoding="utf-8") as f:
                f.write(html)
            rec["file"] = fpath
            # discover links (only from pages that stayed on-site)
            if same_site(res["final_url"]):
                lp = LinkParser()
                try:
                    lp.feed(html)
                except Exception:
                    pass
                page_base = lp.base or res["final_url"]
                for href in lp.links:
                    n = normalize(href, page_base, keep_query=args.keep_query)
                    if not n or not same_site(n) or n in queued:
                        continue
                    if SKIP_EXT.search(urllib.parse.urlsplit(n).path):
                        continue
                    queued.add(n)
                    queue.append((n, (depth or 0) + 1))
        records.append(rec)
        if fetched % 25 == 0:
            print(f"[crawl] {fetched} pages", file=sys.stderr)
        time.sleep(args.delay)

    # Googlebot comparison sample: homepage + spread across folders
    html_recs = [r for r in records if r["file"] and r["status"] == 200]
    sample = []
    if args.googlebot_sample > 0 and html_recs:
        sample = [html_recs[0]]
        rest = stratified_sample([r["url"] for r in html_recs[1:]], args.googlebot_sample - 1, seed=11)
        by_url = {r["url"]: r for r in html_recs}
        sample += [by_url[u] for u in rest]
    for rec in sample:
        res = fetch(rec["url"], GOOGLEBOT_UA, args.timeout, ctx)
        gb = {"status": res["status"], "final_url": normalize(res["final_url"], keep_query=True) or res["final_url"],
              "error": res["error"], "file": None}
        if res["body"]:
            fpath = os.path.join("googlebot", rec["id"] + ".html")
            with open(os.path.join(args.out, fpath), "w", encoding="utf-8") as f:
                f.write(decode_body(res["body"], res["headers"].get("content-type")))
            gb["file"] = fpath
        rec["googlebot"] = gb
        time.sleep(args.delay)

    for rec in records:
        manifest.write(json.dumps(rec) + "\n")
    manifest.close()

    meta = {"start_url": start, "origin": base, "site_host": site_host,
            "crawled_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "pages_fetched": fetched, "html_pages": len(html_recs),
            "sitemap_url_count": len(sitemap_set), "sitemaps_read": sorted(seen_sm),
            "max_pages": args.max_pages, "robots_txt": robots_txt[:20000],
            "googlebot_sample": len(sample), "unvisited_discovered": len(queue)}
    with open(os.path.join(args.out, "crawl_meta.json"), "w") as f:
        json.dump(meta, f, indent=2)
    print(f"[crawl] done: {fetched} fetched, {len(html_recs)} HTML 200, "
          f"{len(sample)} Googlebot comparisons -> {args.out}", file=sys.stderr)


if __name__ == "__main__":
    main()
