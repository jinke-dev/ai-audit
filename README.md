<div align="center">
  <img src="docs/assets/banner.svg" alt="ai-audit — Evidence-driven engineering audit for AI-built projects" width="100%">
</div>

<p align="center">
  <a href="README.en.md">English</a> · <b>简体中文</b>
</p>

<p align="center">
  <a href="https://github.com/jinke-dev/ai-audit/actions/workflows/ci.yml"><img src="https://github.com/jinke-dev/ai-audit/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="https://github.com/jinke-dev/ai-audit/releases/latest"><img src="https://img.shields.io/github/v/release/jinke-dev/ai-audit?label=release" alt="Latest release"></a>
  <a href="LICENSE"><img src="https://img.shields.io/github/license/jinke-dev/ai-audit" alt="MIT License"></a>
  <img src="https://img.shields.io/badge/Python-3.12%2B-3776AB?logo=python&logoColor=white" alt="Python 3.12+">
  <img src="https://img.shields.io/badge/interface-Skill%20%C2%B7%20CLI%20%C2%B7%20MCP-6366f1" alt="Skill · CLI · MCP">
</p>

<h1 align="center">ai-audit</h1>

<p align="center"><b>一句话说人话：给干活 AI 套上的铁面监理 + 验货员 + 黑话翻译官。</b><br>
把“能用但没人敢改”的项目，变成可验证、可接手、可交付的工程资产。</p>

> **先划清职责边界（避免误解）：**
> - **`auditkit` 本体**：**0 模型调用、0 API Key、纯 Python 标准库**，只做确定性门禁、沙盒复算、交付验货、词库翻译与脱敏复扫。
> - **宿主 AI（Claude Code / Codex / Gemini 等）**：按 [`AGENTS.md`](AGENTS.md) 取证并做定性判断，但**绕不过** `auditkit` 的硬门禁、冻结哈希与测试复算。
>
> **它是给谁用的？** 用 AI 编程助手、低代码或脚本快速做出来、确实在跑，但缺测试、缺说明、依赖某台机器、产出不可复验的项目。也适合正常团队做工程审计与改动评审。
>
> **它不是什么？** 不是 AI 安全审计、渗透测试、漏洞扫描或合规认证；也不会要求你把小工具改造成微服务、数据库、队列或大系统。

## 一眼看懂

| | |
|---|---|
| **定位** | 证据驱动的工程审计与最小改造系统；为**好 AI 和坏 AI** 都套上 Guard 防护 + Review 独立审核 + Score 主人验收三层确定性护栏；默认只读，改代码须用户授权 |
| **入口** | Agent Skill · CLI（`auditkit`）· 纯标准库 MCP stdio server · GitHub Action |
| **三分数** | **A** 工程成熟度 / **B** 产出符合度 / **C** 工程适配度（含 OE 过度工程化 / UG 欠工程化）；三分数并列呈现，综合分仅作参考 |
| **证据** | E0 文档声明 → E1 代码/配置 → E2 可重复测试/静态检查 → E3 真实产出 → E4 持续业务效果；没证据写未验证 |
| **主闭环** | 审计 → 最小改造 → 验证；零基础 AI 工程化大白话教学；私有项目 → 安全开源 |
| **运行环境** | Python 3.12+；核心确定性工具仅用标准库（支持 `pip install .` 独立安装，随包自带词表/模板/rubric） |
| **当前版本** | `v2.1.0` · [CHANGELOG](CHANGELOG.md) · [Release](https://github.com/jinke-dev/ai-audit/releases/latest) |
| **CI** | Ubuntu / Windows × Python 3.12 / 3.14 四矩阵全量测试 + 开源发布只读自检 |

## 为什么不是“又一个 AI code review”？

| 常见 AI 评审 | ai-audit |
|---|---|
| 给建议、靠感觉、难以复核 | 每条结论绑定证据分级与文件/行号位置，写进 `evidence.jsonl` |
| 评完就完 | 先冻结验收标准与固定样本（B 类），再用 `evaluate --apply` 绑定复算 |
| 改代码靠自信 | `review-change` 在临时副本用真基线跑 before/after 测试；回归、越界、密钥、测试削弱/偷加 `skip`、Python AST 级假断言（`assert True`）/吞错/空壳测试、改闸门配置、全局 lint 屏蔽与假回归测试（`--check-new-tests-fail`）硬门禁 |
| 谁都能关单 | findings 关单必须非作者独立复核（`closed_by_review`），作者自查不算 |
| 追热词、堆框架 | 默认只读；五问反证；明确“可以保持不变”的部分；不过度工程化 |
| 把项目越改越重 | 只补最必要的那几处；核心流程零第三方运行时依赖 |

## 三条主闭环

```mermaid
flowchart LR
    A["① 审计 → 最小改造 → 验证"] --> B["② 零基础 AI 工程化教学<br/>听懂黑话、反问 AI、夺回主动权"]
    B --> C["③ 私有项目 → 安全开源<br/>清洗 / 复扫 / 人工确认"]
    A -.-> E["证据底座<br/>E0–E4 · L0–L4 · 独立复核 · review-change AST"]
    B -.-> E
    C -.-> E
```

1. **工程化审计 → 最小必要改造 → 验证**：按 [`AGENTS.md`](AGENTS.md) 先看清事实和真实产出，再分 A/B/C 评估；改造前逐项回答五问，写清哪些**可以保持不变**。默认 AUDIT 只读；授权后才进入 IMPLEMENT，支持范围守卫、备份回滚与沙盒前后对比。
2. **零基础 AI 工程化教学（按需）**：专为不懂英语、不懂编程、不懂工程化的普通人打造——内置 **6 阶段 67 词**大白话词表（中文谐音 + 生活类比 + AI 常见原话 + **反忽悠灵魂反问** + 随堂自测 + 一手权威出处），支持学习路线、查词精讲、**AI 黑话实时翻译机**（`auditkit learn translate`）与离线手册 [`docs/零基础AI工程化手册.md`](docs/零基础AI工程化手册.md)。普通审计默认不主动开课，需要时随时调。
3. **私有项目 → 安全开源**：`auditkit opensource` 默认只读演练，`--apply` 才在全新 staging 目录做敏感信息/本地路径扫描、脱敏、LICENSE/README/`.gitignore` 整理与复扫；不导入私有 git 历史，复扫不通过就清掉输出。

> v2.0+ 主动切除了 4 块偏离主线的冗余支线；完整清单见下方「[已从 v2.0+ 永久移除的旧功能](#已从-v20-永久移除的旧功能)」，请勿把旧文档能力当成现行功能。

## 案例与数据

两轮真实审计的公开摘要（项目名与业务标识已隐去，原始档案 `audits/<slug>/` 不随仓库发布）：

| 案例 | 规模 | A / B / C / S | 覆盖与证据 | 主要结果 |
|---|---|---|---|---|
| 某电商选品自动化工作流（匿名；8 轮审计 + 授权修复 + 独立复核） | 约 690 个生产模块、2,770 条离线测试、12 步门禁 | 69.5 / 68.5 / 95.0 / 72.9（高风险预设 45/40/15） | A 69/69 项；B 10/10 准则、4/4 样本；100 条证据（E0 2 / E1 18 / E2 56 / E3 24） | 21 条发现全部关闭或修复，开放 P0/P1/P2 = 0；84 个超大文件拆到 0；无关联测试目标 67→0；B 58.3→68.5 |
| ai-audit 自审（dogfooding） | 46 项检查、6 条验收准则 | 75.0 / 75.0 / 100.0 / 78.8（轻量工具预设 35/50/15） | A 46/46 项；B 6/6 准则、5 个新鲜样本 | 18 条发现；开放 P0/P1/P2 = 0；CI 四矩阵通过（2026-12-23 历史 v1.x 减法前快照：380 通过 / 1 跳过）；首轮 73.6 → 78.8 |

完整过程、评分口径、独立复核与「未验证 / 未做到」的边界：[`docs/案例-真实项目审计.md`](docs/案例-真实项目审计.md)。最小改造样板（32 行脚本 → 74 行 + 4 条测试、零第三方依赖）见 [`docs/案例-下载目录整理器.md`](docs/案例-下载目录整理器.md)。

## 60 秒上手（10 秒现场演示 + 可直接安装）

```bash
git clone https://github.com/jinke-dev/ai-audit.git
cd ai-audit

python examples/catch-ai-cheating-demo/run_demo.py   # 10 秒看 5 个 AI 翻车陷阱（含 AST 假断言/吞错/变异测试抓空洞测试）当场抓包
pip install .                                        # 零第三方运行时依赖，随包自带 rubric/模板/67 词表，任意目录开箱即用

python tools/auditkit.py learn path                                                                                     # 零基础 6 阶段学习路线
python tools/auditkit.py learn translate --text "我加了 mock 跑完回归测试，准备提 PR 过 CI"                              # AI 黑话实时翻译成人话
python tools/auditkit.py precheck --target /path/to/your-project --human                                                # 秒级只读体检（加 --human 看中文摘要）
python tools/auditkit.py deliverable-check --dir /path/to/outputs --human                                               # 确定性交付物验货
python tools/auditkit.py acceptance --slug my-project --must "每份输出含真实来源" --must "无占位符或空内容" --only-custom  # 用人话冻结主人标准
python tools/auditkit.py review-change collect --target /path/to/your-project --goal "修复导出" --human                  # 改动防作弊门禁
python tools/auditkit.py review-change verify --cr-id <cr_id> --command "python -m pytest -q" --check-new-tests-fail --approve <确认人>
python tools/auditkit.py review-change adjudicate --cr-id <cr_id> --human                                               # 0=PASS 1=FAIL 2=BLOCKED
```

然后把这句话交给你的编码 Agent（Claude Code、Codex、Cursor、Gemini CLI、Kimi、MiniMax Code、WorkBuddy、ZCode 等均可）：

> 用 ai-audit 审一下这个项目，先别改：做工程化体检，指出最小必要改造，并列明哪些应保持不动。

也可以直接把本仓库当 CLI 用：

```bash
python tools/auditkit.py scan       --target /path/to/project --slug my-project
python tools/auditkit.py flags      --slug my-project
python tools/auditkit.py acceptance --slug my-project
python tools/auditkit.py deepchecks --slug my-project --target /path/to/project
python tools/auditkit.py checklist  --slug my-project
# 宿主 AI 按 AGENTS.md 取证并写 evidence/scoring/report；真实产出用 evaluate 绑定验收结果
python tools/auditkit.py score      --slug my-project
python tools/auditkit.py validate   --slug my-project
python tools/auditkit.py round      --slug my-project --save --note "首轮审计"
```

> **好 AI 和坏 AI 都能跑通**：v1.20 起 `skills/ai-audit/SKILL.md` 采用渐进式披露（主文件极简，进阶与独立审核模板按需加载），降低弱模型摩擦，也避免强模型浪费上下文。
>
> 所有档案只写在 ai-audit 自己的 `audits/<slug>/`；被审项目目录永远只读，不需要把报告写进别人仓库。

## 核心能力

| 模块 | 你得到什么 | 入口 |
|---|---|---|
| **工程审计** | 画像、适用范围 flags、逐项检查表、证据分级（E0–E4 → L0–L4）、A/B/C/S 评分、18 项报告 | `scan` · `flags` · `checklist` · `score` · `validate` |
| **深水区线索** | 上帝文件/超大模块/函数复杂度、重复代码/机械拆分/死代码线索、交付索引、兄弟交付物一致性、文档声明命令实测 | `deepchecks` |
| **Agent 工程实践线索** | 12 类只读线索：tool_contract、bounded_loop、trajectory_eval、eval_isolation、memory_governance、human_approval、deterministic_gate，以及 architecture_fitness、actionable_feedback、harnessability、multi_trial_eval、grader_calibration | `deepchecks` → `agent_practice` |
| **编码 Agent 护栏** | 指令文件体积、`.claude/settings*.json` allow/deny、hooks 脚本引用、CI PR 触发、CODEOWNERS；v1.17 起含 MCP 配置与 Skill 脚本引用只读线索 | `agentchecks` |
| **产出验收（B 类）** | 冻结准则（含 `--must`/`--checklist`/`--only-custom`）与边界样本、`deliverable-check` 一键确定性验货、`evaluate --apply` 绑定回写 | `acceptance` · `deliverable-check` · `evalset` · `evaluate` |
| **改动评审** | 路径/密钥/测试削弱/越界、`git mv` 重命名守卫、测试套件萎缩检测；Python AST + JS/TS/Go/Rust 词法防篡改与可选 `--check-mutants` 变异测试；临时副本真基线 before/after 测试；16 条 SARIF 规则（`AIAUD001–AIAUD016`） | `review-change` · `ai_bridge.py` · MCP |
| **零基础教学引擎** | 6 阶段 67 词（谐音/类比/AI 原话/反忽悠反问/自测/一手出处）；黑话实时翻译机与离线手册 | `learn` · `teaching` · `glossary` · MCP `explain_terms` |
| **安全开源** | 只读演练 → staging 清洗/脱敏/复扫；不导入私有历史、不自动发布 | `opensource` |
| **人类可读 & 独立安装** | `--human` 输出中文一屏摘要（默认 JSON 不变）；`pip install .` 脱离源码仓开箱即用 | `--human` · `pip install .` |
| **跨环境接入** | Skill + CLI + 纯标准库 MCP stdio server；任何 harness 都调用同一确定性内核 | `integrate` |

![review-change 沙盒评审演示](docs/assets/review-change-demo.gif)

*`review-change`：采集改动 → 临时副本真基线测试 → 规则裁决 → 语义报告；不是“看完 diff 凭感觉 approve”。*

## 工作方式

```mermaid
flowchart TB
    U["你的项目 / 改动"] --> P["precheck / scan / deepchecks<br/>只读确定性线索"]
    P --> H["宿主 AI 按 AGENTS.md 取证"]
    H --> F["acceptance 冻结标准<br/>evalset 固定样本"]
    F --> E["evidence.jsonl + scoring.json"]
    E --> S["auditkit score / validate<br/>A 工程成熟度 · B 产出符合度 · C 工程适配度"]
    S --> R["report.md + findings.json"]
    R -->|用户明确授权| I["IMPLEMENT<br/>authorize · baseline · plan"]
    I --> V["review-change verify<br/>临时副本 before / after 测试"]
    V --> C["findings 非作者独立复核<br/>closed_by_review"]
    R --> T["零基础教学 / opensource 安全开源"]
```

- **A** 工程成熟度（需求、架构、数据、可靠性、测试、安全、可观测、运维、文档、资源效率）；
- **B** 产出符合度（先冻结准则与样本，再按真实产物判 `pass / partial / fail / unknown`，不把“程序跑通”当“产出合格”）；
- **C** 工程适配度（100 − OE 过度工程化扣分 − UG 欠工程化扣分；每笔都过五问、要证据并被反驳检查）；
- **S** 综合参考分（默认 0.40A + 0.45B + 0.15C；轻量工具预设 35/50/15），A/B/C 任何时候必须并列，任一 <60 或极差 ≥30 自动警示。

## 证据底座与质量

- **证据不伪造**：E0 文档声明最高只到 L1，E1 代码/配置最高 L2，E2 可重复测试/静态检查与 E3 真实产物最高 L3，E4 持续业务效果才可到 L4；没证据写未验证，覆盖不足不冒充完整审计。
- **独立复核与反手改**：findings 关单必须非作者复核；B 类产出等级/证据由 `evaluate` 原始结果复算并绑定，手改会被拒绝；独立性分档如实披露。
- **确定性改动门禁**：`review-change` 在临时 before/after 副本里用真基线跑测试，按路径/密钥/测试削弱/回归/架构冲击给出 PASS / FAIL / BLOCKED；`adjudicate` 不接收调用方 verdict，未验证或命令没跑出测试时 fail-closed。
- **公开可核验**：CI 在 Ubuntu/Windows × Python 3.12/3.14 四矩阵运行全量测试；16 个真实开源改动基准（含 `test_tamper` AST 假断言与 `gate_tamper` 闸门屏蔽）、公开运行记录与未完成项见 [`CHANGELOG.md`](CHANGELOG.md)、[`bench/real-world/README.md`](bench/real-world/README.md)、[`docs/外部评审与回应.md`](docs/外部评审与回应.md)。

## 威胁模型与诚实边界

| 风险 / 能力边界 | 现行硬防线（确定性代码层） | 坦白承认的上限 |
|---|---|---|
| **间接提示注入**（被审代码/注释藏恶意指令） | `injection-scan` 检出覆盖指令/零宽/BiDi/Unicode Tag/ANSI（只告警不阻断，防一键 DoS）；`untrusted.py` 清理隐写控制符并用随机 nonce 包裹 diff/proposal 摘要与 MCP 返回文本 | 只要大模型在同一上下文读取代码，分隔符不能提供 100% 语义免疫；真正硬隔离靠只读哈希、白名单、`score` 复算与受保护 CI `change-gate` |
| **假测试与语义敷衍** | Python `ast` + JS/TS/Go/Rust 词法防篡改拦永真断言、吞错/`suppress`、空壳、提前 `return`、模块级 `pytestmark` 跳过、空 `parametrize`、跨函数断言洗白与套件萎缩；可选 `--check-mutants` 抓 diff 级 0/N 杀死 | 静态 syntax/AST 无法单靠语法判定所有业务语义；`--check-mutants` 目前仅覆盖 Python 非测试改动行且默认按需启用；最终“有没有验到真价值”仍靠冻结验收 + 独立复核 |
| **宿主凭据与本地篡改** | 子进程测试/探针仅透传最小环境变量白名单（剥离 `*KEY*/*TOKEN*/*SECRET*` 等）；`deliverable-check` 拒绝探测疑似凭据文件；`frozen_hash`/`runtime_excludes`/P0 关单均 fail-closed | 本机拥有写权限的宿主 AI 仍可能离线重算本地 JSON；**防篡改终极边界必须放在受保护的 GitHub Actions CI + 分支保护（`enforce_admins=true`）** |

## 语言与检测深度边界

| 语言 | 测试防篡改与检测深度（确定性代码层） | 未覆盖 / 限制 |
|---|---|---|
| **Python** | 最深：完整 `ast`（永真断言、吞错/`suppress`、空壳、提前 `return`、模块级 `pytestmark`、空 `parametrize`、跨函数断言洗白）+ 可选 `--check-mutants` diff 级变异测试（`AIAUD016`） | 变异测试默认按需开启，仅覆盖非测试 `.py` 改动行，上限 8/20 个变异体 |
| **JS / TS / Go / Rust** | 词法 + 花括号级（`change_lex_tamper.py`）：`skip`/忽略标记、空函数体、吞错、提前 `return`、JS/Rust 常见永真断言、`git mv` 删除测试与套件萎缩、闸门配置改动 | 无完整 AST 与变异测试；复杂语义重写仍需沙盒测试与人工/独立复核 |
| **Java / C# 等其他语言** | 行级正则匹配（`@Test`/`@Disabled`/`@Ignore`/断言计数增减）、测试文件删改重命名、闸门配置与（若测试器输出计数时的）套件萎缩检测 | 无 AST、无花括号级空壳/吞错分析、无变异测试 |

## 已从 v2.0+ 永久移除的旧功能

切勿把旧版本或历史文档里的能力想成 `v2.1.0` 必然还有：

| 已移除功能（v1.x） | 现状与替代方案 |
|---|---|
| `intake` / `patrol` 联网知识摄入与巡检 | **永久移除**（9 模块 + 2 测试 + 清单文档）；规则更新改由人工提交 PR 审核 |
| `selfgap` 内部缺口工单系统 | **永久移除**（6 模块 + 2 测试）；改用 GitHub Issue / PR 追踪自身缺陷 |
| `sonar` / `hotspots` / `review-change external-review` | **永久移除**（3 模块 + 2 测试 + 竞品首版文档）；专注自有确定性沙盒与门禁 |
| 老合成 12 场景 `bench`、`bench/ocr-signal-pilot/`、`housekeeping` | **永久移除**（6 模块 + 1 测试）；基准已收敛为真实开源改动 `bench/real-world/` |

> **历史快照声明**：[`CHANGELOG.md`](CHANGELOG.md)、[`docs/外部评审与回应.md`](docs/外部评审与回应.md)、[`docs/四条主闭环复验.md`](docs/四条主闭环复验.md)、[`docs/实现记录.md`](docs/实现记录.md) 以及上表「380 通过」自审记录均属对应版本的历史快照，**不代表现行功能清单**。`v2.1.0` 现行能力严格以本页与 [`AGENTS.md`](AGENTS.md) 为准。

## 明确不做什么

- 不是 AI 安全审计 / 网络安全审计 / 渗透测试 / 合规认证；密钥、路径、注入线索检查只是工程安全底线。
- 不是 Agent runtime 或通用 Agent Harness：不运行、编排或托管 Agent，也不采集 Agent 轨迹；自身作为 Skill / CLI / MCP / GitHub Action 被宿主 harness 调用，`agent_practice` / `agentchecks` 只提供只读线索。
- 不替用户自动决定改代码或自动合并；不自动抓网页改规则；不自动把私有项目公开。
- 不宣称 A/B/C/S 主观评分已被人工金标准认证；不宣称任何扫描器能保证开源零泄漏。
- 不建 Web 控制台、数据库、消息队列、向量库、付费模型调用；核心确定性工具只用 Python 标准库。

## 文档地图

| 想了解 | 看这里 |
|---|---|
| 执行规程与硬约束 | [`AGENTS.md`](AGENTS.md) |
| 全部命令、参数与数据格式 | [`docs/命令参考.md`](docs/命令参考.md) |
| 专项流程（编码 Agent 护栏、验收、授权实施、教学/增量、跨环境） | [`docs/专项规程.md`](docs/专项规程.md) |
| 架构设计与取舍 | [`docs/架构设计报告.md`](docs/架构设计报告.md) · [`PROJECT.md`](PROJECT.md) |
| 真实案例 | [`docs/案例-下载目录整理器.md`](docs/案例-下载目录整理器.md) · [`docs/案例-真实项目审计.md`](docs/案例-真实项目审计.md) |
| Agent / Harness 只读自检清单 | [`docs/Agent-Harness自检清单.md`](docs/Agent-Harness自检清单.md) |
| 改动评审与 SARIF / GitHub Action | [`docs/SARIF与GitHubAction.md`](docs/SARIF与GitHubAction.md) |
| 零基础 AI 工程化大白话速查手册（67 词） | [`docs/零基础AI工程化手册.md`](docs/零基础AI工程化手册.md) |
| 外部评审与回应 | [`docs/外部评审与回应.md`](docs/外部评审与回应.md) |
| 版本与变更记录 | [`CHANGELOG.md`](CHANGELOG.md) |

## 开发与验证

```bash
python -m pip install pytest pytest-xdist   # 与 CI 相同的测试运行器
python -m pytest -q                        # 全量测试
python tools/auditkit.py opensource         # 开源发布只读演练，不应有 blocking
```

- 贡献流程与 PR 约定：[`CONTRIBUTING.md`](CONTRIBUTING.md)
- 安全问题私下报告：[`SECURITY.md`](SECURITY.md)
- 许可证：[`MIT`](LICENSE)

<p align="center"><sub>给项目补工程化，不是给项目加负担。如果 ai-audit 对你有帮助，欢迎 Star、Issue 或 PR。</sub></p>
