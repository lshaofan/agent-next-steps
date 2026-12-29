# Contributing to Agent Next Steps

Contributions are welcome — especially new harness adapters (e.g. **Claude Code**, **OpenCode**) and UI/UX refinements.

## Adding a New Harness

1. Create a self-contained directory under `harnesses/<harness-name>/`.
2. Follow the shared design principles:
   - **Zero extra API cost**: reuse the active conversation's model rather than calling a separate API.
   - **Interactive cards over plain text**: render 1–2 concise, actionable options (click to send or copy to tweak).
   - **Auto-dismissal**: dismiss or disable cards once clicked or superseded by a custom reply so older turns cannot be clicked accidentally.
   - **Minimal runtime dependencies**: prefer standard library runtimes and pre-built UI bundles so users can install in one command.
3. Add installation support in `install.sh`, end-to-end tests under `tests/test_<harness>.py`, and update both `README.md` and `README.zh-CN.md`.

## Local Development

Run the end-to-end test suite:

```bash
python3 tests/test_antigravity.py
python3 tests/test_codex.py
```

The Codex installation check needs a CLI with `codex plugin`. It uses a temporary `CODEX_HOME` and skips only this check when the CLI is missing. The other checks exercise the stdio server and hook directly. Verify the actual chat surface separately.

Both packages ship a self-contained copy of the same card UI. Rebuild both from the Antigravity source after editing `ui/src/main.ts` or styles in `ui/build.py`:

```bash
cd harnesses/antigravity/ui/src
bun install   # or: npm install
python3 ../build.py
```

## Pull Requests

- Keep changes focused and include test verification.
- Never commit local runtime state (`state.json`, `state.lock`) or machine-specific paths.
