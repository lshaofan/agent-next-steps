#!/usr/bin/env python3
"""Build ui/src/main.ts into a single self-contained ui/app.html for both MCP Apps."""

import shutil
import subprocess
import sys
from pathlib import Path

UI_DIR = Path(__file__).resolve().parent
SRC_DIR = UI_DIR / "src"
OUT_HTML = UI_DIR / "app.html"
OUT_JS = SRC_DIR / "bundle.js"

HTML_TEMPLATE = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Next Steps</title>
  <style>
    :root {
      color-scheme: light dark;
      --ns-bg: var(--color-background-secondary, rgba(15, 23, 42, 0.035));
      --ns-bg-hover: var(--color-background-tertiary, rgba(37, 99, 235, 0.075));
      --ns-border: var(--color-border-primary, rgba(15, 23, 42, 0.12));
      --ns-border-hover: var(--color-ring-primary, rgba(37, 99, 235, 0.42));
      --ns-text: var(--color-text-primary, #1e293b);
      --ns-muted: var(--color-text-secondary, #64748b);
      --ns-accent: var(--color-text-info, #2563eb);
      --ns-accent-bg: var(--color-background-info, rgba(37, 99, 235, 0.10));
      --ns-success: var(--color-text-success, #15803d);
      --ns-danger: var(--color-text-danger, #dc2626);
      --ns-font: var(--font-sans, -apple-system, BlinkMacSystemFont, "SF Pro Text", "PingFang SC", "Helvetica Neue", sans-serif);
    }

    html[data-theme="dark"] {
      --ns-bg: var(--color-background-secondary, rgba(255, 255, 255, 0.055));
      --ns-bg-hover: var(--color-background-tertiary, rgba(96, 165, 250, 0.13));
      --ns-border: var(--color-border-primary, rgba(255, 255, 255, 0.12));
      --ns-border-hover: var(--color-ring-primary, rgba(96, 165, 250, 0.48));
      --ns-text: var(--color-text-primary, #e2e8f0);
      --ns-muted: var(--color-text-secondary, #94a3b8);
      --ns-accent: var(--color-text-info, #60a5fa);
      --ns-accent-bg: var(--color-background-info, rgba(96, 165, 250, 0.15));
      --ns-success: var(--color-text-success, #4ade80);
      --ns-danger: var(--color-text-danger, #f87171);
    }

    * {
      box-sizing: border-box;
      margin: 0;
      padding: 0;
    }

    html, body {
      background: transparent;
      color: var(--ns-text);
      font-family: var(--ns-font);
      -webkit-font-smoothing: antialiased;
      overflow: hidden;
    }

    #app {
      padding: 1px;
    }

    #app:empty {
      padding: 0;
    }

    .text-fallback {
      padding-inline-start: 1.6em;
      font-size: 13px;
      line-height: 1.5;
      overflow-wrap: anywhere;
    }

    .chip-list {
      display: flex;
      flex-direction: column;
      gap: 4px;
      transition: opacity 140ms ease, transform 140ms ease;
    }

    .chip-list.dismissing {
      opacity: 0;
      transform: translateY(-2px);
      pointer-events: none;
    }

    .chip-row {
      display: flex;
      align-items: stretch;
      border-radius: 7px;
      border: 1px solid var(--ns-border);
      background: var(--ns-bg);
      transition: background-color 140ms ease, border-color 140ms ease, box-shadow 140ms ease;
      overflow: hidden;
    }

    .chip-row:hover {
      background: var(--ns-bg-hover);
      border-color: var(--ns-border-hover);
    }

    .chip-row.is-busy {
      opacity: 0.65;
    }

    .chip-main {
      flex: 1 1 auto;
      min-width: 0;
      display: flex;
      align-items: center;
      gap: 6px;
      padding: 5px 8px 5px 9px;
      border: none;
      background: transparent;
      color: var(--ns-text);
      font: inherit;
      font-size: 12.5px;
      line-height: 1.35;
      text-align: left;
      cursor: pointer;
      outline: none;
    }

    .chip-main:focus-visible {
      box-shadow: inset 0 0 0 1.5px var(--ns-accent);
      border-radius: 6px 0 0 6px;
    }

    .chip-main:disabled {
      cursor: default;
    }

    .chip-icon {
      flex: 0 0 auto;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      width: 14px;
      height: 14px;
      color: var(--ns-muted);
      transition: color 140ms ease, transform 140ms ease;
    }

    .chip-row:hover .chip-icon {
      color: var(--ns-accent);
      transform: translate(1px, -1px);
    }

    .icon-arrow, .icon-check, .icon-copy {
      width: 13px;
      height: 13px;
      display: block;
    }

    .chip-tag {
      flex: 0 0 auto;
      padding: 0 5px;
      border-radius: 4px;
      background: var(--ns-accent-bg);
      color: var(--ns-accent);
      font-size: 10.5px;
      font-weight: 500;
      line-height: 1.45;
      letter-spacing: 0.01em;
    }

    .chip-text {
      flex: 1 1 auto;
      min-width: 0;
      word-break: break-word;
    }

    .chip-status {
      flex: 0 0 auto;
      font-size: 11px;
      color: var(--ns-muted);
      max-width: 40%;
      overflow-wrap: anywhere;
      margin-left: 4px;
    }

    .chip-status.status-error {
      color: var(--ns-danger);
    }

    .chip-copy {
      flex: 0 0 auto;
      width: 30px;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      border: none;
      border-left: 1px solid transparent;
      background: transparent;
      color: var(--ns-muted);
      cursor: pointer;
      outline: none;
      opacity: 0.55;
      transition: opacity 140ms ease, color 140ms ease, background-color 140ms ease, border-color 140ms ease;
    }

    .chip-row:hover .chip-copy,
    .chip-copy:focus-visible,
    .chip-copy.copied {
      opacity: 1;
      border-left-color: var(--ns-border);
    }

    .chip-copy:focus-visible {
      outline: 2px solid var(--ns-accent);
      outline-offset: -2px;
    }

    .chip-copy:hover {
      color: var(--ns-text);
      background: rgba(128, 128, 128, 0.10);
    }

    .chip-copy.copied {
      color: var(--ns-success);
    }
  </style>
</head>
<body>
  <div id="app"></div>
  <script>__INLINE_JS__</script>
</body>
</html>
"""


def bundle_js() -> None:
    bun = shutil.which("bun")
    if bun:
        subprocess.run(
            [
                bun,
                "build",
                str(SRC_DIR / "main.ts"),
                "--target=browser",
                "--format=iife",
                "--minify",
                f"--outfile={OUT_JS}",
            ],
            cwd=str(SRC_DIR),
            check=True,
        )
        return

    npx = shutil.which("npx")
    if npx:
        subprocess.run(
            [
                npx,
                "--yes",
                "esbuild",
                str(SRC_DIR / "main.ts"),
                "--bundle",
                "--platform=browser",
                "--format=iife",
                "--minify",
                f"--outfile={OUT_JS}",
            ],
            cwd=str(SRC_DIR),
            check=True,
        )
        return

    sys.exit("Error: neither 'bun' nor 'npx' found in PATH.")


def main() -> None:
    bundle_js()
    js_code = OUT_JS.read_text(encoding="utf-8").replace("</script>", "<\\/script>")
    OUT_HTML.write_text(HTML_TEMPLATE.replace("__INLINE_JS__", js_code), encoding="utf-8")
    codex_ui = UI_DIR.parents[1] / "codex" / "ui"
    if codex_ui.is_dir():
        shutil.copyfile(OUT_HTML, codex_ui / "app.html")
    OUT_JS.unlink(missing_ok=True)
    print(f"Built {OUT_HTML} ({OUT_HTML.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
