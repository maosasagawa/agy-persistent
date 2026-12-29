#!/usr/bin/env python3
import json
import pathlib
import subprocess
import sys
import tempfile

SCRIPT = str(pathlib.Path(__file__).resolve().parent / "hooks" / "persistent_stop_guard.py")


def run_hook(payload: dict) -> dict:
    proc = subprocess.run(
        [sys.executable, SCRIPT],
        input=json.dumps(payload),
        text=True,
        capture_output=True,
        check=True,
    )
    return json.loads(proc.stdout)


def main() -> None:
    with tempfile.TemporaryDirectory() as td:
        d = pathlib.Path(td)

        # 1. Inactive by default
        assert run_hook({"cwd": str(d), "executionNum": 0})["decision"] == "stop"

        # 2. Failing command -> continue with honesty rule (en)
        subprocess.run(
            [sys.executable, SCRIPT, "--on", "echo boom && exit 1", "--max", "3", "--max-same-fail", "2"],
            cwd=str(d),
            check=True,
            capture_output=True,
        )
        out1 = run_hook({"cwd": str(d), "executionNum": 0})
        assert out1["decision"] == "continue"
        assert "Strict Acceptance & Honesty Rule" in out1["reason"] and "boom" in out1["reason"]
        assert "edge cases" in out1["reason"]

        # 3. Same failure twice -> anti-thrash stop
        out2 = run_hook({"cwd": str(d), "executionNum": 1})
        assert out2["decision"] == "stop" and "anti-thrash" in out2["reason"]

        # 4. Max continuations reached -> stop
        assert run_hook({"cwd": str(d), "executionNum": 3})["decision"] == "stop"

        # 5. User canceled -> stop
        assert (
            run_hook({"cwd": str(d), "executionNum": 0, "terminationReason": "USER_CANCELED"})["decision"]
            == "stop"
        )

        # 6. Passing command -> stop
        subprocess.run(
            [sys.executable, SCRIPT, "--on", "echo ok && exit 0"],
            cwd=str(d),
            check=True,
            capture_output=True,
        )
        assert run_hook({"cwd": str(d), "executionNum": 0})["decision"] == "stop"

        # 7. Chinese strict acceptance & honesty rule
        subprocess.run(
            [sys.executable, SCRIPT, "--on", "echo fail_zh && exit 1", "--lang", "zh"],
            cwd=str(d),
            check=True,
            capture_output=True,
        )
        out_zh = run_hook({"cwd": str(d), "executionNum": 0})
        assert out_zh["decision"] == "continue" and "严验收与诚实汇报规则" in out_zh["reason"]
        assert "边界条件" in out_zh["reason"]

        # 8. Multi-gate verify_cmds: 1 pass + 1 fail -> continue and report 1/2 passed
        cfg_path = d / ".agents" / "PERSISTENT_MODE.json"
        cfg_path.write_text(
            json.dumps(
                {
                    "enabled": True,
                    "verify_cmds": ["echo ok && exit 0", "echo gate2_fail && exit 1"],
                    "lang": "en",
                    "max_continuations": 5,
                    "max_same_failures": 2,
                }
            ),
            encoding="utf-8",
        )
        (d / ".agents" / ".persistent_state.json").unlink(missing_ok=True)
        out_multi = run_hook({"cwd": str(d), "executionNum": 0})
        assert out_multi["decision"] == "continue"
        assert "1/2 passed" in out_multi["reason"] and "gate2_fail" in out_multi["reason"]

        # 9. Wall-clock time budget exceeded -> stop
        state_path = d / ".agents" / ".persistent_state.json"
        cfg_path.write_text(
            json.dumps(
                {
                    "enabled": True,
                    "verify_cmd": "echo fail && exit 1",
                    "lang": "en",
                    "max_continuations": 10,
                    "max_same_failures": 5,
                    "max_duration_sec": 60,
                }
            ),
            encoding="utf-8",
        )
        state_path.write_text(
            json.dumps({"last_hash": "", "same_fail_count": 0, "started_at": 1.0}),
            encoding="utf-8",
        )
        out_budget = run_hook({"cwd": str(d), "executionNum": 0})
        assert out_budget["decision"] == "stop" and "time budget" in out_budget["reason"]

        # 10. Japanese strict acceptance & honesty rule
        subprocess.run(
            [sys.executable, SCRIPT, "--on", "echo fail_ja && exit 1", "--lang", "ja"],
            cwd=str(d),
            check=True,
            capture_output=True,
        )
        out_ja = run_hook({"cwd": str(d), "executionNum": 0})
        assert out_ja["decision"] == "continue" and "厳格な受け入れ" in out_ja["reason"]

        # 11. Korean strict acceptance & honesty rule
        subprocess.run(
            [sys.executable, SCRIPT, "--on", "echo fail_ko && exit 1", "--lang", "ko"],
            cwd=str(d),
            check=True,
            capture_output=True,
        )
        out_ko = run_hook({"cwd": str(d), "executionNum": 0})
        assert out_ko["decision"] == "continue" and "엄격한 검증" in out_ko["reason"]

        # 12. Spanish strict acceptance & honesty rule
        subprocess.run(
            [sys.executable, SCRIPT, "--on", "echo fail_es && exit 1", "--lang", "es"],
            cwd=str(d),
            check=True,
            capture_output=True,
        )
        out_es = run_hook({"cwd": str(d), "executionNum": 0})
        assert out_es["decision"] == "continue" and "Regla estricta" in out_es["reason"]

    print("All 12 tests passed.")


if __name__ == "__main__":
    main()
