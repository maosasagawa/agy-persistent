#!/usr/bin/env python3
"""Opt-in Stop Hook for Google Antigravity (agy): Persistent Mode guard.

Features:
- Opt-in per workspace via `.agents/PERSISTENT_MODE.json` (no impact when absent).
- Hard verification gate before the agent is allowed to stop.
- Max continuation limit using Antigravity's `executionNum` field.
- Anti-thrashing lock after consecutive identical failure outputs.
- Respects `USER_CANCELED`, `MAX_TOKEN_BUDGET_EXCEEDED`, `MAX_INVOCATIONS`.
- Injects an explicit anti-exaggeration honesty rule on continuation.

Zero external dependencies (Python stdlib only).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

CONFIG_NAME = "PERSISTENT_MODE.json"
STATE_NAME = ".persistent_state.json"

ANTI_EXAGGERATION = {
    "en": (
        "[Honesty Rule] Report strictly from actual command outputs, logs, and test results. "
        "Do not exaggerate progress. Do not claim unverified or partial fixes are complete. "
        "If anything still fails, is uncertain, or is blocked, state it plainly."
    ),
    "zh": (
        "【诚实汇报要求】严格基于实际命令输出、日志和测试结果作答，禁止夸大效果；"
        "禁止把“未验证”“部分通过”“疑似修复”说成“已完全解决”。"
        "如仍有失败、不确定项或环境限制，请如实列出具体报错和未完成项。"
    ),
}


def find_paths(cwd: Path) -> tuple[Path, Path]:
    agents_dir = cwd / ".agents"
    return agents_dir / CONFIG_NAME, agents_dir / STATE_NAME


def load_json(path: Path, default: dict) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def save_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def allow_stop(reason: str = "") -> None:
    payload: dict = {"decision": "stop"}
    if reason:
        payload["reason"] = reason
    print(json.dumps(payload, ensure_ascii=False))


def continue_loop(reason: str) -> None:
    print(json.dumps({"decision": "continue", "reason": reason}, ensure_ascii=False))


def run_verify(cmd: str, cwd: Path, timeout_sec: int) -> tuple[bool, str]:
    try:
        proc = subprocess.run(
            cmd,
            shell=True,
            cwd=str(cwd),
            capture_output=True,
            text=True,
            timeout=timeout_sec,
        )
        output = (proc.stdout + "\n" + proc.stderr).strip()
        if len(output) > 1500:
            output = output[-1500:]
        return proc.returncode == 0, output
    except subprocess.TimeoutExpired:
        return False, f"Verification command timed out (>{timeout_sec}s): {cmd}"
    except Exception as exc:
        return False, f"Verification command error: {exc}"


def handle_hook() -> int:
    raw = sys.stdin.read().strip()
    if not raw:
        allow_stop()
        return 0

    try:
        event = json.loads(raw)
    except Exception:
        allow_stop()
        return 0

    cwd = Path(event.get("cwd") or os.getcwd())
    config_path, state_path = find_paths(cwd)

    if not config_path.exists():
        allow_stop()
        return 0

    config = load_json(config_path, {})
    if not config.get("enabled", True):
        allow_stop()
        return 0

    termination_reason = str(event.get("terminationReason") or "")
    if termination_reason in {"USER_CANCELED", "MAX_TOKEN_BUDGET_EXCEEDED", "MAX_INVOCATIONS"}:
        allow_stop()
        return 0

    execution_num = int(event.get("executionNum") or 0)
    max_continuations = int(config.get("max_continuations", 10))
    max_same_failures = int(config.get("max_same_failures", 2))
    verify_cmd = str(config.get("verify_cmd") or "").strip()
    verify_timeout = int(config.get("verify_timeout_sec", 120))
    require_no_exaggeration = bool(config.get("require_no_exaggeration", True))
    extra_goal = str(config.get("goal") or "").strip()
    lang = str(config.get("lang") or "en")
    if lang not in ANTI_EXAGGERATION:
        lang = "en"

    state = load_json(state_path, {"last_hash": "", "same_fail_count": 0})

    if execution_num >= max_continuations:
        save_json(state_path, {"last_hash": "", "same_fail_count": 0})
        msg = (
            f"已达到最大自动续跑次数 ({max_continuations})，停止并等待人工确认。"
            if lang == "zh"
            else f"Reached max continuations ({max_continuations}); stopping for human review."
        )
        allow_stop(msg)
        return 0

    if not verify_cmd:
        allow_stop()
        return 0

    ok, output = run_verify(verify_cmd, cwd, verify_timeout)
    if ok:
        save_json(state_path, {"last_hash": "", "same_fail_count": 0})
        allow_stop()
        return 0

    fail_hash = hashlib.sha256(output.encode("utf-8", errors="ignore")).hexdigest()[:16]
    same_fail_count = state.get("same_fail_count", 0) + 1 if state.get("last_hash") == fail_hash else 1
    save_json(state_path, {"last_hash": fail_hash, "same_fail_count": same_fail_count})

    if same_fail_count >= max_same_failures:
        msg = (
            f"连续 {same_fail_count} 次出现相同验证失败，已触发防抖动锁停止续跑。请如实汇报当前卡点与报错。"
            if lang == "zh"
            else f"Hit {same_fail_count} identical consecutive verification failures; anti-thrash lock triggered."
        )
        allow_stop(msg)
        return 0

    if lang == "zh":
        parts = [f"验证命令尚未通过（第 {execution_num + 1}/{max_continuations} 次续跑）：`{verify_cmd}`"]
        if extra_goal:
            parts.append(f"当前目标：{extra_goal}")
        if output:
            parts.append(f"实际输出（末尾 1500 字符）：\n```\n{output}\n```")
        parts.append("请先分析上述真实报错并修复，再重新运行验证。")
    else:
        parts = [f"Verification failed (continuation {execution_num + 1}/{max_continuations}): `{verify_cmd}`"]
        if extra_goal:
            parts.append(f"Goal: {extra_goal}")
        if output:
            parts.append(f"Actual output (last 1500 chars):\n```\n{output}\n```")
        parts.append("Fix the real error above and re-run verification.")

    if require_no_exaggeration:
        parts.append(ANTI_EXAGGERATION[lang])

    continue_loop("\n\n".join(parts))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(add_help=True)
    parser.add_argument("--on", metavar="VERIFY_CMD", help="Enable persistent mode with a verify command")
    parser.add_argument("--off", action="store_true", help="Disable persistent mode (remove marker file)")
    parser.add_argument("--status", action="store_true", help="Show current persistent mode status")
    parser.add_argument("--goal", default="", help="Optional goal reminder injected on retry")
    parser.add_argument("--lang", choices=["en", "zh"], default="en", help="Feedback message language")
    parser.add_argument("--max", type=int, default=10, dest="max_continuations", help="Max continuations")
    parser.add_argument("--max-same-fail", type=int, default=2, dest="max_same_failures", help="Max identical failures")
    parser.add_argument("--timeout", type=int, default=120, dest="verify_timeout_sec", help="Verify timeout (seconds)")
    args, _ = parser.parse_known_args()

    cwd = Path(os.getcwd())
    config_path, state_path = find_paths(cwd)

    if args.off:
        if config_path.exists():
            config_path.unlink()
        if state_path.exists():
            state_path.unlink()
        print("Persistent mode: OFF")
        return 0

    if args.on:
        cfg = {
            "enabled": True,
            "verify_cmd": args.on,
            "goal": args.goal,
            "lang": args.lang,
            "max_continuations": args.max_continuations,
            "max_same_failures": args.max_same_failures,
            "verify_timeout_sec": args.verify_timeout_sec,
            "require_no_exaggeration": True,
        }
        save_json(config_path, cfg)
        save_json(state_path, {"last_hash": "", "same_fail_count": 0})
        print(f"Persistent mode: ON ({config_path})")
        print(json.dumps(cfg, ensure_ascii=False, indent=2))
        return 0

    if args.status:
        if not config_path.exists():
            print("Persistent mode: OFF")
        else:
            print(f"Persistent mode: ON ({config_path})")
            print(config_path.read_text(encoding="utf-8"))
        return 0

    return handle_hook()


if __name__ == "__main__":
    raise SystemExit(main())
