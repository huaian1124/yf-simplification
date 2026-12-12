# yf-simplification v1.4.0

审计代码仓库的智能体指令，把可执行约束迁入代码、lint、CI 和测试，再用预注册的 A/B/C 盲法消融验证哪些指令值得保留。

## 安装

| 工作台 | 本地分发包 | 安装入口 |
| --- | --- | --- |
| 豆包工作 | [豆包版 ZIP](https://github.com/huaian1124/yf-simplification/releases/download/v1.4.0/yf-simplification-Doubao-1.4.0.zip) | 在工作模式的技能面板选择上传技能。ZIP 根目录是 `SKILL.md`。 [豆包技能集成指南](https://open.doubao.com/document/doubao-developer-guide/skill-integration-guide) |
| DeepSeek Harness | [原生插件 TGZ](https://github.com/huaian1124/yf-simplification/releases/download/v1.4.0/dsh-yf-simplification-1.4.0.tgz) | 安装到实际使用的 Profile，或将通用 ZIP 解压出的目录放进项目 `.dsh/skills/`。 [Harness 技能](https://deepseek-harness.github.io/deepseek-harness/reference/subsystems/skills) |
| WorkBuddy | [WorkBuddy 版 ZIP](https://github.com/huaian1124/yf-simplification/releases/download/v1.4.0/yf-simplification-WorkBuddy-1.4.0.zip) | 在「专家·技能·连接器」的技能页选择「添加技能 → 上传技能」。本机任务选择「这台电脑」。也可将完整技能目录放进 `~/.workbuddy/skills/`。 [WorkBuddy 技能文档](https://www.codebuddy.cn/docs/workbuddy/From-Beginner-to-Expert-Guide/Function-Description/Skills-Market) |
| Antigravity | [项目版 ZIP](https://github.com/huaian1124/yf-simplification/releases/download/v1.4.0/yf-simplification-Antigravity-1.4.0.zip) | 解压到 Git 项目根目录，开启新会话调用 `/yf-simplification`。全局安装可将通用包里的技能目录放入 `~/.gemini/config/skills/`。 [Antigravity 发现位置](https://antigravity.google/docs/skills/) |
| Codex、Claude Code、Grok Build、OpenCode 等 | [通用 ZIP](https://github.com/huaian1124/yf-simplification/releases/download/v1.4.0/yf-simplification-1.4.0.zip) | 将完整目录放进当前宿主支持的技能路径。下方给出常见项目路径。 [Agent Skills 规范](https://agentskills.io/specification) |

Harness 插件安装示例，把 `PROFILE` 换成当前 Profile。Windows 桌面版可使用安装目录里的 `resources/runtime/cli/bin/dsh.cmd`。安装后新建会话调用 `yf-simplification`。目录与插件两种装法选其一。

~~~sh
dsh plugin --profile PROFILE add "./dsh-yf-simplification-1.4.0.tgz"
dsh --profile PROFILE --dump-config
~~~

项目安装常用 `.agents/skills/yf-simplification/SKILL.md`。Claude Code 可用 `.claude/skills/yf-simplification/SKILL.md`，Grok Build 的编辑器可用 `.cursor/skills/yf-simplification/SKILL.md`，CLI 可用 `.grok/skills/yf-simplification/SKILL.md`。OpenCode 可用 `.opencode/skills/yf-simplification/SKILL.md`。安装时保留配套脚本和参考文件。 [Claude Code](https://code.claude.com/docs/en/skills) · [Grok Build](https://docs.grok.com/build/agents-window/skills) · [OpenCode](https://opencode.ai/docs/skills/)

## 使用

可以直接说「用 yf-simplification 审计当前 Git 仓库，把可执行规则移进测试，按预登记盲评结果精简指令」。

v1.4.0 在 `inventory --summary` 不写明细时分块处理 Git 文件记录。用 `batch --verify-seal 原清单.json` 可在评分前比对实验材料的文件集合与 SHA-256。原清单需要独立保管。[核验命令](yf-simplification/references/runtime.md)

从 v1.3.1 起要求传入 Git 根目录，拒绝报告覆盖封存输入或评分文件，拒绝重复 JSON 字段和含首尾空白的编号。小数门槛按十进制比较。封存时分块读取文件。

Git 和 Python 3.8+ 用于盘点、SHA-256 封存和复核评分。标准输出用紧凑 UTF-8 JSON。大仓库可用 inventory --summary，完整清单用 --output 写入文件。对已结束的实验，batch 可一次读取盘点、封存和评分。完整盲评需要真实构建、隔离的新会话和独立评判。各宿主能执行到哪一步，以实际的文件权限和模型能力为准。 [运行指引](yf-simplification/references/runtime.md)

在源码根目录运行 `python -X utf8 build_release.py` 可重新打包。下载后可以核对 [SHA-256 清单](https://github.com/huaian1124/yf-simplification/releases/download/v1.4.0/SHA256SUMS)。

## 验证

在仓库根目录运行 python -X utf8 -m unittest discover -s tests。测试重新构建四个 ZIP 和 Harness TGZ，检查入口和哈希，再在解包目录运行盘点、封存和评分命令。完整盲评在选定目标项目上独立运行。
