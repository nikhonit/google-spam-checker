#!/usr/bin/env python3
"""End-to-end test: serve a fixture site with planted spam patterns, crawl it, analyze it, and check
that every planted problem is found. Also runs ai_visibility.py against a mock MentionsAPI.

  python3 tests/test_end_to_end.py
"""
import json
import os
import subprocess
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(ROOT, "skills", "google-spam-checker", "scripts")
TESTS = os.path.join(ROOT, "tests")
ENV = {**os.environ, "NO_PROXY": "127.0.0.1,localhost", "no_proxy": "127.0.0.1,localhost"}

EXPECTED = {
    "doorway:/tools/youtube-transcript-in-*": "30 near-identical per-language pages",
    "reputation:/partners/": "off-topic casino/loans section",
    "hidden-links": "hidden outbound casino link",
    "sneaky-redirect": "referrer-conditional JS redirect",
    "cloaking": "different content for Googlebot",
    "keyword-stuffing": "stuffed page + city list",
    "placeholders": "{{city}} / lorem ipsum",
    "faq-hidden": "FAQ schema not on page",
    "sitewide-links": "keyword-anchor footer link on every page",
    "googlebot-status": "403 to Googlebot UA",
}


def main():
    site = subprocess.Popen([sys.executable, os.path.join(TESTS, "fixture_site.py"), "8765"])
    mock = subprocess.Popen([sys.executable, os.path.join(TESTS, "mock_mentionsapi.py"), "8766"])
    time.sleep(1.0)
    failures = []
    try:
        with tempfile.TemporaryDirectory() as out:
            subprocess.run([sys.executable, os.path.join(SCRIPTS, "crawl.py"), "http://localhost:8765", "--out", out,
                            "--max-pages", "100", "--delay", "0", "--googlebot-sample", "60"], check=True, env=ENV)
            subprocess.run([sys.executable, os.path.join(SCRIPTS, "analyze.py"), out], check=True, env=ENV,
                           stdout=subprocess.DEVNULL)
            data = json.load(open(os.path.join(out, "findings.json")))
            ids = {f["id"] for f in data["findings"]}
            for fid, what in EXPECTED.items():
                status = "ok " if fid in ids else "MISSING"
                print(f"  [{status}] {fid}: {what}")
                if fid not in ids:
                    failures.append(fid)
            risk = data["summary"]["spam_risk"]
            print(f"  spam_risk={risk} core_readiness={data['summary']['core_readiness']}")
            if risk < 50:
                failures.append("spam_risk too low for a spammy fixture")
            for f in ("report.md", "pages.csv", "groups.csv", "questions.txt"):
                if not os.path.exists(os.path.join(out, f)):
                    failures.append(f"missing output {f}")

            env = {**ENV, "MENTIONSAPI_BASE": "http://127.0.0.1:8766", "MENTIONSAPI_KEY": "lvk_live_test"}
            r = subprocess.run([sys.executable, os.path.join(SCRIPTS, "ai_visibility.py"), "--brand", "TestKit",
                                "--domain", "testkit.example", "-q", "How do I clean a YouTube transcript for summaries?",
                                "--out", out], env=env, capture_output=True, text=True)
            av = json.load(open(os.path.join(out, "ai_visibility.json")))
            ok = r.returncode == 0 and av["checks"] == 2 and av["domain_cited"] == 2
            print(f"  [{'ok ' if ok else 'FAIL'}] ai_visibility against mock MentionsAPI")
            if not ok:
                failures.append("ai_visibility")
    finally:
        site.terminate()
        mock.terminate()
    if failures:
        print("FAILED:", ", ".join(failures))
        sys.exit(1)
    print("All checks passed.")


if __name__ == "__main__":
    main()
