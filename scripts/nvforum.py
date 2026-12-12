#!/usr/bin/env python3
"""nvforum - search and read the NVIDIA Developer Forums (Discourse) from the terminal.

Uses only the public, anonymous Discourse JSON API of https://forums.developer.nvidia.com.
Standard library only.

  nvforum.py search "jetpack flash usb timeout" [--solved] [--kb] [--category jetson-agx-orin] [--tag jetson]
                    [--order relevance|latest|views|likes] [--after 2025-01-01] [--page 2] [--json]
  nvforum.py topic 360581            # or a full topic URL; whole thread as markdown, accepted answer flagged
  nvforum.py kb [--category dgx-spark-gb10] [query words]   # Knowledge Base (topics tagged "kb")
  nvforum.py categories [filter]     # slugs to use with --category
"""
import argparse
import html
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

BASE = "https://forums.developer.nvidia.com"
UA = "nvforum-cli/1.0 (+stdlib urllib)"
CACHE_DIR = os.path.expanduser("~/.cache/nvforum")
CAT_TTL = 24 * 3600


def get(path, params=None, raw=False):
    url = BASE + path
    if params:
        url += "?" + urllib.parse.urlencode(params)
    for attempt in range(5):
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                body = r.read().decode("utf-8", "replace")
                return body if raw else json.loads(body)
        except urllib.error.HTTPError as e:
            if e.code in (429, 502, 503, 504) and attempt < 4:
                wait = e.headers.get("Retry-After")
                wait = min(float(wait), 30) if wait and wait.replace(".", "").isdigit() else 2 ** attempt
                print(f"[nvforum] HTTP {e.code}, retrying in {wait:.0f}s", file=sys.stderr)
                time.sleep(wait)
                continue
            if e.code == 404:
                sys.exit(f"Not found (or private/login-only): {url}")
            sys.exit(f"HTTP {e.code} for {url}")
        except urllib.error.URLError as e:
            if attempt < 4:
                time.sleep(2 ** attempt)
                continue
            sys.exit(f"Network error for {url}: {e.reason}")


def categories():
    os.makedirs(CACHE_DIR, exist_ok=True)
    path = os.path.join(CACHE_DIR, "categories.json")
    if os.path.exists(path) and time.time() - os.path.getmtime(path) < CAT_TTL:
        with open(path) as f:
            return {int(k): v for k, v in json.load(f).items()}
    cats = get("/site.json")["categories"]
    by_id = {c["id"]: c for c in cats}
    out = {}
    for c in cats:
        name = c["name"]
        parent = by_id.get(c.get("parent_category_id"))
        if parent:
            name = f"{parent['name']} / {name}"
        out[c["id"]] = {"name": name, "slug": c["slug"], "topics": c.get("topic_count", 0),
                        "parent_slug": parent["slug"] if parent else None}
    with open(path, "w") as f:
        json.dump(out, f)
    return out


def strip_html(s):
    s = re.sub(r"<[^>]+>", "", s or "")
    return html.unescape(re.sub(r"\s+", " ", s)).strip()


def build_query(words, a, kb=False):
    q = list(words)
    if kb or getattr(a, "kb", False):
        q.append("tags:kb")
    if getattr(a, "solved", False):
        q.append("status:solved")
    if getattr(a, "category", None):
        q.append(f"#{a.category}")
    for t in getattr(a, "tag", None) or []:
        q.append(f"tags:{t}")
    if getattr(a, "after", None):
        q.append(f"after:{a.after}")
    if getattr(a, "before", None):
        q.append(f"before:{a.before}")
    if getattr(a, "order", None) and a.order != "relevance":
        q.append(f"order:{a.order}")
    return " ".join(q)


def run_search(q, page, as_json, limit):
    params = {"q": q}
    if page > 1:
        params["page"] = page
    d = get("/search.json", params)
    topics = d.get("topics") or []
    blurbs = {}
    for p in d.get("posts") or []:
        blurbs.setdefault(p["topic_id"], (p.get("post_number"), p.get("blurb", "")))
    cats = categories()
    rows = []
    for t in topics[:limit]:
        c = cats.get(t.get("category_id"), {})
        pn, blurb = blurbs.get(t["id"], (None, ""))
        rows.append({
            "id": t["id"], "title": html.unescape(t.get("title", "")),
            "category": c.get("name", str(t.get("category_id"))),
            "tags": [x["name"] if isinstance(x, dict) else x for x in t.get("tags") or []],
            "solved": bool(t.get("has_accepted_answer")),
            "replies": t.get("posts_count", 1) - 1,
            "last_activity": (t.get("last_posted_at") or t.get("bumped_at") or "")[:10],
            "created": (t.get("created_at") or "")[:10],
            "url": f"{BASE}/t/{t.get('slug', 'x')}/{t['id']}" + (f"/{pn}" if pn and pn > 1 else ""),
            "match": html.unescape(blurb),
        })
    more = (d.get("grouped_search_result") or {}).get("more_full_page_results")
    if as_json:
        print(json.dumps({"query": q, "page": page, "more": bool(more), "results": rows}, indent=1))
        return
    print(f"query: {q}   (page {page}, {len(rows)} results{', more available: --page ' + str(page + 1) if more else ''})\n")
    if not rows:
        print("No results. Try fewer/different words, drop filters, or use --order latest.")
    for r in rows:
        flags = " [SOLVED]" if r["solved"] else ""
        print(f"#{r['id']}{flags}  {r['title']}")
        print(f"   {r['category']} | tags: {', '.join(r['tags']) or '-'} | {r['replies']} replies | created {r['created']} | active {r['last_activity']}")
        print(f"   {r['url']}")
        if r["match"]:
            print(f"   > {r['match'][:300]}")
        print()


def cmd_search(a):
    run_search(build_query(a.query, a), a.page, a.json, a.limit)


def cmd_kb(a):
    if not a.order:
        a.order = "latest" if not a.query else "relevance"
    run_search(build_query(a.query, a, kb=True), a.page, a.json, a.limit)


def topic_id(s):
    m = re.search(r"/t/(?:[^/]+/)?(\d+)", s)
    if m:
        return int(m.group(1))
    if s.isdigit():
        return int(s)
    sys.exit(f"Can't parse topic id from {s!r}")


def cmd_topic(a):
    tid = topic_id(a.topic)
    meta = get(f"/t/{tid}.json")
    cats = categories()
    accepted = [x["post_number"] for x in meta.get("accepted_answers") or []]
    tags = [x["name"] if isinstance(x, dict) else x for x in meta.get("tags") or []]
    print(f"# {meta.get('title')}")
    print(f"{BASE}/t/{meta.get('slug')}/{tid}")
    print(f"category: {cats.get(meta.get('category_id'), {}).get('name')} | tags: {', '.join(tags) or '-'} | "
          f"posts: {meta.get('posts_count')} | views: {meta.get('views')} | created {str(meta.get('created_at'))[:10]}"
          f" | last post {str(meta.get('last_posted_at'))[:10]}")
    if accepted:
        print(f"ACCEPTED ANSWER: post #{', #'.join(map(str, accepted))}")
    print()

    # /raw/<id> = whole thread as markdown, 100 posts per page, posts separated by a dashed line
    posts, page = [], 1
    while len(posts) < a.max_posts:
        body = get(f"/raw/{tid}", {"page": page} if page > 1 else None, raw=True)
        chunk = [p.strip() for p in re.split(r"\n-{20,}\n", body) if p.strip()]
        if not chunk:
            break
        posts += chunk
        if len(chunk) < 100:
            break
        page += 1
    if a.accepted_only and accepted:
        posts = [p for p in posts if re.match(rf"^.*\| #({'|'.join(map(str, accepted + [1]))})\s*$", p.split("\n", 1)[0])]
    for p in posts[: a.max_posts]:
        head, _, text = p.partition("\n")
        m = re.search(r"#(\d+)\s*$", head)
        mark = "  <== ACCEPTED ANSWER" if m and int(m.group(1)) in accepted else ""
        if a.max_chars and len(text) > a.max_chars:
            text = text[: a.max_chars] + f"\n[... truncated, {len(text) - a.max_chars} more chars]"
        print(f"## {head}{mark}\n{text.strip()}\n")
    total = meta.get("posts_count") or 0
    if not (a.accepted_only and accepted) and total > len(posts[: a.max_posts]):
        print(f"[showing {min(len(posts), a.max_posts)} of {total} posts; raise --max-posts to see more]")


def cmd_categories(a):
    cats = categories()
    f = " ".join(a.filter).lower()
    rows = sorted(cats.values(), key=lambda c: c["name"].lower())
    for c in rows:
        if f and f not in c["name"].lower() and f not in c["slug"]:
            continue
        key = f"{c['parent_slug']}:{c['slug']}" if c.get("parent_slug") else c["slug"]
        print(f"{key:<55} {c['name']}  ({c['topics']} topics)")


def main():
    p = argparse.ArgumentParser(description="Search/read NVIDIA Developer Forums")
    sub = p.add_subparsers(dest="cmd", required=True)

    def filters(sp, order_default="relevance"):
        sp.add_argument("--category", "-c", help="category key from `categories` (slug or parent:child), e.g. jetson-agx-orin; a parent includes its subcategories")
        sp.add_argument("--tag", "-t", action="append", help="require tag (repeatable), e.g. jetpack")
        sp.add_argument("--solved", action="store_true", help="only topics with an accepted answer")
        sp.add_argument("--order", choices=["relevance", "latest", "latest_topic", "views", "likes"], default=order_default)
        sp.add_argument("--after", help="YYYY-MM-DD")
        sp.add_argument("--before", help="YYYY-MM-DD")
        sp.add_argument("--page", type=int, default=1)
        sp.add_argument("--limit", type=int, default=20)
        sp.add_argument("--json", action="store_true")

    s = sub.add_parser("search", help="full-text search")
    s.add_argument("query", nargs="+")
    s.add_argument("--kb", action="store_true", help="only Knowledge Base (kb-tagged) topics")
    filters(s)
    s.set_defaults(fn=cmd_search)

    k = sub.add_parser("kb", help="list/search Knowledge Base topics")
    k.add_argument("query", nargs="*")
    filters(k, order_default=None)
    k.set_defaults(fn=cmd_kb)

    t = sub.add_parser("topic", help="read a whole thread")
    t.add_argument("topic", help="topic id or URL")
    t.add_argument("--max-posts", type=int, default=40)
    t.add_argument("--max-chars", type=int, default=4000, help="truncate each post (0 = no limit)")
    t.add_argument("--accepted-only", action="store_true", help="only the question and accepted answer")
    t.set_defaults(fn=cmd_topic)

    c = sub.add_parser("categories", help="list category slugs")
    c.add_argument("filter", nargs="*")
    c.set_defaults(fn=cmd_categories)

    a = p.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
