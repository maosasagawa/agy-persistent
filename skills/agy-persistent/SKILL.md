---
name: agy-persistent
description: Enable, configure, inspect, or disable the opt-in Persistent Mode Stop Hook for Google Antigravity (`agy`). Use when the user asks for persistent mode, unattended verify-before-stop loops, strict multi-gate acceptance checks, wall-clock time budgets, or enforcing no-exaggeration honesty rules.
---

# agy-persistent

Opt-in **Persistent Mode** Stop Hook for Google Antigravity (`agy`). Enforces verify-before-stop loops with `verify_cmd` / `verify_cmds`, continuation caps, anti-thrash locks, wall-clock time budgets, and strict honesty rules.

## Workflow

1. **Check whether the hook is installed** in the target workspace:
   - `<workspace>/.agents/hooks.json`
   - `<workspace>/.agents/hooks/persistent_stop_guard.py`
   If missing, copy them from the `agy-persistent` repo (or ask the user where to install them) and run `chmod +x .agents/hooks/persistent_stop_guard.py`.

2. **Check current status**:
   ```bash
   python3 .agents/hooks/persistent_stop_guard.py --status
   ```

3. **Enable with appropriate gates and budget**:
   - Single command:
     ```bash
     python3 .agents/hooks/persistent_stop_guard.py \
       --on "<verify_cmd>" \
       --goal "<goal>" \
       --max 10 \
       --max-same-fail 2 \
       --max-duration 3600 \
       --lang zh
     ```
   - Multi-gate pipeline (recommended for higher completeness): write `<workspace>/.agents/PERSISTENT_MODE.json` directly:
     ```json
     {
       "enabled": true,
       "verify_cmds": ["pytest -q", "ruff check ."],
       "goal": "Cover edge cases and error paths; do not exaggerate results.",
       "lang": "zh",
       "max_continuations": 10,
       "max_same_failures": 2,
       "max_duration_sec": 3600,
       "verify_timeout_sec": 120,
       "require_no_exaggeration": true
     }
     ```
   - Use `--lang en`, `--lang zh`, or `--lang ja` for English, Chinese, or Japanese feedback prompts.

4. **While working under Persistent Mode**:
   - Fix root causes instead of silencing surface errors.
   - Check edge cases, failure paths, regression risk, doc/config accuracy, and clean up temp/debug files before stopping.
   - Report strictly from real command outputs. Never claim unverified, partial, or happy-path-only work is complete.
   - Include in the final summary: (1) exact commands run, (2) actual exit/pass counts, (3) edge cases verified, (4) remaining gaps or unverified items.

5. **Disable when done** (so normal chats are unaffected):
   ```bash
   python3 .agents/hooks/persistent_stop_guard.py --off
   ```
