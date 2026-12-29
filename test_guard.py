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
        assert "Honesty Rule" in out1["reason"] and "boom" in out1["reason"]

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

        # 7. Chinese honesty rule
        subprocess.run(
            [sys.executable, SCRIPT, "--on", "echo fail_zh && exit 1", "--lang", "zh"],
            cwd=str(d),
            check=True,
            capture_output=True,
        )
        out_zh = run_hook({"cwd": str(d), "executionNum": 0})
        assert out_zh["decision"] == "continue" and "诚实汇报" in out_zh["reason"]

    print("All 7 tests passed.")


if __name__ == "__main__":
    main()
