# MCC Docs

Public documentation site. Static HTML hosted on GitHub Pages.

## Writing docs

All docs are standalone HTML files that link to `style.css` for consistent styling. No framework. The only build step is the generated "All pages" index (see below).

### File structure

```
index.html          # Curated landing page with card links
all/index.html      # Generated on deploy, not committed: every page, by folder
bin/build-all-pages.py  # The generator
style.css           # Shared dark-theme stylesheet
message/            # Message mechanics series
stream/             # Stream library series
game/               # Game project explorations
*.html              # Standalone docs (no siblings yet)
```

### Topic folders

Docs are grouped by concept into **topic folders**. Convention:

- All docs about a topic live in the same folder (e.g., `stream/`)
- All files in a subfolder are **assumed related** — no explicit linking required
- When a second doc on the same topic appears, create a folder and move both in
- Standalone docs live at the root until they get a sibling
- Docs in subfolders use `../style.css` for the stylesheet

### Creating a new doc

1. Create a new `.html` file in the appropriate topic folder (or at the root if standalone)
2. Use this template:

```html
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Doc Title</title>
<link rel="stylesheet" href="style.css">
</head>
<body>

<nav style="margin-bottom: 1.5rem; font-size: 0.85rem;">
  <a href="index.html" style="color: #5dade2; text-decoration: none;">MCC Docs</a>
</nav>

<h1>Doc Title</h1>
<p class="subtitle">One-line description.</p>

<!-- Content here. Use h2 for sections, .card for callouts, .tag for labels -->

</body>
</html>
```

For docs in subdirectories, adjust the stylesheet path: `href="../../style.css"`.

3. Add a card entry to `index.html` under the appropriate section:

```html
<div class="card">
  <div class="title"><a href="your-doc.html">Title</a></div>
  <div class="desc">
    <span class="tag new">New</span>
    One-line description of what the doc covers.
  </div>
</div>
```

### The generated "All pages" index

The deploy workflow runs `bin/build-all-pages.py` before uploading the site. It writes `all/index.html` (served at `/all/`), listing every HTML page with its title, path and last git change, grouped by folder. A new page appears there without any hand edit; the card on `index.html` is for curation only.

- A page with `<meta name="robots" content="noindex">` is left out. Use that for pages published unlisted on purpose.
- `all/` is gitignored. Preview locally: `python3 bin/build-all-pages.py --root . --out all/index.html --name "MCC Docs" --skip-noindex`
- If the script fails, the deploy fails.

### Tag types

- `<span class="tag series">Series</span>` — Part of a multi-doc series
- `<span class="tag standalone">Research</span>` — Independent research or reference

Do not use a "New" tag — freshness is derived from the `data-updated` attribute on topic sections in index.html.

### Style rules

- Dark theme only (CSS variables in style.css)
- No inline styles except minor layout adjustments
- No JavaScript unless essential for the doc's purpose (e.g., interactive demos)
- Self-contained — each doc must work when opened directly, no build tooling
- No project-specific secrets, API keys, or internal infrastructure details

### Content guidelines

- Focus on design decisions, patterns, and explorations — not implementation details tied to a specific codebase
- Include diagrams (ASCII or embedded SVG) where they clarify flow
- Attribute quotes and decisions to their source
- Docs should be useful to someone who has never seen the codebase

## Validation

```bash
# Check all HTML files parse correctly
for f in $(find . -name '*.html' -not -path './.git/*'); do python3 -c "from html.parser import HTMLParser; HTMLParser().feed(open('$f').read())" 2>&1 && echo "OK: $f" || echo "FAIL: $f"; done
```

## Deploy

Push to `main`. `.github/workflows/deploy.yml` generates `all/index.html` and publishes the repo root to GitHub Pages.
