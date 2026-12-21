#!/usr/bin/env python3
"""Build the static Pasteroll site from reviewed source fragments."""
from pathlib import Path
import hashlib
import html
import json
import re

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "site"

PAGES = {
    "home": {
        "output": "index.html",
        "title": "Pasteroll — Local clipboard history for Windows and Linux",
        "description": "Find and paste anything from your clipboard history on Windows and Linux. Encrypted locally, with search, image OCR, multi-paste, and a built-in image editor.",
        "path": "/",
        "nav": "home",
    },
    "features": {
        "output": "features/index.html",
        "title": "Features — Pasteroll",
        "description": "Carousel search, local image OCR, favorite tiles and rolls, multi-paste with saved batches, 68 MP local image editor, No Bloat mode, and read-only MCP agent sharing.",
        "path": "/features/",
        "nav": "features",
    },
    "agents": {
        "output": "agents/index.html",
        "title": "Agent Setup & MCP — Pasteroll",
        "description": "Connect Claude Code, Codex, OpenCode, or ChatGPT desktop to Pasteroll's local read-only MCP server over stdio. Safe first-run checklist, tool reference, privacy boundary, and troubleshooting.",
        "path": "/agents/",
        "nav": "agents",
    },
    "download": {
        "output": "download/index.html",
        "title": "Download & Checksums — Pasteroll",
        "description": "Download Pasteroll for Windows 10/11 (Setup EXE or Portable ZIP), Linux X11 (.tar.gz or .deb), or GNOME 46 Wayland, with inline SHA-256 checksums.",
        "path": "/download/",
        "nav": "download",
    },
    "guide": {
        "output": "guide/index.html",
        "title": "User Guide & Shortcuts — Pasteroll",
        "description": "Install Pasteroll on Windows or Linux, filter keyboard and mouse shortcuts, configure rolls and multi-paste modes, connect MCP coding agents, and troubleshoot.",
        "path": "/guide/",
        "nav": "guide",
    },
    "privacy": {
        "output": "privacy/index.html",
        "title": "Privacy & Security Architecture — Pasteroll",
        "description": "Per-clip XChaCha20-Poly1305 encryption, DPAPI and 0600 key wrapping, threat model boundaries, on-disk file map, signed Windows updates, and opt-in MCP sharing.",
        "path": "/privacy/",
        "nav": "privacy",
    },
    "changelog": {
        "output": "changelog/index.html",
        "title": "Changelog — Pasteroll",
        "description": "Pasteroll beta release notes for Windows and Linux, newest first, with platform filters, search, and GitHub release links.",
        "path": "/changelog/",
        "nav": "changelog",
    },
}

NAV = [
    ("features", "/features/", "Features"),
    ("agents", "/agents/", "Agents"),
    ("guide", "/guide/", "Guide"),
    ("privacy", "/privacy/", "Privacy"),
    ("changelog", "/changelog/", "Changelog"),
]

GITHUB = "https://github.com/qpd-v/pasteroll"


def load(name):
    return json.loads((SRC / name).read_text(encoding="utf-8"))


def find_existing(rel_path):
    local = ROOT / rel_path
    return local if local.exists() else None


def format_mb(num_bytes):
    if not num_bytes:
        return "—"
    return f"{num_bytes / (1024 * 1024):.2f} MiB"


def extract_version(filename, default_ver):
    m = re.search(r"(\d+\.\d+\.\d+(?:-[A-Za-z0-9.]+)?)", filename)
    if m:
        v = m.group(1)
        # strip trailing architecture parts like -windows or -linux if matched by hyphen
        for suffix in ("-windows", "-linux"):
            if suffix in v:
                v = v.split(suffix, 1)[0]
        return v
    return default_ver


def load_checksums():
    sums_path = find_existing("assets/SHA256SUMS")
    entries = []
    by_name = {}
    if sums_path and sums_path.is_file():
        for line in sums_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            parts = line.split(None, 1)
            if len(parts) == 2:
                sha, fname = parts[0].strip(), parts[1].strip()
                bin_path = find_existing(f"downloads/{fname}")
                size_bytes = bin_path.stat().st_size if bin_path and bin_path.is_file() else 0
                info = {
                    "name": fname,
                    "sha256": sha,
                    "short": sha[:12] + "…" + sha[-8:],
                    "size": format_mb(size_bytes),
                    "bytes": f"{size_bytes:,}" if size_bytes else "—",
                }
                entries.append(info)
                by_name[fname] = info
    return entries, by_name


def validate_release(data):
    required = {"version", "release_url", "checksums_url", "download_base", "assets"}
    missing = required - data.keys()
    if missing:
        raise ValueError(f"release.json is missing: {', '.join(sorted(missing))}")
    assets = data["assets"]
    expected = {"windows_setup", "windows_portable", "linux_archive", "linux_deb", "gnome_archive", "gnome_deb"}
    if set(assets) != expected or not all(isinstance(v, str) and v for v in assets.values()):
        raise ValueError("release.json must name the six user-facing downloads")
    if not all(name.startswith("pasteroll") for name in assets.values()):
        raise ValueError("release asset names look incomplete")


def nav_html(current):
    links = []
    for key, href, label in NAV:
        active = ' aria-current="page"' if key == current else ""
        links.append(f'<a class="nav-link" href="{href}"{active}>{label}</a>')
    return "".join(links)


def header(current, release):
    dl_active = ' aria-current="page"' if current == "download" else ""
    ver = html.escape(release["version"])
    return f'''<header class="site-header">
  <div class="shell header-inner">
    <div class="brand-cluster">
      <a class="brand" href="/" aria-label="Pasteroll home">
        <img src="/assets/favicon-64.png" width="30" height="30" alt="">
        <span>pasteroll</span>
      </a>
      <a class="ver-pill" href="/changelog/" title="Latest beta release">{ver}</a>
    </div>
    <button class="menu-button" type="button" aria-expanded="false" aria-controls="site-menu">
      <span class="menu-icon" aria-hidden="true"></span><span>Menu</span>
    </button>
    <nav class="site-nav" id="site-menu" aria-label="Main navigation">
      <div class="nav-links">{nav_html(current)}</div>
      <div class="nav-actions">
        <a class="nav-github" href="{GITHUB}" rel="noopener">GitHub <span aria-hidden="true">↗</span></a>
        <a class="nav-download" href="/download/"{dl_active}>Download</a>
      </div>
    </nav>
  </div>
</header>'''


def footer(release):
    ver = html.escape(release["version"])
    pub = html.escape(release.get("published", ""))
    pub_str = f" · Published {pub}" if pub else ""
    return f'''<footer class="site-footer">
  <div class="shell footer-grid">
    <div class="footer-brand">
      <a class="brand" href="/" aria-label="Pasteroll home">
        <img src="/assets/favicon-64.png" width="28" height="28" alt="">
        <span>pasteroll</span>
      </a>
      <p>Local, encrypted clipboard history for Windows 10/11 and Linux. Single native Rust executable.</p>
      <p class="footer-tech">Release key ECDSA P-256: <code>4c78c3487cccaa16</code></p>
    </div>
    <div class="footer-links">
      <div>
        <h2>Product</h2>
        <a href="/features/">Features &amp; workflows</a>
        <a href="/download/">Downloads &amp; SHA-256</a>
        <a href="/guide/">Install &amp; shortcut guide</a>
        <a href="/agents/">Agents &amp; MCP setup</a>
      </div>
      <div>
        <h2>Project</h2>
        <a href="/changelog/">Release changelog</a>
        <a href="{GITHUB}" rel="noopener">GitHub repository ↗</a>
        <a href="{GITHUB}/issues" rel="noopener">Report an issue ↗</a>
        <a href="{GITHUB}/blob/main/RELEASING.md" rel="noopener">Build &amp; release docs ↗</a>
      </div>
      <div>
        <h2>Trust &amp; Legal</h2>
        <a href="/privacy/">Privacy &amp; disk layout</a>
        <a href="/privacy/#threat-model">Threat model</a>
        <a href="{GITHUB}/blob/main/SECURITY.md" rel="noopener">SECURITY.md ↗</a>
        <a href="{GITHUB}/blob/main/LICENSE-MIT" rel="noopener">MIT / Apache-2.0</a>
      </div>
    </div>
    <div class="footer-bottom">
      <p>Pasteroll <code>{ver}</code>{pub_str} · Dual-licensed under MIT or Apache-2.0</p>
      <p>Zero telemetry · Zero external requests on this site (<code>default-src 'none'</code>)</p>
    </div>
  </div>
</footer>
<div class="lightbox" id="media-lightbox" hidden role="dialog" aria-modal="true" aria-labelledby="lightbox-caption">
  <div class="lightbox-backdrop" data-lightbox-close></div>
  <div class="lightbox-panel">
    <div class="lightbox-bar">
      <p class="lightbox-title" id="lightbox-caption">Preview</p>
      <button class="lightbox-close" type="button" data-lightbox-close aria-label="Close preview">Esc · Close</button>
    </div>
    <div class="lightbox-stage" id="lightbox-stage"></div>
  </div>
</div>'''


def software_application_ld(release):
    data = {
        "@context": "https://schema.org",
        "@type": "SoftwareApplication",
        "name": "Pasteroll",
        "applicationCategory": "UtilitiesApplication",
        "operatingSystem": "Windows 10, Windows 11, Linux",
        "softwareVersion": release["version"],
        "url": "https://pasteroll.com/",
        "downloadUrl": "https://pasteroll.com/download/",
        "softwareHelp": "https://pasteroll.com/agents/",
        "license": "https://opensource.org/license/mit",
        "isAccessibleForFree": True,
        "description": "Local encrypted clipboard history for Windows and Linux, with search, image OCR, multi-paste, a built-in image editor, and an optional read-only local MCP server over stdio.",
    }
    return '<script type="application/ld+json">\n' + json.dumps(data, indent=2) + '\n</script>\n'


def asset_ver(rel_path):
    p = ROOT / rel_path
    if not p.is_file():
        return "1"
    return hashlib.sha256(p.read_bytes()).hexdigest()[:8]


def layout(meta, body, release, css_v, js_v):
    canonical = "https://pasteroll.com" + meta["path"]
    robots = '<meta name="robots" content="noindex">\n' if meta.get("robots") else ""
    ld_json = software_application_ld(release) if meta["path"] == "/" else ""
    return f'''<!doctype html>
<html lang="en" class="no-js" data-theme="dark">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(meta["title"])}</title>
<meta name="description" content="{html.escape(meta["description"])}">
{robots}<meta name="theme-color" content="#1f1713">
<link rel="canonical" href="{canonical}">
<link rel="icon" type="image/png" sizes="32x32" href="/assets/favicon-32.png">
<link rel="icon" type="image/png" sizes="64x64" href="/assets/favicon-64.png">
<link rel="apple-touch-icon" href="/assets/apple-touch-icon.png">
<meta property="og:type" content="website">
<meta property="og:site_name" content="Pasteroll">
<meta property="og:title" content="{html.escape(meta["title"])}">
<meta property="og:description" content="{html.escape(meta["description"])}">
<meta property="og:url" content="{canonical}">
<meta property="og:image" content="https://pasteroll.com/assets/og.png">
<meta name="twitter:card" content="summary_large_image">
<link rel="stylesheet" href="/styles.css?v={css_v}">
{ld_json}</head>
<body>
<a class="skip" href="#main">Skip to content</a>
{header(meta["nav"], release)}
<main id="main">{body}</main>
{footer(release)}
<script src="/script.js?v={js_v}" defer></script>
</body>
</html>
'''


def build_checksums_rows(entries):
    rows = []
    for item in entries:
        name_e = html.escape(item["name"])
        sha_e = html.escape(item["sha256"])
        size_e = html.escape(item["size"])
        rows.append(
            f'<tr>'
            f'<td class="mono-cell">{name_e}</td>'
            f'<td class="size-cell">{size_e}</td>'
            f'<td class="hash-cell"><code>{sha_e}</code></td>'
            f'<td class="act-cell"><button class="copy-inline" type="button" data-copy="{sha_e}">Copy hash</button></td>'
            f'</tr>'
        )
    return "\n".join(rows)


def tokens(release, entries, by_name):
    data = {
        "version": release["version"],
        "published": release.get("published", ""),
        "release_url": release["release_url"],
        "checksums_url": release["checksums_url"],
        "linux_archive_dir": release["assets"]["linux_archive"].removesuffix(".tar.gz"),
    }
    for key, name in release["assets"].items():
        data[key] = release["download_base"] + name
        data[key + "_name"] = name
        data[key + "_ver"] = extract_version(name, release["version"])
        meta = by_name.get(name, {})
        data[key + "_sha256"] = meta.get("sha256", "")
        data[key + "_sha_short"] = meta.get("short", "see SHA256SUMS")
        data[key + "_size"] = meta.get("size", "")
    return data


def build_agent_setup_tabs(prefix):
    safe_cli = "\n".join([
        "# Windows beta.28+: enabling alone shares 0 clips.",
        "# Share chosen clips via Ctrl+Shift+A (Share with agent...) in the carousel.",
        "pasteroll brain on",
        "pasteroll brain status",
        "pasteroll mcp-config",
        "",
        "# Linux beta.26 only (still preselects Main): remove Main before enabling:",
        "# pasteroll brain off && pasteroll brain remove Main && pasteroll brain add Work && pasteroll brain on",
    ])
    claude_cmd = "claude mcp add pasteroll -- pasteroll mcp"
    codex_toml = '[mcp_servers.pasteroll]\ncommand = "pasteroll"\nargs = ["mcp"]'
    opencode_json = '{\n  "mcp": {\n    "pasteroll": {\n      "type": "local",\n      "command": ["pasteroll", "mcp"]\n    }\n  }\n}'
    chatgpt_steps = "\n".join([
        "# ChatGPT desktop -> Settings -> MCP servers -> Add server -> Type: STDIO",
        "Name:    pasteroll",
        "Command: pasteroll.exe   (paste full path from `pasteroll mcp-config`)",
        "Args:    mcp             (add `--db <path>` for Portable or custom profiles)",
    ])
    return f'''<div class="code-tabs" data-tab-group>
      <div class="code-tablist" role="tablist" aria-label="MCP client setup">
        <button class="code-tab" role="tab" type="button" id="{prefix}tab-cli" aria-selected="true" aria-controls="{prefix}pane-cli">Enable &amp; Share</button>
        <button class="code-tab" role="tab" type="button" id="{prefix}tab-codex" aria-selected="false" aria-controls="{prefix}pane-codex" tabindex="-1">Codex</button>
        <button class="code-tab" role="tab" type="button" id="{prefix}tab-claude" aria-selected="false" aria-controls="{prefix}pane-claude" tabindex="-1">Claude Code</button>
        <button class="code-tab" role="tab" type="button" id="{prefix}tab-opencode" aria-selected="false" aria-controls="{prefix}pane-opencode" tabindex="-1">OpenCode</button>
        <button class="code-tab" role="tab" type="button" id="{prefix}tab-chatgpt" aria-selected="false" aria-controls="{prefix}pane-chatgpt" tabindex="-1">ChatGPT</button>
      </div>

      <div class="code-tabpanel" role="tabpanel" id="{prefix}pane-cli" aria-labelledby="{prefix}tab-cli">
        <div class="code-panel-head">
          <span>Windows beta.28 (zero-default temporary handoffs) &amp; Linux beta.26 note</span>
          <button class="copy-inline" type="button" data-copy="{html.escape(safe_cli, quote=True)}">Copy</button>
        </div>
        <pre><code># Windows beta.28+: empty default allowlist — enabling shares 0 clips.
# Select clips in the carousel and press Ctrl+Shift+A (Share with agent...).
pasteroll brain on            # or enable in Tray -&gt; Settings -&gt; Agent access
pasteroll brain status        # verify 0 rolls shared / active handoff state
pasteroll mcp-config          # print exact client entries with full path

# Linux beta.26 (preselects Main): remove Main before enabling:
# pasteroll brain off &amp;&amp; pasteroll brain remove Main &amp;&amp; pasteroll brain add Work &amp;&amp; pasteroll brain on</code></pre>
      </div>

      <div class="code-tabpanel" role="tabpanel" id="{prefix}pane-codex" aria-labelledby="{prefix}tab-codex" hidden>
        <div class="code-panel-head">
          <span>~/.codex/config.toml (stdio)</span>
          <button class="copy-inline" type="button" data-copy="{html.escape(codex_toml, quote=True)}">Copy</button>
        </div>
        <pre><code>[mcp_servers.pasteroll]
command = "pasteroll"   # replace with full path from `pasteroll mcp-config`
args = ["mcp"]          # append ["--db", "&lt;path&gt;"] for Portable/custom DB</code></pre>
      </div>

      <div class="code-tabpanel" role="tabpanel" id="{prefix}pane-claude" aria-labelledby="{prefix}tab-claude" hidden>
        <div class="code-panel-head">
          <span>Claude Code CLI registration (stdio)</span>
          <button class="copy-inline" type="button" data-copy="{html.escape(claude_cmd, quote=True)}">Copy</button>
        </div>
        <pre><code># Run `pasteroll mcp-config` for the exact quoted installed path:
claude mcp add pasteroll -- pasteroll mcp</code></pre>
      </div>

      <div class="code-tabpanel" role="tabpanel" id="{prefix}pane-opencode" aria-labelledby="{prefix}tab-opencode" hidden>
        <div class="code-panel-head">
          <span>opencode.json (local stdio)</span>
          <button class="copy-inline" type="button" data-copy="{html.escape(opencode_json, quote=True)}">Copy</button>
        </div>
        <pre><code>{{
  "mcp": {{
    "pasteroll": {{
      "type": "local",
      "command": ["pasteroll", "mcp"]
    }}
  }}
}}</code></pre>
      </div>

      <div class="code-tabpanel" role="tabpanel" id="{prefix}pane-chatgpt" aria-labelledby="{prefix}tab-chatgpt" hidden>
        <div class="code-panel-head">
          <span>ChatGPT desktop (Settings → MCP servers → STDIO)</span>
          <button class="copy-inline" type="button" data-copy="{html.escape(chatgpt_steps, quote=True)}">Copy</button>
        </div>
        <pre><code># ChatGPT desktop -&gt; Settings -&gt; MCP servers -&gt; Add server -&gt; Type: STDIO
Name:    pasteroll
Command: pasteroll.exe   (use full path from `pasteroll mcp-config`)
Args:    mcp             (or `mcp --db "&lt;path&gt;"` for Portable/custom DB)
# Also shares ~/.codex/config.toml on supported builds.</code></pre>
      </div>
    </div>'''


def render_fragment(name, release, entries, by_name):
    text = (SRC / "pages" / f"{name}.html").read_text(encoding="utf-8")
    for key, value in tokens(release, entries, by_name).items():
        text = text.replace("{{" + key + "}}", html.escape(value, quote=True))
    text = text.replace("{{RAW_CHECKSUMS_ROWS}}", build_checksums_rows(entries))
    text = text.replace("{{RAW_AGENT_SETUP_TABS_HOME}}", build_agent_setup_tabs("m"))
    text = text.replace("{{RAW_AGENT_SETUP_TABS_AGENTS}}", build_agent_setup_tabs("a"))
    return text


def changelog_body(releases):
    items = []
    for index, rel in enumerate(releases):
        plats = [p.strip() for p in rel["platforms"].split("and") if p.strip()]
        plat_attr = " ".join(p.lower() for p in plats)
        tags = "".join(
            f'<span class="tag {"stable" if "windows" in p.lower() else ""}">{html.escape(p)}</span>'
            for p in plats
        )
        bullets = "".join(f"<li>{html.escape(x)}</li>" for x in rel["summary"])
        featured = " featured" if index == 0 else ""
        latest_badge = '<span class="tag accent-tag">Latest</span>' if index == 0 else ""
        ver_e = html.escape(rel["version"])
        date_e = html.escape(rel["date"])
        url_e = html.escape(rel["url"])
        items.append(f'''<article class="release-card{featured}" data-release-item data-platforms="{html.escape(plat_attr)}">
  <div class="release-meta">
    <p class="release-date">{date_e}</p>
    <div class="tags">{latest_badge}{tags}</div>
  </div>
  <div class="release-main">
    <div class="release-title-row">
      <h2><code>{ver_e}</code></h2>
      <a class="text-link" href="{url_e}" rel="noopener" aria-label="Open Pasteroll {ver_e} on GitHub">GitHub release &amp; assets <span aria-hidden="true">↗</span></a>
    </div>
    <ul class="release-notes">{bullets}</ul>
  </div>
</article>''')

    count = len(releases)
    return f'''<section class="page-hero compact">
  <div class="shell">
    <p class="eyebrow">Release History · {count} Beta Builds</p>
    <h1>Changelog</h1>
    <p class="lede">Reviewed beta releases for Windows and Linux, newest first. Filter by platform or search for a capability, shortcut, or fix.</p>
    <div class="filter-bar" role="region" aria-label="Filter releases">
      <div class="filter-pills" role="group" aria-label="Platform filter">
        <button class="pill is-active" type="button" data-rel-plat="all">All ({count})</button>
        <button class="pill" type="button" data-rel-plat="windows">Windows</button>
        <button class="pill" type="button" data-rel-plat="linux">Linux</button>
      </div>
      <label class="search-field">
        <span class="sr-only">Filter release notes</span>
        <input type="search" placeholder="Search releases (e.g. OCR, MCP, batch, 68 megapixels)…" data-rel-search autocomplete="off">
      </label>
    </div>
  </div>
</section>
<section class="section">
  <div class="shell">
    <div class="release-feed" data-rel-list>{''.join(items)}</div>
    <p class="empty-state" data-rel-empty hidden>No releases match that filter. Clear the search box to show all {count} releases.</p>
  </div>
</section>'''


def llms_txt():
    return """# Pasteroll
> Local clipboard history for Windows and Linux with an optional read-only MCP server.
- [Agent setup and permissions](https://pasteroll.com/agents/)
- [Downloads and verification](https://pasteroll.com/download/)
- [Clipboard and screenshot workflows](https://pasteroll.com/features/)
- [Guide](https://pasteroll.com/guide/)
- [Privacy](https://pasteroll.com/privacy/)
- [Release notes](https://pasteroll.com/changelog/)
- [Source](https://github.com/qpd-v/pasteroll)
The local server runs with pasteroll mcp over stdio. A connected client may send shared content to its model provider.
"""


def sitemap():
    urls = "".join(f"  <url><loc>https://pasteroll.com{meta['path']}</loc></url>\n" for meta in PAGES.values())
    return f'''<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
{urls}</urlset>
'''


def main():
    release = load("release.json")
    validate_release(release)
    releases = load("releases.json")
    entries, by_name = load_checksums()
    css_v = asset_ver("styles.css")
    js_v = asset_ver("script.js")
    for key, meta in PAGES.items():
        if key == "changelog":
            body = changelog_body(releases)
        else:
            body = render_fragment(key, release, entries, by_name)
        out = ROOT / meta["output"]
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(layout(meta, body, release, css_v, js_v), encoding="utf-8", newline="\n")
    (ROOT / "404.html").write_text(layout({
        "title": "Page not found — Pasteroll",
        "description": "There is no page at this address.",
        "path": "/404.html",
        "nav": "",
        "robots": True,
    }, '''<section class="shell lost">
  <img src="/assets/favicon-64.png" width="56" height="56" alt="">
  <p class="eyebrow">HTTP 404</p>
  <h1>There is no page at this address</h1>
  <p class="lede">The link may be outdated or mistyped. Use the navigation above or jump straight to downloads or the user guide.</p>
  <div class="actions">
    <a class="button primary" href="/">Home page</a>
    <a class="button" href="/download/">Downloads</a>
    <a class="button" href="/agents/">Agents &amp; MCP</a>
    <a class="button quiet" href="/guide/">User guide</a>
  </div>
</section>''', release, css_v, js_v), encoding="utf-8", newline="\n")
    (ROOT / "sitemap.xml").write_text(sitemap(), encoding="utf-8", newline="\n")
    (ROOT / "llms.txt").write_text(llms_txt(), encoding="utf-8", newline="\n")
    print(f"built {len(PAGES) + 1} pages + llms.txt + sitemap.xml for {release['version']} ({len(entries)} checksum entries)")


if __name__ == "__main__":
    main()
