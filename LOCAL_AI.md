# Local AI (Nemotron) for simple tasks — instructions for any agent

The user runs a free local model on the home AI server: **Nemotron 3.5 Lightning 30B-A3B** (llama.cpp,
context 65 536 tokens, ~45–50 tokens/s). Use it to save paid tokens on easy work. You stay responsible for the
result: always check what it returns before using it.

## How to call it

```bash
L=/home/yura/Desktop/v100/scripts/local_ai.py
python3 $L "задача"                       # fast mode (no reasoning): ~1–2 s for short answers
python3 $L --think "задача"               # with reasoning: 15–60 s, better for code/logic
python3 $L -f path/file.txt "задача"      # attach files (repeat -f); stdin is attached too
git diff --staged | python3 $L "Напиши короткий commit message на английском"
python3 $L --system "Отвечай только JSON без markdown" "Извлеки поля ... из: ..."
```

- stdout = the answer only; stderr = `[local_ai] time, tokens, finish=...`. `finish=length` means the answer was
  cut — raise `--max-tokens` (default 1500, 6000 with `--think`).
- Exit code 2 = model unreachable. The tunnel on `127.0.0.1:8080` is kept up by the user service `llm-tunnel`
  (`systemctl --user status llm-tunnel`). Do not start your own tunnels; if it is down, do the task yourself and
  mention it.
- Raw API (OpenAI-compatible): `POST http://127.0.0.1:8080/v1/chat/completions`, model `nemotron`. Fast mode =
  `"chat_template_kwargs": {"enable_thinking": false}`; without it the model reasons up to 2048 tokens first.

## Good tasks (fast mode unless noted)

- Translate / rephrase / shorten text; Russian and English both work.
- Summarize or extract from ONE file or log: unique errors, list of TODOs, fields -> JSON (`--system` with the format).
- Draft commit messages, docstrings, comments, README snippets from a diff or a file.
- Small standalone code: one function, a regex, a shell one-liner, a unit-test skeleton — use `--think`.
- Classify / tag / sort a list of lines; generate test data; rename suggestions.

## Do NOT give it

- Anything needing knowledge of the whole repository, several files' interplay, or your conversation — it sees only
  what you pass in the prompt.
- Debugging, architecture, security review, final decisions, anything destructive or hard to verify.
- Huge inputs: keep prompts well under ~40 000 tokens (≈ 120 KB text); reading costs ~1 s per 1 000 tokens.

## Rules

1. Verify the output: run the code / tests, compare extracted data with the source, re-read translations.
   If it is wrong after one retry (rephrase, add an example, or use `--think`), do the task yourself.
2. One request at a time — the server is shared with the user's other sessions; parallel requests slow everyone down.
3. Prefer fast mode; use `--think` only for code or multi-step logic.
4. Tell the user briefly when part of the work was done by the local model.
