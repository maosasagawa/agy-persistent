# agy-persistent

English | [中文](README.zh-CN.md) | [日本語](README.ja.md) | [한국어](README.ko.md) | [Español](README.es.md)

Lightweight, opt-in **Persistent Mode** Stop Hook for **Google Antigravity (`agy`)**.

It prevents the agent from stopping early until a real verification command passes—with a continuation cap, an anti-thrashing lock, and an explicit **no-exaggeration honesty rule**. Zero external dependencies (Python stdlib only).

> **vs `/goal`:** `/goal` mainly re-prompts the agent with the same goal to keep it from quitting early. `agy-persistent` verifies real gates, raises the completeness bar, and pushes for follow-up refinement after the first pass—within a fixed retry/time budget and without exaggerating results.
>
> Unlike Codex's built-in Persistent Mode (extended single-turn inner loop), this uses Antigravity's official `Stop` lifecycle hook (`decision: "continue"` / `"stop"`).

## Quick Start

Install the skill and tell `agy` what to do—no manual script commands needed:

```bash
mkdir -p ~/.gemini/config/skills/agy-persistent
cp skills/agy-persistent/SKILL.md ~/.gemini/config/skills/agy-persistent/SKILL.md
```

Then just ask `agy`:
- *"Enable persistent mode for this repo with lint + tests, 1 hour budget, and strict honesty."*
- *"Check persistent mode status."*
- *"Turn off persistent mode."*

`agy` installs `.agents/hooks.json`, configures `.agents/PERSISTENT_MODE.json`, and manages the lifecycle automatically.

<details>
<summary>Manual Hook Setup & CLI Reference</summary>

```bash
mkdir -p .agents/hooks
cp hooks.json .agents/hooks.json
cp hooks/persistent_stop_guard.py .agents/hooks/persistent_stop_guard.py
chmod +x .agents/hooks/persistent_stop_guard.py

python3 .agents/hooks/persistent_stop_guard.py --on "pytest -q" --max 10 --max-duration 3600
python3 .agents/hooks/persistent_stop_guard.py --status
python3 .agents/hooks/persistent_stop_guard.py --off
```

</details>

## Configuration (`.agents/PERSISTENT_MODE.json`)

| Key | Default | Description |
| --- | --- | --- |
| `enabled` | `true` | Turn the guard on/off without deleting the file |
| `verify_cmd` | `""` | Single shell command that must exit `0` before stopping |
| `verify_cmds` | `[]` | Multi-gate list (e.g. lint + tests + build); all must exit `0` |
| `goal` | `""` | Optional reminder injected on continuation |
| `lang` | `"en"` | Feedback language (`"en"`, `"zh"`, `"ja"`, `"ko"`, or `"es"`) |
| `max_continuations` | `10` | Hard cap checked against Antigravity's `executionNum` |
| `max_same_failures` | `2` | Stops after N identical consecutive failure outputs |
| `max_duration_sec` | `0` | Wall-clock time budget in seconds (`0` = no limit); reported on every retry |
| `verify_timeout_sec` | `120` | Timeout per verification run |
| `require_no_exaggeration` | `true` | Injects strict acceptance & honesty rules (edge cases, real outputs, remaining gaps) |

## How It Works

1. Antigravity triggers the `Stop` hook when the agent finishes a turn.
2. If `.agents/PERSISTENT_MODE.json` is missing or `terminationReason` is `USER_CANCELED`, `MAX_TOKEN_BUDGET_EXCEEDED`, or `MAX_INVOCATIONS`, it allows stop immediately.
3. Otherwise it runs `verify_cmd`.
   - Exit `0`: clears failure state and allows stop.
   - Non-zero: returns `{"decision": "continue", "reason": "..."}` with the tail of the real output (up to 1500 chars) and the anti-exaggeration instruction.
4. Stops automatically once `executionNum >= max_continuations` or the same failure output repeats `max_same_failures` times.

## Test

```bash
python3 test_guard.py
```

## License

MIT
