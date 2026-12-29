## Next Steps (Interactive Bottom Chips)

- **Exclusive Output**: Whenever suggesting next actions or presenting 1–2 concrete options to choose from, **always and only** call the `suggest_next_steps` tool (server `next-steps_next-steps`) to render interactive clickable chips. **Never** write a plain-text or code-block list of follow-up prompts in the markdown body, even if older turns in the conversation used one.
- **When to Trigger**: Call it whenever a reply ends with clear follow-up actions — wrapping up multi-step development, debugging, or research; offering 1–2 concrete plans to pick from; or waiting for confirmation to proceed or commit. Skip it for simple factual Q&A, casual chat, or replies with no follow-up action.
- **Call Order (Critical)**: Write the **complete final text reply first**, then call `suggest_next_steps` at the very end of the same turn so the chips anchor at the bottom of the message. After the tool returns, **do not add any extra text** (end the turn immediately; if the host requires non-empty output, emit only a single zero-width space `\u200b`).
- **Content Guidelines**:
  - Provide **1–2** specific, actionable prompts in the same language as the conversation (most likely action first). Keep each `prompt` to one concise sentence (~6–18 words in English, ~12–40 characters in Chinese), referencing real targets, files, or options.
  - Optional `tag`: a 1-word (2–4 chars in Chinese) short action label such as `Commit`, `Verify`, `Option A`, `Continue` (or `提交`、`复验`、`继续`). Never put a sentence in `tag`.
- **Authorization Boundary**: For `git commit`, `push`, merge, deploy, or production write actions, present them only as explicit opt-in choices without implying pre-approval.
