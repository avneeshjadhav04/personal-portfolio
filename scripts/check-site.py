#!/usr/bin/env python3
"""Zero-dependency static quality gate (trimmed to current scope).

Checks: local links/assets exist, in-page anchors, duplicate ids,
heading order + single h1, lang/charset/viewport/title/meta-description,
img alt + width/height matching real intrinsic size (PNG/JPEG/WebP),
iframe titles, JSON-LD parses, theme toggle + filter toolbar + contact
form + FAQ present, no YouTube facade (forbidden in this repo),
SEO uses the live domain (absolute canonical/og:url + JSON-LD site URL), manifest
icons exist, sitemap XML parses.
"""
import json
import os
import re
import struct
import sys
import urllib.parse
import xml.etree.ElementTree as ET
from html.parser import HTMLParser

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ERRORS = []


def err(msg):
    ERRORS.append(msg)


def local_path(url):
    if not url or url.startswith(("http://", "https://", "mailto:", "tel:", "data:", "#")):
        return None
    url = urllib.parse.unquote(url.split("#")[0].split("?")[0])
    if not url or url.startswith("{"):
        return None
    if url.startswith("/"):
        return os.path.join(ROOT, url.lstrip("/"))
    return None


def img_size(path):
    with open(path, "rb") as f:
        head = f.read(64)
    if head[:8] == b"\x89PNG\r\n\x1a\n":
        w, h = struct.unpack(">II", head[16:24])
        return w, h
    if head[:2] == b"\xff\xd8":
        with open(path, "rb") as f:
            data = f.read()
        i = 2
        while i < len(data):
            if data[i] != 0xFF:
                i += 1
                continue
            marker = data[i + 1]
            if marker in (0xC0, 0xC1, 0xC2):
                h, w = struct.unpack(">HH", data[i + 5:i + 9])
                return w, h
            if marker == 0xD9:
                break
            ln = struct.unpack(">H", data[i + 2:i + 4])[0]
            i += 2 + ln
        raise ValueError("no SOF in JPEG")
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        if head[12:16] == b"VP8 ":
            w = struct.unpack("<H", head[26:28])[0] & 0x3FFF
            h = struct.unpack("<H", head[28:30])[0] & 0x3FFF
            return w, h
        if head[12:16] == b"VP8L":
            b = struct.unpack("<I", head[21:25])[0]
            return (b & 0x3FFF) + 1, ((b >> 14) & 0x3FFF) + 1
        if head[12:16] == b"VP8X":
            w = struct.unpack("<I", head[24:27] + b"\x00")[0] + 1
            h = struct.unpack("<I", head[27:30] + b"\x00")[0] + 1
            return w, h
    raise ValueError("unknown image format")


class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.ids = {}
        self.headings = []
        self.imgs = []
        self.iframes = []
        self.links = []
        self.scripts_ld = []
        self.in_ld = False
        self.ld_buf = ""
        self.meta = {}
        self.title = ""
        self.in_title = False
        self.lang = None
        self.h1_count = 0
        self.labels = set()
        self.yt_depth = 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "a" and "yt" in a.get("class", "").split():
            self.yt_depth += 1
        if tag == "html":
            self.lang = a.get("lang")
        if tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            self.headings.append(tag)
            if tag == "h1":
                self.h1_count += 1
        if "id" in a:
            self.ids.setdefault(a["id"], []).append(self.getpos())
        if tag == "img":
            self.imgs.append((dict(a, _in_yt=self.yt_depth > 0), self.getpos()))
        if tag == "iframe":
            self.iframes.append((a, self.getpos()))
        if tag in ("a", "link", "source"):
            for k in ("href", "src", "srcset"):
                if k in a:
                    self.links.append((tag, k, a[k], self.getpos()))
        if tag == "script" and a.get("type") == "application/ld+json":
            self.in_ld = True
            self.ld_buf = ""
        if tag == "meta":
            name = a.get("name") or a.get("property")
            if name and "content" in a:
                self.meta[name] = a["content"]
        if tag == "title":
            self.in_title = True
        if tag == "label" and a.get("for"):
            self.labels.add(a["for"])

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False
        if tag == "a" and self.yt_depth:
            self.yt_depth -= 1
        if tag == "script" and self.in_ld:
            self.in_ld = False
            self.scripts_ld.append(self.ld_buf)

    def handle_data(self, data):
        if self.in_title:
            self.title += data
        if self.in_ld:
            self.ld_buf += data


def main():
    index = os.path.join(ROOT, "index.html")
    if not os.path.exists(index):
        print("FAIL index.html missing")
        return 1
    html = open(index, encoding="utf-8").read()
    p = Page()
    p.feed(html)

    if p.lang != "en":
        err(f"<html lang> should be 'en', got {p.lang!r}")
    if '<meta charset' not in html:
        err("missing <meta charset>")
    if 'name="viewport"' not in html:
        err("missing viewport meta")
    if not p.title.strip():
        err("missing <title>")
    desc = p.meta.get("description", "")
    if not (50 <= len(desc) <= 200):
        err(f"meta description length {len(desc)} not in 50..200")
    if p.h1_count != 1:
        err(f"expected exactly 1 h1, found {p.h1_count}")
    order = [int(h[1]) for h in p.headings]
    for a, b in zip(order, order[1:]):
        if b > a + 1:
            err(f"heading order skips level: {order}")
            break
    ids = set(p.ids)
    for _id, poses in p.ids.items():
        if len(poses) > 1:
            err(f"duplicate id #{_id}")
    for tag, attr, url, pos in p.links:
        if attr == "srcset":
            for part in url.split(","):
                u = part.strip().split(" ")[0]
                lp = local_path(u)
                if lp and not os.path.exists(lp):
                    err(f"{pos} {tag}[srcset] missing {u}")
            continue
        if tag == "link" and url.startswith("https://fonts."):
            continue
        lp = local_path(url)
        if lp and not os.path.exists(lp):
            err(f"{pos} {tag}[{attr}] missing file {url}")
    for m in re.finditer(r'href="#([^"]+)"', html):
        if m.group(1) not in ids:
            err(f"in-page anchor #{m.group(1)} has no target")
    for a, pos in p.imgs:
        src = a.get("src", "")
        if not src:
            continue  # template image (e.g. lightbox), populated on open
        if not a.get("alt") and not (a.get("alt") == "" and a.pop("_in_yt", False)):
            err(f"{pos} <img src={src!r}> missing alt")
        lp = local_path(src)
        if lp and lp.startswith(ROOT) and os.path.exists(lp):
            if not a.get("width") or not a.get("height"):
                err(f"{pos} <img src={src!r}> missing width/height")
            else:
                try:
                    w, h = img_size(lp)
                    if int(a["width"]) != w or int(a["height"]) != h:
                        err(f"{pos} <img src={src!r}> declares {a['width']}x{a['height']} but file is {w}x{h}")
                except Exception as e:
                    err(f"{pos} cannot read size of {src}: {e}")
        elif lp and not os.path.exists(lp):
            err(f"{pos} <img src={src!r}> file missing")
    for a, pos in p.iframes:
        if not a.get("title"):
            err(f"{pos} <iframe> missing title")
    for i, block in enumerate(p.scripts_ld):
        try:
            json.loads(block)
        except Exception as e:
            err(f"JSON-LD block {i} does not parse: {e}")
    for needle in ['id="theme-toggle"', 'id="project-search"', 'id="project-sort"',
                    'id="contact-form"', 'id="faq"', 'id="cv-dialog"',
                    'id="to-top"', 'for="cf-name"', 'for="cf-email"', 'for="cf-message"']:
        if needle not in html:
            err(f"missing expected {needle}")
    if '<iframe src="https://www.youtube-nocookie' in html:
        err("YouTube players must load on click only: no direct youtube iframe embeds")
    for m in re.finditer(r'<a class="yt" data-yt="([A-Za-z0-9_-]+)"[^>]*>', html):
        tag = m.group(0)
        if 'aria-label="Play video:' not in tag:
            err("facade link missing aria-label 'Play video: …'")
        if 'watch?v=' + m.group(1) not in tag:
            err(f"facade link for {m.group(1)} should fall back to its watch URL")
    if html.count('class="yt"') != 4:
        err(f"expected 4 click-to-play facades, found {html.count('class=\"yt\"')}")
    if '<link rel="canonical" href="https://avneeshjadhav.com/"' not in html:
        err("missing canonical https://avneeshjadhav.com/")
    if '<meta property="og:url" content="https://avneeshjadhav.com/"' not in html:
        err("missing absolute og:url https://avneeshjadhav.com/")
    if '<meta property="og:image" content="https://avneeshjadhav.com/social-preview.png"' not in html:
        err("og:image should be absolute https://avneeshjadhav.com/social-preview.png")
    if '"url":"https://avneeshjadhav.com/"' not in html:
        err("JSON-LD should carry the absolute site URL")
    for f in ["social-preview.png", "avatar.webp", "avatar-320.webp", "avatar.jpg",
              "photo-conference.webp", "thumb-LhgXK4dvE3w.webp", "thumb-e3es5UZgxq0.webp",
              "thumb-9IFsgYa_b7c.webp", "thumb-9f2AL8xu1NU.webp", "icon-192.png", "icon-512.png",
              "apple-touch-icon.png", "favicon.ico", "site.webmanifest",
              "llms.txt", "ai.txt", "robots.txt", "sitemap.xml"]:
        if not os.path.exists(os.path.join(ROOT, f)):
            err(f"missing required file /{f}")
    try:
        w, h = img_size(os.path.join(ROOT, "social-preview.png"))
        if (w, h) != (1200, 630):
            err(f"social-preview.png should be 1200x630, got {w}x{h}")
    except Exception as e:
        err(f"cannot read social-preview.png: {e}")
    try:
        man = json.load(open(os.path.join(ROOT, "site.webmanifest"), encoding="utf-8"))
        for key in ("name", "start_url", "display", "icons"):
            if key not in man:
                err(f"manifest missing {key}")
    except Exception as e:
        err(f"manifest does not parse: {e}")
    try:
        ET.parse(os.path.join(ROOT, "sitemap.xml"))
    except Exception as e:
        err(f"sitemap.xml does not parse: {e}")
    if "<loc>https://avneeshjadhav.com/</loc>" not in open(os.path.join(ROOT, "sitemap.xml"), encoding="utf-8").read():
        err("sitemap.xml <loc> should be https://avneeshjadhav.com/")
    robots = open(os.path.join(ROOT, "robots.txt"), encoding="utf-8").read()
    if "GPTBot" not in robots:
        err("robots.txt should allow AI bots (GPTBot)")
    if "Sitemap: https://avneeshjadhav.com/sitemap.xml" not in robots:
        err("robots.txt should declare Sitemap: https://avneeshjadhav.com/sitemap.xml")
    for host in ("fonts.googleapis.com", "fonts.gstatic.com"):
        if host in html:
            err(f"fonts are self-hosted: unexpected reference to {host}")
    p404 = os.path.join(ROOT, "404.html")
    if os.path.exists(p404):
        html404 = open(p404, encoding="utf-8").read()
        for host in ("fonts.googleapis.com", "fonts.gstatic.com"):
            if host in html404:
                err(f"fonts are self-hosted: unexpected reference to {host} in 404.html")
    for f in ["fonts/archivo-black-400.woff2", "fonts/space-grotesk-400.woff2",
              "fonts/space-grotesk-500.woff2", "fonts/space-grotesk-600.woff2",
              "fonts/space-grotesk-700.woff2", "fonts/space-mono-400.woff2",
              "fonts/space-mono-700.woff2", "fonts/OFL.txt"]:
        if not os.path.exists(os.path.join(ROOT, f)):
            err(f"missing required /{f}")
    m = re.search(r'<meta http-equiv="Content-Security-Policy" content="([^"]+)"', html)
    if not m:
        err("missing Content-Security-Policy meta")
    else:
        csp = m.group(1)
        if "https://www.youtube-nocookie.com" not in csp:
            err("CSP must allow the youtube-nocookie player frames")
        if "font-src 'self'" not in csp:
            err("CSP font-src should be 'self' (fonts are local)")
        ext = set()
        for u in re.findall(r'<iframe[^>]+src="(https://[^"]+)"', html):
            ext.add(urllib.parse.urlparse(u).netloc)
        for tag in re.findall(r'<link[^>]+href="https://[^"]+"[^>]*>', html):
            if 'rel="canonical"' in tag:
                continue  # canonical is metadata, not a fetched subresource
            m2 = re.search(r'href="(https://[^"]+)"', tag)
            if m2:
                ext.add(urllib.parse.urlparse(m2.group(1)).netloc)
        for host in sorted(ext):
            if host not in csp:
                err(f"CSP does not allow external origin {host}")
    if ERRORS:
        print(f"FAIL {len(ERRORS)} problem(s):")
        for e in ERRORS:
            print(f" - {e}")
        return 1
    print("OK all checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
