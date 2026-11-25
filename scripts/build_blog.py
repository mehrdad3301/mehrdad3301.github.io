#!/usr/bin/env python3
"""Build blog HTML from Markdown files in posts/.

Write a post as posts/my-title.md:

    ---
    title: The title
    date: 2026-10-15
    summary: One or two sentences for the blog index.
    ---

    The body is Markdown. Images can use paths from the repo root,
    such as assets/photo.png.

Set draft: true to keep a post out of the build.
Set math: true to render LaTeX written as $...$ or $$...$$.
Set redirect_from: old-slug to keep an old URL working after a rename.
posts/template.md is a draft. Copy it for a new post.

    python3 scripts/build_blog.py

The first run creates .venv and installs Markdown and Pygments there.
"""

from __future__ import annotations

import html
import json
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VENV_PYTHON = ROOT / ".venv" / "bin" / "python"


def venv_has_markdown() -> bool:
    if not VENV_PYTHON.exists():
        return False
    probe = subprocess.run(
        [str(VENV_PYTHON), "-c", "import markdown, pygments"],
        capture_output=True,
    )
    return probe.returncode == 0


def ensure_markdown():
    try:
        import markdown
        import pygments  # noqa: F401
    except ImportError:
        if not venv_has_markdown():
            if not VENV_PYTHON.exists():
                subprocess.check_call([sys.executable, "-m", "venv", ROOT / ".venv"])
            subprocess.check_call(
                [str(VENV_PYTHON), "-m", "pip", "install", "markdown>=3.5", "pygments>=2.18"]
            )
        os_exec()
    return markdown


def os_exec():
    import os

    os.execv(str(VENV_PYTHON), [str(VENV_PYTHON), __file__, *sys.argv[1:]])


markdown = ensure_markdown()

POSTS_DIR = ROOT / "posts"
BLOG_DIR = ROOT / "blog"
LEDE = "Notes on things I am trying to understand."
SITE = "https://mehrdadmahabadi.com"
SITE_NAME = "Mehrdad Aksari Mahabadi"
TITLE_NAME = "Mehrdad A. Mahabadi"

FONTS = (
    "https://fonts.googleapis.com/css2?"
    "family=IBM+Plex+Serif:ital,wght@0,400;0,700;1,400;1,700&amp;display=swap"
)

MD = markdown.Markdown(
    extensions=["fenced_code", "codehilite", "tables", "smarty", "sane_lists", "footnotes", "md_in_html"],
    extension_configs={
        "codehilite": {
            "guess_lang": False,
            "noclasses": False,
            "pygments_style": "colorful",
        }
    },
    output_format="html",
)


# Code spans are matched first so that a "$" inside them is left alone.
MATH_RE = re.compile(
    r"(?P<code>```.*?```|`[^`\n]+`)"
    r"|\$\$(?P<display>.+?)\$\$"
    r"|(?<![\\$])\$(?P<inline>[^$\n]+?)\$",
    re.S,
)

MATHJAX = (
    '  <script defer '
    'src="https://cdn.jsdelivr.net/npm/mathjax@3.2.2/es5/tex-chtml.js"></script>'
)


def rel(path: str) -> str:
    return "../" + path


def parse_post(path: Path) -> dict:
    raw = path.read_text(encoding="utf-8")
    if not raw.startswith("---"):
        sys.exit(f"{path.name}: missing front matter")
    parts = raw.split("---", 2)
    if len(parts) < 3:
        sys.exit(f"{path.name}: front matter was not closed")
    meta: dict[str, str] = {}
    for line in parts[1].splitlines():
        if not line.strip():
            continue
        if ":" not in line:
            sys.exit(f"{path.name}: bad front matter line: {line}")
        key, value = line.split(":", 1)
        meta[key.strip().lower()] = value.strip()
    if "title" not in meta or "date" not in meta:
        sys.exit(f"{path.name}: title and date are required")
    try:
        published = date.fromisoformat(meta["date"])
    except ValueError:
        sys.exit(f"{path.name}: date must be YYYY-MM-DD")
    slug = path.stem
    slug = re.sub(r"^\d{4}-\d{2}-\d{2}-", "", slug)
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug):
        sys.exit(f"{path.name}: use a lowercase hyphenated file name")
    return {
        "title": meta["title"],
        "date": published,
        "summary": meta.get("summary", ""),
        "description": meta.get("description", "") or meta.get("summary", ""),
        "image": meta.get("image", ""),
        "draft": meta.get("draft", "").lower() in {"true", "yes", "1"},
        "redirect_from": meta.get("redirect_from", ""),
        "slug": slug,
        "math": meta.get("math", "").lower() in {"true", "yes", "1"},
        "body": parts[2].strip() + "\n",
        "source": path.name,
    }


def load_posts() -> list[dict]:
    if not POSTS_DIR.exists():
        return []
    posts = []
    seen: set[str] = set()
    for path in sorted(POSTS_DIR.glob("*.md")):
        post = parse_post(path)
        if post["draft"]:
            continue
        if post["slug"] in seen:
            sys.exit(f"Two posts use the slug {post['slug']}")
        seen.add(post["slug"])
        posts.append(post)
    posts.sort(key=lambda post: (post["date"], post["slug"]), reverse=True)
    return posts


def render_body(source: str, math: bool = False) -> str:
    formulas: list[str] = []

    def stash(match: re.Match) -> str:
        if match["code"]:
            return match["code"]
        if match["display"] is not None:
            tex = "\\[" + match["display"] + "\\]"
        else:
            tex = "\\(" + match["inline"] + "\\)"
        formulas.append(html.escape(tex, quote=False))
        return f"@@MATH{len(formulas) - 1}@@"

    # Markdown would eat backslashes and underscores, so hide the LaTeX from it.
    if math:
        source = MATH_RE.sub(stash, source)
    MD.reset()
    rendered = MD.convert(source)
    rendered = re.sub(r"@@MATH(\d+)@@", lambda m: formulas[int(m[1])], rendered)
    return rendered.replace('src="assets/', 'src="../assets/')


def format_date(published: date) -> str:
    return f"{published:%B} {published.day}, {published.year}"


def social_meta(
    og_title: str,
    description: str,
    url: str = "",
    image: str = "",
    og_type: str = "website",
) -> str:
    """Open Graph + Twitter Card tags so shared links render rich previews."""
    lines = [
        f'  <meta property="og:site_name" content="{SITE_NAME}">',
        f'  <meta property="og:type" content="{og_type}">',
        f'  <meta property="og:title" content="{html.escape(og_title)}">',
        f'  <meta property="og:description" content="{html.escape(description)}">',
    ]
    if url:
        lines.append(f'  <meta property="og:url" content="{SITE}/{url}">')
    if image:
        lines += [
            f'  <meta property="og:image" content="{SITE}/{image}">',
            f'  <meta property="og:image:width" content="1200">',
            f'  <meta property="og:image:height" content="630">',
            '  <meta name="twitter:card" content="summary_large_image">',
            f'  <meta name="twitter:title" content="{html.escape(og_title)}">',
            f'  <meta name="twitter:description" content="{html.escape(description)}">',
            f'  <meta name="twitter:image" content="{SITE}/{image}">',
        ]
    else:
        lines += [
            '  <meta name="twitter:card" content="summary">',
            f'  <meta name="twitter:title" content="{html.escape(og_title)}">',
            f'  <meta name="twitter:description" content="{html.escape(description)}">',
        ]
    return "\n".join(lines) + "\n"


def post_json_ld(post: dict, description: str) -> str:
    """BlogPosting structured data so search engines can attribute the post."""
    data = {
        "@context": "https://schema.org",
        "@type": "BlogPosting",
        "headline": post["title"],
        "description": description,
        "datePublished": post["date"].isoformat(),
        "url": f"{SITE}/blog/{post['slug']}.html",
        "author": {"@type": "Person", "name": SITE_NAME, "url": f"{SITE}/"},
    }
    if post["image"]:
        data["image"] = f"{SITE}/{post['image']}"
    payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    return f'  <script type="application/ld+json">{payload}</script>'


def shell(
    title: str,
    description: str,
    main: str,
    current: str,
    url: str = "",
    og_title: str = "",
    image: str = "",
    og_type: str = "website",
    json_ld: str = "",
    math: bool = False,
) -> str:
    home_current = ' aria-current="page"' if current == "home" else ""
    blog_current = ' aria-current="page"' if current == "blog" else ""
    template = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="theme-color" content="#f8f8f8">
  <title>__TITLE__</title>
  <meta name="description" content="__DESCRIPTION__">
  <link rel="canonical" href="__CANONICAL__">
__SOCIAL__
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="__FONTS__" rel="stylesheet">
  <link rel="stylesheet" href="__CSS__">
  <script data-goatcounter="https://makmahabadi.goatcounter.com/count"
          async src="//gc.zgo.at/count.js"></script>
</head>
<body>
  <a class="skip" href="#content">Skip to content</a>
  <div class="page">
    <nav class="site-nav" aria-label="Site">
      <a href="__HOME__"__HOME_CURRENT__>Home</a>
      <a href="__BLOG__"__BLOG_CURRENT__>Blog</a>
    </nav>
    <main id="content" class="prose">
__MAIN__
    </main>
  </div>
</body>
</html>
"""
    return (
        template.replace("__TITLE__", html.escape(title))
        .replace("__DESCRIPTION__", html.escape(description))
        .replace("__CANONICAL__", f"{SITE}/{url}" if url else SITE + "/")
        .replace(
            "__SOCIAL__",
            social_meta(og_title or title, description, url, image, og_type).rstrip("\n")
            + (f"\n{json_ld}" if json_ld else "")
            + (f"\n{MATHJAX}" if math else ""),
        )
        .replace("__FONTS__", FONTS)
        .replace("__CSS__", rel("style.css"))
        .replace("__HOME__", rel("index.html"))
        .replace("__BLOG__", "index.html")
        .replace("__HOME_CURRENT__", home_current)
        .replace("__BLOG_CURRENT__", blog_current)
        .replace("__MAIN__", main)
    )


def render_index(posts: list[dict]) -> str:
    if posts:
        items = []
        for post in posts:
            summary = f"\n        <p>{html.escape(post['summary'])}</p>" if post["summary"] else ""
            items.append(
                "      <li>\n"
                f'        <p class="post-date">{format_date(post["date"])}</p>\n'
                '        <h2><a href="'
                + html.escape(post["slug"])
                + '.html">'
                + html.escape(post["title"])
                + "</a></h2>"
                + summary
                + "\n      </li>"
            )
        listing = "\n    <ul class=\"post-list\">\n" + "\n".join(items) + "\n    </ul>"
    else:
        listing = ""
    main = (
        '    <h1 class="page-title">Blog</h1>\n'
        f'    <p class="lede">{html.escape(LEDE)}</p>{listing}'
    )
    return shell(
        f"Blog — {TITLE_NAME}",
        LEDE,
        main,
        "blog",
        url="blog/",
        og_title="Blog",
    )


def render_post(post: dict) -> str:
    description = post["description"] or post["title"]
    main = (
        "    <article>\n"
        f'      <p class="post-date">{format_date(post["date"])}</p>\n'
        "      <h1>" + html.escape(post["title"]) + "</h1>\n"
        "      " + render_body(post["body"], post["math"]) + "\n"
        "    </article>\n"
        '    <p class="back"><a href="index.html">All posts</a></p>'
    )
    title = f"{post['title']} — {TITLE_NAME}"
    return shell(
        title,
        description,
        main,
        "blog",
        url=f"blog/{post['slug']}.html",
        og_title=post["title"],
        image=post["image"],
        og_type="article",
        json_ld=post_json_ld(post, description),
        math=post["math"],
    )


def render_redirect(post: dict) -> str:
    target = f"{SITE}/blog/{post['slug']}.html"
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>{html.escape(post['title'])}</title>
  <link rel="canonical" href="{target}">
  <meta http-equiv="refresh" content="0; url={target}">
</head>
<body>
  <p>This post has moved to <a href="{target}">{html.escape(post['title'])}</a>.</p>
</body>
</html>
"""


def render_sitemap(posts: list[dict]) -> str:
    latest = max((post["date"] for post in posts), default=date.today())
    urls = [("", latest.isoformat()), ("blog/", latest.isoformat())]
    for post in posts:
        urls.append((f"blog/{post['slug']}.html", post["date"].isoformat()))
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
    ]
    for loc, lastmod in urls:
        lines += [
            "  <url>",
            f"    <loc>{SITE}/{loc}</loc>",
            f"    <lastmod>{lastmod}</lastmod>",
            "  </url>",
        ]
    lines.append("</urlset>")
    return "\n".join(lines) + "\n"


ROBOTS = f"User-agent: *\nAllow: /\n\nSitemap: {SITE}/sitemap.xml\n"


def main() -> None:
    posts = load_posts()
    BLOG_DIR.mkdir(exist_ok=True)
    keep = {"index.html"}
    (BLOG_DIR / "index.html").write_text(render_index(posts), encoding="utf-8")
    for post in posts:
        name = f"{post['slug']}.html"
        keep.add(name)
        (BLOG_DIR / name).write_text(render_post(post), encoding="utf-8")
        if post["redirect_from"]:
            old_name = f"{post['redirect_from']}.html"
            keep.add(old_name)
            (BLOG_DIR / old_name).write_text(render_redirect(post), encoding="utf-8")
    for stale in BLOG_DIR.glob("*.html"):
        if stale.name not in keep:
            stale.unlink()
    (ROOT / "sitemap.xml").write_text(render_sitemap(posts), encoding="utf-8")
    (ROOT / "robots.txt").write_text(ROBOTS, encoding="utf-8")
    print(f"Built {len(posts)} post{'s' if len(posts) != 1 else ''} into {BLOG_DIR}")
    print(f"Wrote sitemap.xml and robots.txt into {ROOT}")


if __name__ == "__main__":
    main()
