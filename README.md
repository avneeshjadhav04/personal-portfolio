# Avneesh Jadhav — Personal Portfolio

A personal portfolio with a neo-brutalist design system — built as a **static site** for maximum performance.

No frameworks. No build step. No dependencies. One `index.html` containing all markup, styles, and scripts, plus a handful of root-level assets (`fonts/`, `social-preview.png`, `icon-*.png`, `site.webmanifest`) and SEO/agent files (`sitemap.xml`, `robots.txt`, `llms.txt`, `ai.txt`, `.well-known/ai-plugin.json`).

---

## Stack

- **HTML5** — semantic, all 8 sections pre-rendered inline (content is fully visible with JS disabled; JavaScript is progressive enhancement only)
- **CSS3** — custom design tokens, brutalist card/shadow system, light + dark themes (`prefers-color-scheme` + manual `data-theme` override synced across tabs), `IntersectionObserver`-triggered header reveals, responsive grids, print stylesheet
- **Vanilla JavaScript** — scroll progress + back-to-top, active-section nav, keyboard-friendly mobile menu (Esc/outside/focus handling), smooth scroll with reduced-motion respect, project filter/search/sort with shareable URL state, deep-linkable cards, copy-email/link buttons, mailto contact form with draft + fallback, lazy CV preview dialog, achievement lightbox (never required for content)
- **Self-hosted fonts (OFL 1.1)** — Archivo Black, Space Grotesk (400–700) and Space Mono (400/700) as local woff2 with `font-display:swap`; license texts in `fonts/OFL.txt`. Zero third-party requests on load (only the opt-in YouTube embeds)
- **SEO** — single `h1`, crawlable anchor nav, `author`/`robots`/`theme-color`/`referrer` meta, Content-Security-Policy, JSON-LD graph (`Person` + `WebSite` with `SearchAction` + `ProfilePage` + 10-project `ItemList` + `FAQPage` mirroring the visible FAQ), `sitemap.xml`, `robots.txt` (AI crawlers explicitly allowed), `rel="me"` profile links, `<noscript>` video fallbacks, `<time datetime>` dates
- **AI-agent ready** — `llms.txt` (plain-text site summary), `ai.txt` (agent usage note), `.well-known/ai-plugin.json` (identity manifest), `<link rel="alternate">` discovery
- **PWA-lite** — `site.webmanifest` (install shortcuts, categories), self-generated icons (`favicon.ico`, `icon-192/512.png`, `apple-touch-icon.png`), social preview card (`social-preview.png`, 1200×630)
- **Quality gate** — `scripts/check-site.py` (stdlib only): local links/assets, anchors, headings, alt + intrinsic image dims, iframe titles, JSON-LD, landmarks, CSP consistency, manifest/sitemap validity

## Why no framework?

The site is 100% static content with 8 sections. Dropping React, Motion, Lenis, and the entire Node.js toolchain keeps the payload to one HTML file plus a handful of images/fonts and makes First Contentful Paint effectively instant.

## Run it

Open `index.html` directly, or serve statically:

```bash
python3 -m http.server 8000
# → http://localhost:8000
```

## Checks

```bash
python3 scripts/check-site.py
```

## Deploy

Upload the folder to any static host (GitHub Pages, Netlify, Vercel, Cloudflare Pages, S3, Render Static). `404.html`, `robots.txt`, `sitemap.xml`, `llms.txt`, `ai.txt`, `.well-known/ai-plugin.json`, `site.webmanifest`, icons, fonts, and `social-preview.png` are included.

## When you get a domain

1. Use absolute URLs in `sitemap.xml` (`https://yourdomain.com/…`) and add back `Sitemap: https://yourdomain.com/sitemap.xml` to `robots.txt`.
2. Add `<link rel="canonical" href="https://yourdomain.com/">` to `index.html`.
3. Switch `og:url` / `og:image` (and Twitter equivalents) to absolute `https://yourdomain.com/…` URLs.
4. Add the absolute URL as `url` on the JSON-LD `WebSite` node.
5. Verify in Google Search Console and submit the sitemap.
