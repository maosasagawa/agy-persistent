# agy-persistent

[English](README.md) | [中文](README.zh-CN.md) | 日本語 | [한국어](README.ko.md) | [Español](README.es.md)

**Google Antigravity (`agy`)** 向けの軽量・オプトイン型 **Persistent モード** `Stop` Hook ＆ Skill です。

実際の検証コマンドがすべて通るまでエージェントの早期終了を防ぎ、続行回数上限・ループ防止ロック・実行時間バジェット・**厳格な受け入れ＆誇張禁止ルール**を強制します。外部依存ゼロ（Python 標準ライブラリのみ）。

> **`/goal` との違い：** `/goal` は主に同じ目標を再送して早期終了を防ぐ仕組みです。`agy-persistent` は実コマンドのゲート検証に加え、完成度基準を引き上げて初版後の境界ケース確認や改善を促します（回数上限・デッドロック防止・時間バジェット・誇張禁止ルール付き）。
>
> Codex 標準の Persistent モード（単一ターン内のループ拡張）とは異なり、Antigravity 公式の `Stop` ライフサイクル Hook（`decision: "continue"` / `"stop"`）で実装しています。

## クイックスタート

Skill を配置すれば、Python コマンドを手で打たずに自然言語で `agy` に指示できます。

```bash
mkdir -p ~/.gemini/config/skills/agy-persistent
cp skills/agy-persistent/SKILL.md ~/.gemini/config/skills/agy-persistent/SKILL.md
```

あとは `agy` にそのまま話しかけるだけです：
- *「このリポジトリで persistent モードを有効にして。lint とテストを通し、時間バジェットは1時間、誇張禁止で。」*
- *「persistent モードの状態を確認して。」*
- *「persistent モードを無効にして。」*

`agy` が `.agents/hooks.json` の配置と `.agents/PERSISTENT_MODE.json` の管理を自動で行います。

<details>
<summary>手動セットアップ＆CLIリファレンス</summary>

```bash
mkdir -p .agents/hooks
cp hooks.json .agents/hooks.json
cp hooks/persistent_stop_guard.py .agents/hooks/persistent_stop_guard.py
chmod +x .agents/hooks/persistent_stop_guard.py

python3 .agents/hooks/persistent_stop_guard.py --on "pytest -q" --lang ja --max 10 --max-duration 3600
python3 .agents/hooks/persistent_stop_guard.py --status
python3 .agents/hooks/persistent_stop_guard.py --off
```

</details>

## 設定（`.agents/PERSISTENT_MODE.json`）

| キー | デフォルト | 説明 |
| --- | --- | --- |
| `enabled` | `true` | ファイルを消さずに一時的に ON/OFF |
| `verify_cmd` | `""` | 単一の検証コマンド（終了コード `0` が必須） |
| `verify_cmds` | `[]` | 複数ゲート（例: lint + テスト + ビルド）。すべて `0` が必須 |
| `goal` | `""` | 続行時に差し込む目標リマインダー |
| `lang` | `"en"` | フィードバック言語（`"en"` / `"zh"` / `"ja"` / `"ko"` / `"es"`） |
| `max_continuations` | `10` | Antigravity の `executionNum` に対する最大続行回数 |
| `max_same_failures` | `2` | 同一の失敗出力が N 回連続したら停止（空転防止） |
| `max_duration_sec` | `0` | 実時間バジェット（秒、`0` で無制限）。続行時に経過時間を表示 |
| `verify_timeout_sec` | `120` | 検証コマンド1回あたりのタイムアウト（秒） |
| `require_no_exaggeration` | `true` | 厳格な受け入れ＆誇張禁止ルールを自動注入 |

## テスト

```bash
python3 test_guard.py
```

## ライセンス

MIT
