# agy-persistent

[English](README.md) | 中文 | [日本語](README.ja.md) | [한국어](README.ko.md) | [Español](README.es.md)

面向 **Google Antigravity (`agy`)** 的轻量、按需开启的 **Persistent 模式** `Stop` Hook 插件与 Skill。

在真实校验命令全部通过前阻止 agent 提前结束；自带续跑上限、防抖动锁、墙钟时间预算以及**严验收与防夸大规则**。零外部依赖（仅 Python 标准库）。

> **与 `/goal` 的区别：** `/goal` 主要是反复重发目标防止 agent 偷懒提前停下；`agy-persistent` 会在真实门禁校验之上进一步拔高完备度要求，推动 agent 在初版做完后继续排查边界、补齐短板与打磨成品（同时受重试上限、防抖动锁与时间预算约束，并严防夸大汇报）。
>
> 与 Codex 原生 Persistent 模式（单 turn 内延长内循环）不同，本项目基于 Antigravity 官方 `Stop` 生命周期 Hook（`decision: "continue"` / `"stop"`）实现。

## 快速开始

安装 Skill 后直接用自然语言让 `agy` 管，不需要手动跑命令：

```bash
mkdir -p ~/.gemini/config/skills/agy-persistent
cp skills/agy-persistent/SKILL.md ~/.gemini/config/skills/agy-persistent/SKILL.md
```

然后直接跟 `agy` 说：
- *“给这个项目开启 persistent 模式，验收跑 lint 和测试，时间预算 1 小时，严防夸大。”*
- *“查看 persistent 模式状态。”*
- *“关闭 persistent 模式。”*

`agy` 会自动部署 `.agents/hooks.json`、写入 `.agents/PERSISTENT_MODE.json` 并在完成后关闭。

<details>
<summary>手动安装与命令行参考</summary>

```bash
mkdir -p .agents/hooks
cp hooks.json .agents/hooks.json
cp hooks/persistent_stop_guard.py .agents/hooks/persistent_stop_guard.py
chmod +x .agents/hooks/persistent_stop_guard.py

python3 .agents/hooks/persistent_stop_guard.py --on "pytest -q" --lang zh --max 10 --max-duration 3600
python3 .agents/hooks/persistent_stop_guard.py --status
python3 .agents/hooks/persistent_stop_guard.py --off
```

</details>

## 配置（`.agents/PERSISTENT_MODE.json`）

| 字段 | 默认值 | 说明 |
| --- | --- | --- |
| `enabled` | `true` | 不删文件也可临时开关 |
| `verify_cmd` | `""` | 单条校验命令（退出码必须为 `0`） |
| `verify_cmds` | `[]` | 多门禁列表（如 lint + 单测 + 构建），全部通过才允许停止 |
| `goal` | `""` | 续跑时附带的目标提醒 |
| `lang` | `"en"` | 反馈语言（`"en"` / `"zh"` / `"ja"` / `"ko"` / `"es"`） |
| `max_continuations` | `10` | 基于 Antigravity `executionNum` 的最大续跑次数 |
| `max_same_failures` | `2` | 连续相同失败输出达到 N 次后自动停下防空转 |
| `max_duration_sec` | `0` | 墙钟时间预算（秒，`0` 为不限），每次续跑报告已耗时 |
| `verify_timeout_sec` | `120` | 单次校验命令超时时间（秒） |
| `require_no_exaggeration` | `true` | 注入严验收与诚实汇报规则（边界条件、真实输出、未验证缺口） |

## 严验收与防夸大机制

每次续跑反馈会自动注入规则，要求 agent：
- 仅基于实际命令输出、日志和测试结果作答，禁止把未验证/部分通过/仅 happy path 说成已完成；
- 停止前自查边界条件、异常路径、回归风险、文档一致性并清理临时文件；
- 最终汇报必须列清：实际执行命令、真实结果/通过数、覆盖边界、未验证缺口。

## 测试

```bash
python3 test_guard.py
```

## 许可

MIT
