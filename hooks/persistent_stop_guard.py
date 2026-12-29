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
import time
from pathlib import Path

CONFIG_NAME = "PERSISTENT_MODE.json"
STATE_NAME = ".persistent_state.json"

ANTI_EXAGGERATION = {
    "en": (
        "[Strict Acceptance & Honesty Rule]\n"
        "- Evidence only: report strictly from actual command outputs, logs, and test results. "
        "Do NOT exaggerate progress or label unverified, partial, or happy-path-only work as complete.\n"
        "- Raise the bar on completeness: before stopping, verify edge cases, error/failure paths, "
        "regression risk, and deliverable polish (no leftover debug/temp files, accurate docs/config). "
        "Do not settle for a minimal patch that merely silences one error.\n"
        "- Final summary must include: (1) exact commands run, (2) actual exit/pass counts, "
        "(3) edge cases verified, and (4) any remaining gaps, risks, or unverified items."
    ),
    "zh": (
        "【严验收与诚实汇报规则】\n"
        "- 只认事实证据：严格基于实际命令输出、日志和测试结果作答，禁止夸大；"
        "禁止把“未验证”“部分通过”“仅跑通 happy path”说成“已完成/生产可用”。\n"
        "- 适当拔高完备度：停止前自查边界条件、异常/失败路径、回归风险以及交付完整性"
        "（无残留调试/临时文件，文档与配置和实际代码一致），不要只打补丁消除表面报错。\n"
        "- 最终汇报必须列清：(1) 实际执行的命令；(2) 真实结果/通过数；"
        "(3) 已覆盖的边界场景；(4) 尚未验证或仍存在的缺口与风险。"
    ),
    "ja": (
        "【厳格な受け入れ＆誠実報告ルール】\n"
        "- 事実と証拠のみ：実際のコマンド出力・ログ・テスト結果に基づいて報告し、誇張を禁止する。"
        "未検証・一部通過・正常系のみ通過を「完了／本番利用可」と言い換えてはならない。\n"
        "- 完成度基準を引き上げる：停止前に境界条件・異常系・回帰リスク・成果物の整合性"
        "（不要な一時/デバッグファイルの有無、ドキュメントや設定の一致）を確認すること。"
        "表面的なエラーだけ消す最小パッチで妥協しないこと。\n"
        "- 最終報告には必須で含める：(1) 実行した正確なコマンド、(2) 実際の終了コード/通過数、"
        "(3) 確認した境界ケース、(4) 未検証事項・残存課題・リスク。"
    ),
    "ko": (
        "[엄격한 검증 및 정직 보고 규칙]\n"
        "- 증거 기반만 허용: 실제 명령 출력, 로그, 테스트 결과만 근거로 보고하고 과장을 금지한다. "
        "미검증·일부 통과·정상 경로만 통과한 작업을 완료/운영 가능으로 표현하지 말 것.\n"
        "- 완성도 기준 상향: 중단 전에 경계 조건, 오류/실패 경로, 회귀 위험, 산출물 정합성"
        "(불필요한 임시/디버그 파일 없음, 문서/설정 일치)을 점검할 것. "
        "표면 에러만 숨기는 최소 패치로 타협하지 말 것.\n"
        "- 최종 보고 필수 항목: (1) 실행한 정확한 명령, (2) 실제 종료 코드/통과 수, "
        "(3) 확인한 경계 사례, (4) 미검증 항목·남은 과제·위험."
    ),
    "es": (
        "[Regla estricta de aceptación y honestidad]\n"
        "- Solo evidencia real: informa estrictamente a partir de salidas de comandos, logs y tests reales. "
        "Prohibido exagerar o presentar trabajo no verificado, parcial o solo del camino feliz como terminado.\n"
        "- Eleva el estándar de completitud: antes de detenerte, verifica casos límite, rutas de error, "
        "riesgo de regresión y limpieza del entregable (sin archivos temporales/debug, docs/config coherentes). "
        "No te conformes con un parche mínimo que solo oculte el error.\n"
        "- El resumen final debe incluir: (1) comandos exactos ejecutados, (2) códigos/recuentos reales, "
        "(3) casos límite verificados y (4) cualquier brecha, riesgo o punto sin verificar."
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
    max_duration_sec = int(config.get("max_duration_sec", 0))
    verify_cmd = str(config.get("verify_cmd") or "").strip()
    raw_cmds = config.get("verify_cmds")
    verify_cmds: list[str] = []
    if isinstance(raw_cmds, list):
        verify_cmds = [str(c).strip() for c in raw_cmds if str(c).strip()]
    elif verify_cmd:
        verify_cmds = [verify_cmd]
    verify_timeout = int(config.get("verify_timeout_sec", 120))
    require_no_exaggeration = bool(config.get("require_no_exaggeration", True))
    extra_goal = str(config.get("goal") or "").strip()
    lang = str(config.get("lang") or "en")
    if lang not in ANTI_EXAGGERATION:
        lang = "en"

    state = load_json(state_path, {"last_hash": "", "same_fail_count": 0, "started_at": 0.0})
    now = time.time()
    started_at = float(state.get("started_at") or 0.0)
    if started_at <= 0.0:
        started_at = now
        state["started_at"] = started_at
        save_json(state_path, state)
    elapsed_sec = max(0, int(now - started_at))

    if max_duration_sec > 0 and elapsed_sec >= max_duration_sec:
        save_json(state_path, {"last_hash": "", "same_fail_count": 0, "started_at": 0.0})
        if lang == "zh":
            msg = (
                f"已达到最大墙钟时间预算 ({elapsed_sec}s / {max_duration_sec}s)，停止续跑。"
                "请如实汇报已完成内容、验证结果与未完成项。"
            )
        elif lang == "ja":
            msg = (
                f"実時間バジェット上限に達しました ({elapsed_sec}s / {max_duration_sec}s)。"
                "続行を停止し、完了内容・検証結果・未完了事項を事実どおり報告してください。"
            )
        elif lang == "ko":
            msg = (
                f"최대 시간 예산에 도달했습니다 ({elapsed_sec}s / {max_duration_sec}s). "
                "중단하고 완료 항목, 검증 결과, 미완료 사항을 사실대로 보고하세요."
            )
        elif lang == "es":
            msg = (
                f"Se alcanzó el presupuesto de tiempo ({elapsed_sec}s / {max_duration_sec}s). "
                "Se detiene; informa con precisión lo completado, los resultados y lo pendiente."
            )
        else:
            msg = (
                f"Reached max wall-clock time budget ({elapsed_sec}s / {max_duration_sec}s); "
                "stopping. Report completed work, verified outputs, and remaining gaps plainly."
            )
        allow_stop(msg)
        return 0

    if execution_num >= max_continuations:
        save_json(state_path, {"last_hash": "", "same_fail_count": 0, "started_at": 0.0})
        if lang == "zh":
            msg = f"已达到最大自动续跑次数 ({max_continuations})，停止并等待人工确认。"
        elif lang == "ja":
            msg = f"最大続行回数 ({max_continuations}) に達したため停止し、人の確認を待ちます。"
        elif lang == "ko":
            msg = f"최대 재시도 횟수({max_continuations})에 도달해 중단하고 확인을 기다립니다."
        elif lang == "es":
            msg = f"Se alcanzó el máximo de reintentos ({max_continuations}); se detiene para revisión humana."
        else:
            msg = f"Reached max continuations ({max_continuations}); stopping for human review."
        allow_stop(msg)
        return 0

    if not verify_cmds:
        allow_stop()
        return 0

    failures: list[tuple[str, str]] = []
    for cmd in verify_cmds:
        ok, output = run_verify(cmd, cwd, verify_timeout)
        if not ok:
            failures.append((cmd, output))

    if not failures:
        save_json(state_path, {"last_hash": "", "same_fail_count": 0, "started_at": 0.0})
        allow_stop()
        return 0

    combined = "\n".join(f"CMD: {cmd}\n{out}" for cmd, out in failures)
    fail_hash = hashlib.sha256(combined.encode("utf-8", errors="ignore")).hexdigest()[:16]
    same_fail_count = state.get("same_fail_count", 0) + 1 if state.get("last_hash") == fail_hash else 1
    save_json(
        state_path,
        {"last_hash": fail_hash, "same_fail_count": same_fail_count, "started_at": started_at},
    )

    if same_fail_count >= max_same_failures:
        if lang == "zh":
            msg = f"连续 {same_fail_count} 次出现相同验证失败，已触发防抖动锁停止续跑。请如实汇报当前卡点与报错。"
        elif lang == "ja":
            msg = f"同じ検証失敗が {same_fail_count} 回連続したため、ループ防止ロックで停止しました。詰まっている箇所と実エラーを事実どおり報告してください。"
        elif lang == "ko":
            msg = f"동일한 검증 실패가 {same_fail_count}회 연속되어 루프 방지 락으로 중단했습니다. 실제 오류와 막힌 지점을 사실대로 보고하세요."
        elif lang == "es":
            msg = f"Se repitió el mismo fallo de verificación {same_fail_count} veces; bloqueo anti-bucle activado. Informa el bloqueo y el error real."
        else:
            msg = f"Hit {same_fail_count} identical consecutive verification failures; anti-thrash lock triggered."
        allow_stop(msg)
        return 0

    passed_count = len(verify_cmds) - len(failures)
    if lang == "zh":
        time_info = (
            f"已耗时 {elapsed_sec}s / 预算 {max_duration_sec}s"
            if max_duration_sec > 0
            else f"已耗时 {elapsed_sec}s"
        )
        parts = [
            f"验收门禁未全部通过：{passed_count}/{len(verify_cmds)} 通过"
            f"（第 {execution_num + 1}/{max_continuations} 次续跑，{time_info}）。"
        ]
        if extra_goal:
            parts.append(f"当前目标：{extra_goal}")
        for cmd, out in failures:
            block = f"失败命令：`{cmd}`"
            if out:
                block += f"\n```\n{out}\n```"
            parts.append(block)
        parts.append("请从根因修复上述问题，并按更高完备度标准自查后再重新跑通全部验收门禁。")
    elif lang == "ja":
        time_info = (
            f"経過 {elapsed_sec}s / バジェット {max_duration_sec}s"
            if max_duration_sec > 0
            else f"経過 {elapsed_sec}s"
        )
        parts = [
            f"検証ゲートが未完了です：{passed_count}/{len(verify_cmds)} 通過"
            f"（続行 {execution_num + 1}/{max_continuations} 回目、{time_info}）。"
        ]
        if extra_goal:
            parts.append(f"目標：{extra_goal}")
        for cmd, out in failures:
            block = f"失敗コマンド：`{cmd}`"
            if out:
                block += f"\n```\n{out}\n```"
            parts.append(block)
        parts.append("根本原因を修正し、境界条件や完成度を確認したうえで全ゲートを再実行してください。")
    elif lang == "ko":
        time_info = (
            f"경과 {elapsed_sec}s / 예산 {max_duration_sec}s"
            if max_duration_sec > 0
            else f"경과 {elapsed_sec}s"
        )
        parts = [
            f"검증 게이트 미완료: {passed_count}/{len(verify_cmds)} 통과 "
            f"(재시도 {execution_num + 1}/{max_continuations}, {time_info})."
        ]
        if extra_goal:
            parts.append(f"목표: {extra_goal}")
        for cmd, out in failures:
            block = f"실패 명령: `{cmd}`"
            if out:
                block += f"\n```\n{out}\n```"
            parts.append(block)
        parts.append("근본 원인을 수정하고 경계 사례와 완성도를 점검한 뒤 모든 게이트를 다시 실행하세요.")
    elif lang == "es":
        time_info = (
            f"transcurrido {elapsed_sec}s / presupuesto {max_duration_sec}s"
            if max_duration_sec > 0
            else f"transcurrido {elapsed_sec}s"
        )
        parts = [
            f"Puertas de verificación incompletas: {passed_count}/{len(verify_cmds)} aprobadas "
            f"(reintento {execution_num + 1}/{max_continuations}, {time_info})."
        ]
        if extra_goal:
            parts.append(f"Objetivo: {extra_goal}")
        for cmd, out in failures:
            block = f"Comando fallido: `{cmd}`"
            if out:
                block += f"\n```\n{out}\n```"
            parts.append(block)
        parts.append("Corrige la causa raíz, revisa casos límite y completitud, y vuelve a ejecutar todas las puertas.")
    else:
        time_info = (
            f"elapsed {elapsed_sec}s / budget {max_duration_sec}s"
            if max_duration_sec > 0
            else f"elapsed {elapsed_sec}s"
        )
        parts = [
            f"Verification gates incomplete: {passed_count}/{len(verify_cmds)} passed "
            f"(continuation {execution_num + 1}/{max_continuations}, {time_info})."
        ]
        if extra_goal:
            parts.append(f"Goal: {extra_goal}")
        for cmd, out in failures:
            block = f"Failed command: `{cmd}`"
            if out:
                block += f"\n```\n{out}\n```"
            parts.append(block)
        parts.append("Fix the root cause(s), verify completeness and edge cases, then re-run all gates.")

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
    parser.add_argument("--lang", choices=["en", "zh", "ja", "ko", "es"], default="en", help="Feedback message language")
    parser.add_argument("--max", type=int, default=10, dest="max_continuations", help="Max continuations")
    parser.add_argument("--max-same-fail", type=int, default=2, dest="max_same_failures", help="Max identical failures")
    parser.add_argument("--max-duration", type=int, default=0, dest="max_duration_sec", help="Max wall-clock budget in seconds (0=unlimited)")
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
            "max_duration_sec": args.max_duration_sec,
            "verify_timeout_sec": args.verify_timeout_sec,
            "require_no_exaggeration": True,
        }
        save_json(config_path, cfg)
        save_json(state_path, {"last_hash": "", "same_fail_count": 0, "started_at": 0.0})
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
