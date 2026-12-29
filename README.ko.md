# agy-persistent

[English](README.md) | [中文](README.zh-CN.md) | [日本語](README.ja.md) | 한국어 | [Español](README.es.md)

**Google Antigravity (`agy`)** 용 경량·옵트인 **Persistent 모드** `Stop` Hook & Skill입니다.

실제 검증 명령이 모두 통과할 때까지 에이전트의 조기 종료를 막고, 재시도 상한·루프 방지 락·시간 예산·**엄격한 검증 및 과장 금지 규칙**을 강제합니다. 외부 의존성 없음 (Python 표준 라이브러리만 사용).

> **`/goal` 과의 차이:** `/goal` 은 주로 같은 목표를 다시 보내 조기 종료를 방지합니다. `agy-persistent` 는 실제 게이트 검증과 함께 완성도 기준을 높여 초안 이후의 엣지 케이스 점검과 개선을 유도합니다(재시도 상한·데드락 방지·시간 예산·과장 금지 규칙 포함).
>
> Codex 기본 Persistent 모드(단일 턴 내부 루프 확장)와 달리, Antigravity 공식 `Stop` 라이프사이클 Hook(`decision: "continue"` / `"stop"`)으로 구현했습니다.

## 빠른 시작

Skill 을 설치하면 Python 명령을 직접 입력하지 않고 자연어로 `agy` 에게 지시할 수 있습니다.

```bash
mkdir -p ~/.gemini/config/skills/agy-persistent
cp skills/agy-persistent/SKILL.md ~/.gemini/config/skills/agy-persistent/SKILL.md
```

그다음 `agy` 에게 말하면 됩니다:
- *"이 저장소에서 persistent 모드를 켜줘. lint 와 테스트 통과, 시간 예산 1시간, 과장 금지."*
- *"persistent 모드 상태 확인해줘."*
- *"persistent 모드 꺼줘."*

`agy` 가 `.agents/hooks.json` 설치와 `.agents/PERSISTENT_MODE.json` 관리를 자동으로 처리합니다.

<details>
<summary>수동 설치 및 CLI 참고</summary>

```bash
mkdir -p .agents/hooks
cp hooks.json .agents/hooks.json
cp hooks/persistent_stop_guard.py .agents/hooks/persistent_stop_guard.py
chmod +x .agents/hooks/persistent_stop_guard.py

python3 .agents/hooks/persistent_stop_guard.py --on "pytest -q" --lang ko --max 10 --max-duration 3600
python3 .agents/hooks/persistent_stop_guard.py --status
python3 .agents/hooks/persistent_stop_guard.py --off
```

</details>

## 설정 (`.agents/PERSISTENT_MODE.json`)

| 키 | 기본값 | 설명 |
| --- | --- | --- |
| `enabled` | `true` | 파일을 지우지 않고 임시로 ON/OFF |
| `verify_cmd` | `""` | 단일 검증 명령 (종료 코드 `0` 필수) |
| `verify_cmds` | `[]` | 다중 게이트 (예: lint + 테스트 + 빌드). 모두 `0` 필수 |
| `goal` | `""` | 재시도 시 추가할 목표 리마인더 |
| `lang` | `"en"` | 피드백 언어 (`"en"` / `"zh"` / `"ja"` / `"ko"` / `"es"`) |
| `max_continuations` | `10` | Antigravity `executionNum` 기준 최대 재시도 횟수 |
| `max_same_failures` | `2` | 동일한 실패 출력이 N회 연속되면 자동 중단 |
| `max_duration_sec` | `0` | 벽시계 시간 예산(초, `0` = 무제한). 재시도 시 경과 시간 표시 |
| `verify_timeout_sec` | `120` | 검증 명령 1회 타임아웃(초) |
| `require_no_exaggeration` | `true` | 엄격한 검증 및 과장 금지 규칙 자동 주입 |

## 테스트

```bash
python3 test_guard.py
```

## 라이선스

MIT
