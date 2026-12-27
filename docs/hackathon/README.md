# Hackathon context files

These files exist so the owner does **not** have to repeat the problem statement in every chat.

## Files

| File | Purpose |
|---|---|
| [`CONTEXT.md`](./CONTEXT.md) | Living source of truth: brief, contract, scoring, decisions, progress |
| [`../../AGENTS.md`](../../AGENTS.md) | Agent load / update protocol |

`.cursor/` is gitignored in this repo, so **do not** treat Cursor rules as the only copy of the brief. The tracked files above are what survive clone, public GitHub, and new chats.

## How agents must use this

1. At the start of **every** task in this repo, read `docs/hackathon/CONTEXT.md` before planning or coding.
2. Treat `CONTEXT.md` as current. Do not ask the owner to paste the brief again.
3. If chat and `CONTEXT.md` disagree, **chat wins for new facts**, then update `CONTEXT.md` in the same turn.
4. After the owner shares architecture choices, provider names, env flags, deploy URLs, or requirement changes, **write them into `CONTEXT.md`** (`Working decisions`, `Open questions`, `Build progress`, `Changelog`).
5. Keep required contract strings exact: `/v1/chat/completions`, `/api/eval/team`, `/api/eval/providers`, `X-Tomato-Chaos`, `"model": "auto"`.
6. When implementing, map work to M1–M8 first, then G1–G3, then bonus.
7. Never store secrets in these files. Use env placeholders only.

## How the owner should use this

Paste new details in chat as usual. The agent updates `CONTEXT.md`. You can also edit `CONTEXT.md` directly.

Suggested chat openers:

- "Update the hackathon context: we will use Groq and OpenAI."
- "Mark M1 done and note the gateway lives in `apps/gateway`."
- "The eval flag is `TOMATO_EVAL_HOOKS=1`."
