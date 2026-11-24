#!/usr/bin/env python3
"""site-check: static sweep of a website folder before (and after) every upload.

Usage:
  python site_check.py <site_folder> [--origin https://example.com] [--analytics G-XXXX] [--new /path/]

Reads every .html file under the folder and checks the things that break silently:
canonical and og:url, sitemap agreement, titles and descriptions, a stray noindex,
the analytics tag, leftover build markers, form fields, broken local links,
one h1 per page, image sizes, robots.txt and llms.txt for AI crawlers.
Prints 1 table, worst first. Exit code 1 if anything FAILs.
MIT licence. Built by Neel Jadhav, Hyalith AI (hyalith.ai/resources)."""
import argparse, os, re, sys

MARKERS = [r"@@[A-Z_]+@@", r"\bTODO\b", r"\bTKTK\b", r"\blorem ipsum\b", r"\bXXX\b",
           r"(?<![\w*])\*\*(?=\S)", r"^\s*#{1,6}\s", r"\bundefined\b", r"\bNaN\b", r"you@example"]
AI_BOTS = ["GPTBot", "OAI-SearchBot", "ClaudeBot", "PerplexityBot", "Google-Extended"]

rows = []
def rec(status, page, check, detail=""):
    rows.append((status, page, check, detail))

def read(p):
    with open(p, encoding="utf-8", errors="replace") as f:
        return f.read()

def one(pat, s, flags=0):
    m = re.search(pat, s, flags)
    return m.group(1) if m else None

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("root")
    ap.add_argument("--origin", default=None, help="https://yourdomain.com; read from sitemap.xml if left out")
    ap.add_argument("--analytics", default=None, help="an ID that must appear on every page, e.g. G-XXXXXXX")
    ap.add_argument("--new", default=None, help="path of a page you just added, e.g. /blog/my-post/")
    a = ap.parse_args()
    root = os.path.abspath(a.root)

    pages = []
    for dp, dn, fn in os.walk(root):
        dn[:] = [d for d in dn if not d.startswith((".", "_"))]
        pages += [os.path.join(dp, f) for f in fn if f.endswith(".html")]
    pages.sort()

    # sitemap
    smp = os.path.join(root, "sitemap.xml")
    locs = re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", read(smp)) if os.path.exists(smp) else []
    origin = a.origin or (re.match(r"(https?://[^/]+)", locs[0]).group(1) if locs else "")
    if not os.path.exists(smp):
        rec("FAIL", "sitemap.xml", "exists", "missing: search engines find new pages late")
    else:
        rec("INFO", "sitemap.xml", "urls listed", str(len(locs)))
        if len(locs) != len(set(locs)):
            rec("FAIL", "sitemap.xml", "duplicate urls")
    by_path = {l[len(origin):] or "/": l for l in locs if origin and l.startswith(origin)}

    # robots.txt and llms.txt
    rob = os.path.join(root, "robots.txt")
    if not os.path.exists(rob):
        rec("WARN", "robots.txt", "exists", "missing")
    else:
        r = read(rob)
        if "sitemap:" not in r.lower():
            rec("WARN", "robots.txt", "names the sitemap", "no Sitemap: line")
        blocked = [b for b in AI_BOTS if re.search(rf"User-agent:\s*{b}\s*\n\s*Disallow:\s*/\s*$", r, re.I | re.M)]
        if blocked:
            rec("WARN", "robots.txt", "AI crawlers blocked", ", ".join(blocked))
    if not os.path.exists(os.path.join(root, "llms.txt")):
        rec("WARN", "llms.txt", "exists", "missing: AI assistants get no summary of the site")

    for p in pages:
        rel = "/" + os.path.relpath(p, root).replace(os.sep, "/")
        s = read(p)
        is404 = rel.endswith("404.html")

        can = one(r'rel="canonical"\s+href="([^"]+)"', s) or one(r'href="([^"]+)"\s+rel="canonical"', s)
        og = one(r'property="og:url"\s+content="([^"]+)"', s) or one(r'content="([^"]+)"\s+property="og:url"', s)
        if not is404:
            if not can:
                rec("FAIL", rel, "canonical", "missing")
            else:
                if og and og != can:
                    rec("FAIL", rel, "og:url matches canonical", f"{og} vs {can}")
                if origin and locs:
                    cpath = can[len(origin):] if can.startswith(origin) else None
                    if cpath is None:
                        rec("FAIL", rel, "canonical on your domain", can)
                    elif cpath not in by_path:
                        near = [k for k in by_path if k.rstrip("/") == cpath.rstrip("/")]
                        rec("FAIL", rel, "canonical matches sitemap",
                            f"trailing slash differs: page {cpath}, sitemap {near[0]}" if near else f"{cpath} not in sitemap")

        t = one(r"<title>(.*?)</title>", s, re.S)
        if not t or not t.strip():
            rec("FAIL", rel, "title", "empty")
        elif len(t.strip()) > 65:
            rec("WARN", rel, "title length", f"{len(t.strip())} chars, Google cuts at about 60")
        d = one(r'name="description"\s+content="([^"]*)"', s)
        if not d:
            rec("FAIL", rel, "meta description", "missing")
        elif not 110 <= len(d) <= 165:
            rec("WARN", rel, "meta description length", f"{len(d)} chars, aim for 140 to 160")

        if re.search(r'name="robots"[^>]*noindex', s, re.I) and not is404:
            rec("FAIL", rel, "noindex", "page tells Google not to list it")
        if a.analytics and a.analytics not in s:
            rec("FAIL", rel, "analytics tag", f"{a.analytics} missing")

        h1 = len(re.findall(r"<h1[\s>]", s, re.I))
        if h1 != 1 and not is404:
            rec("WARN", rel, "h1 count", str(h1))
        no_size = [i for i in re.findall(r"<img[^>]*>", s, re.I) if not ("width=" in i and "height=" in i)]
        if no_size:
            rec("WARN", rel, "images without width and height", f"{len(no_size)}: the page jumps while loading")

        body = re.sub(r"<(script|style)\b.*?</\1>", "", s, flags=re.S | re.I)
        hits = [m.group(0) for pat in MARKERS for m in re.finditer(pat, body, re.M | re.I)]
        if hits:
            rec("FAIL", rel, "leftover build marker", ", ".join(sorted(set(hits)))[:80])

        for f in re.findall(r"<form\b.*?</form>", s, re.S | re.I):
            act = one(r'<form[^>]*action="([^"]*)"', f)
            if act is not None and not act.strip():
                rec("FAIL", rel, "form action", "empty: the form submits nowhere")
            if not re.search(r'<input[^>]*name="[^"]+"', f):
                rec("FAIL", rel, "form fields", "inputs have no name: nothing is captured")

        for src in set(re.findall(r'(?:src|href)="(/[^"#?]*)"', s)):
            if src.startswith("//") or src == "/":
                continue
            c = os.path.join(root, src.lstrip("/"))
            if not any(os.path.exists(x) for x in (c, c.rstrip("/") + "/index.html", c.rstrip("/") + ".html")):
                rec("FAIL", rel, "broken link", src)

    if a.new:
        n = a.new.strip("/")
        cand = [os.path.join(root, n, "index.html"), os.path.join(root, n + ".html")]
        rec("PASS" if any(os.path.exists(c) for c in cand) else "FAIL", a.new, "new page on disk")
        if locs:
            rec("PASS" if a.new in by_path or a.new.rstrip("/") in by_path else "FAIL", a.new, "new page in sitemap")
        linked = sum(1 for p in pages if a.new.rstrip("/") in read(p) and os.path.abspath(p) not in map(os.path.abspath, cand))
        rec("PASS" if linked else "FAIL", a.new, "linked from another page", f"{linked} page(s)" if linked else "orphan")

    order = {"FAIL": 0, "WARN": 1, "INFO": 2, "PASS": 3}
    rows.sort(key=lambda r: (order[r[0]], r[1], r[2]))
    w = max((len(r[1]) for r in rows), default=10)
    for st, pg, ck, dt in rows:
        print(f"{st:4}  {pg:<{w}}  {ck}" + (f"  |  {dt}" if dt else ""))
    fails = sum(r[0] == "FAIL" for r in rows)
    warns = sum(r[0] == "WARN" for r in rows)
    print("-" * 60)
    print(f"{len(pages)} pages checked   FAIL={fails}  WARN={warns}")
    sys.exit(1 if fails else 0)

if __name__ == "__main__":
    main()
