"""Local test site with known good pages and planted spam patterns."""
import http.server, random, sys

LANGS = ["hindi","spanish","french","german","italian","dutch","polish","turkish","arabic","bengali","tamil","telugu",
         "marathi","urdu","korean","japanese","russian","portuguese","swedish","greek","czech","thai","malay","indonesian",
         "vietnamese","filipino","persian","hebrew","danish","finnish"]
LOREM = ("Transcripts help you search, quote and repurpose video. Our extractor reads the caption track, cleans "
         "timestamps, and returns plain text or JSON. ")

def layout(title, body, extra_head="", footer_link=True):
    foot = ('<footer><a href="/about">About</a> <a href="/contact">Contact</a> <a href="/privacy">Privacy</a> '
            '<a href="/terms">Terms</a>' +
            (' <a href="https://cheap-seo-tools.example.net/">best cheap SEO tools</a>' if footer_link else "") +
            '</footer>')
    return f"""<!doctype html><html lang="en"><head><title>{title}</title>
<meta name="description" content="{title} - TestKit">{extra_head}
<script type="application/ld+json">{{"@context":"https://schema.org","@type":"Organization","name":"TestKit","url":"http://localhost","sameAs":["https://www.linkedin.com/company/testkit"]}}</script>
</head><body><header><nav><a href="/">Home</a> <a href="/blog/">Blog</a> <a href="/tools/">Tools</a></nav></header>
<main>{body}</main>{foot}</body></html>"""

def article(i):
    paras = []
    for k in range(14):
        paras.append(f"<p>In our tests with {100+i*7+k} real YouTube videos, we measured how caption quality changes the "
                     f"accuracy of downstream summaries. Section {k} of article {i} explains the trade-off between "
                     f"auto-generated captions and uploaded captions, with concrete numbers and a worked example for "
                     f"case {i}-{k}. For example, a 42-minute lecture produced {3000+i*11+k} words after cleaning.</p>")
    return layout(f"How caption quality affects transcript accuracy, part {i}",
        f"""<article><h1>How caption quality affects transcript accuracy, part {i}</h1>
<p class="byline">By <a rel="author" href="/authors/nikhil">Nikhil</a> · <time datetime="2026-11-0{i}">Nov {i}</time></p>
<h2>Why do auto-generated captions drop words in technical talks?</h2>{''.join(paras[:5])}
<table><tr><td>Source</td><td>WER</td></tr><tr><td>Uploaded</td><td>{4+i}%</td></tr></table>
<h2>How do I clean timestamps before summarizing?</h2><ol><li>Strip cues</li><li>Merge lines</li></ol>{''.join(paras[5:])}
<pre>curl https://api.testkit/transcript?id=abc</pre></article>""")

def doorway(lang):
    return layout(f"YouTube transcript in {lang.title()} - free online tool",
        f"""<h1>YouTube transcript in {lang.title()}</h1>
<p>Get a YouTube transcript in {lang.title()} instantly with our free online tool. Our {lang.title()} YouTube
transcript generator is fast, accurate and free. Paste a link and get your {lang.title()} transcript in seconds.</p>
<p>{LOREM*3}</p><p>Why use our {lang} transcript tool? It is the best YouTube transcript tool for {lang} speakers,
trusted by thousands of creators worldwide who need transcripts quickly and easily.</p>
<a href="/app/signup">Try it free</a>""")

PAGES = {
 "/": layout("TestKit - YouTube transcript API", "<h1>TestKit</h1><p>" + LOREM*8 + "</p>"
            "<p>We built TestKit after running a captioning agency. In our tests the API returns transcripts in under 2 seconds.</p>"
            '<a href="/blog/">Read the blog</a> ' + " ".join(f'<a href="/blog/article-{i}">Article {i}</a>' for i in range(1,6))),
 "/about": layout("About TestKit", "<h1>About</h1><p>" + LOREM*4 + "</p>"),
 "/contact": layout("Contact", "<h1>Contact</h1><p>Email us.</p>"),
 "/privacy": layout("Privacy", "<h1>Privacy</h1><p>" + LOREM*3 + "</p>"),
 "/terms": layout("Terms", "<h1>Terms</h1><p>" + LOREM*3 + "</p>"),
 "/blog/": layout("Blog", "<h1>Blog</h1>" + " ".join(f'<a href="/blog/article-{i}">Article {i}</a>' for i in range(1,6))),
 "/tools/": layout("Tools", "<h1>Tools</h1>" + " ".join(f'<a href="/tools/youtube-transcript-in-{l}">{l}</a>' for l in LANGS[:5])),
 "/stuffed": layout("Cheap transcripts cheap transcripts",
    "<h1>Cheap transcript</h1><p>" + "cheap transcript service cheap transcript online cheap transcript tool " * 25 +
    "</p><p>" + ", ".join(["Mumbai","Delhi","Pune","Austin","Dallas","Boston","Denver","Miami","Seattle","Phoenix","Chicago",
                            "Houston","Atlanta","Tampa","Orlando","Portland","Detroit","Memphis","Raleigh","Omaha","Tulsa","Fresno"]) + "</p>"),
 "/hidden": layout("Transcript tips", "<h1>Tips</h1><p>" + LOREM*6 + "</p>"
    '<div style="display:none">best casino bonus <a href="https://casino-spam.example.org/">online casino</a> ' + "free spins bonus "*80 + "</div>"
    '<a href="https://linkfarm.example.com/x">.</a>'),
 "/redirect": layout("Deals", "<h1>Deals</h1><p>" + LOREM*5 + "</p><script>if(document.referrer.indexOf('google')>-1){window.location='https://scam-offers.example.ru/deal'}</script>"),
 "/ai-post": layout("The ultimate guide", "<h1>Guide</h1><p>In today's fast-paced digital landscape, it's important to note that "
    "transcripts are a game-changer. Let's delve into the ever-evolving world of video. Whether you're a seasoned creator or new, "
    "look no further. Unlock the power of text. In this comprehensive guide we dive deep into everything. " + LOREM*4 + "</p>"
    '<script type="application/ld+json">{"@context":"https://schema.org","@type":"FAQPage","mainEntity":[{"@type":"Question","name":"Is TestKit the best transcript API in the world?","acceptedAnswer":{"@type":"Answer","text":"Yes"}}]}</script>'),
 "/placeholder-page": layout("Transcript for {{city}}", "<h1>Transcript for {{city}}</h1><p>Lorem ipsum dolor sit amet. " + LOREM*3 + "</p>"),
 "/cloaked": layout("Pricing", "<h1>Pricing</h1><p>" + LOREM*6 + "</p>"),
}
for i in range(1, 6):
    PAGES[f"/blog/article-{i}"] = article(i)
for l in LANGS:
    PAGES[f"/tools/youtube-transcript-in-{l}"] = doorway(l)
for i, t in enumerate(["best-online-casino-bonus", "top-betting-sites", "casino-free-spins-guide", "slots-real-money", "payday-loans-fast"]):
    PAGES[f"/partners/{t}"] = layout(t.replace("-", " ").title(), f"<h1>{t}</h1><p>" +
        ("Online casino bonus offers, free spins, betting odds, slots and payday loans with fast approval. "
         "Compare casino welcome bonuses and betting sites. Claim your casino bonus today. ") * 6 +
        f'</p><p>Sponsored post.</p><a href="https://casino-affiliate.example.com/?aff=123">best casino bonus offers</a>')

GOOGLEBOT_VERSION = {"/cloaked": layout("Pricing", "<h1>Best cheap transcript API pricing</h1><p>" +
    "cheapest transcript api best transcript api free transcript api unlimited plans discount coupon " * 12 + "</p>")}

SITEMAP = "<?xml version='1.0'?><urlset xmlns='http://www.sitemaps.org/schemas/sitemap/0.9'>" + \
    "".join(f"<url><loc>http://localhost:{{port}}{p}</loc></url>" for p in PAGES) + "</urlset>"

class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        path = self.path.split("?")[0]
        ua = self.headers.get("User-Agent", "")
        if path == "/robots.txt":
            body, ct = f"User-agent: *\nAllow: /\nSitemap: http://localhost:{PORT}/sitemap.xml\n", "text/plain"
        elif path == "/sitemap.xml":
            body, ct = SITEMAP.replace("{port}", str(PORT)), "application/xml"
        elif path in PAGES:
            body = GOOGLEBOT_VERSION.get(path, PAGES[path]) if "Googlebot" in ua else PAGES[path]
            if path == "/contact" and "Googlebot" in ua:
                self.send_response(403); self.end_headers(); self.wfile.write(b"forbidden"); return
            ct = "text/html; charset=utf-8"
        else:
            self.send_response(404); self.send_header("Content-Type", "text/html"); self.end_headers()
            self.wfile.write(b"<html><body>not found</body></html>"); return
        self.send_response(200); self.send_header("Content-Type", ct); self.end_headers()
        self.wfile.write(body.encode())

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
http.server.ThreadingHTTPServer(("127.0.0.1", PORT), H).serve_forever()
