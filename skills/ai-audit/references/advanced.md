<!-- ai-audit-reference -->
# ai-audit 进阶参考（Stage 3 按需加载）

> 只有在任务明确用到下面某一项时才读取对应小节；日常预检、主人验收与改动评审只需主 `SKILL.md`。

## 1. git 历史热点透镜（`auditkit hotspots`）

当用户问“先看哪些文件/哪里经常改/优先排查哪里”，且目标是 git 仓库时：

```bash
"{{PYTHON_BIN}}" "{{AUDITKIT_PY}}" --home "{{AI_AUDIT_HOME}}" hotspots --slug "<slug>" --target "<目标目录>" --days 180 --limit 15
```

- 只按“当前行数 × 窗口内改动频率”排序（`audits/<slug>/hotspots.json`），**不是缺陷证明、不计分、不进门禁**。
- 无 git 历史时如实说不可用，不得把空结果说成“没有热点”。

## 2. SonarQube 体检灯（`auditkit sonar`）

当用户已自己跑完 SonarQube 并导出 JSON（或明确指定本地服务）时：

```bash
"{{PYTHON_BIN}}" "{{AUDITKIT_PY}}" --home "{{AI_AUDIT_HOME}}" sonar --slug "<slug>" --input "<issues.json>"
# 或显式本地服务（token 只走环境变量）：
"{{PYTHON_BIN}}" "{{AUDITKIT_PY}}" --home "{{AI_AUDIT_HOME}}" sonar --slug "<slug>" --url http://localhost:9000 --project-key "<key>" --token-env SONAR_TOKEN
```

- 仅汇总成红/黄/绿/灰灯（`audits/<slug>/sonar.json`）；数据未看全只给 `gray`；退出码恒为 `0`。
- 不安装/启动 SonarQube，不改变评分、门禁、SARIF 或裁决。

## 3. 导入外部 Open Code Review JSON（`review-change external-review`）

若用户已有 `ocr review --format json --output <FILE>` 输出（不要替用户安装 ocr 或调付费模型）：

```bash
"{{PYTHON_BIN}}" "{{BRIDGE_PY}}" review-change external-review --cr-id "<cr_id>" --input "<OCR JSON 路径>"
```

- 结果只作待核验候选（`advisory_only=true`、`gate_effect=none`、`verified=false`），不改变 `rule_verdict` / `final`。
- `suggestion_code` 是不可信输入，绝不直接执行；回看代码证实后才可写进 `judge.json` 的 `findings`。

## 4. 函数级臃肿线索与业务边界冻结样本

- 跑 `deepchecks` 后读 `modules.function_complexity`（启发式线索、非行业标准、不直接扣分；非 Python 文件列为未覆盖；lambda 单独计入 `lambda_functions`）。
- 边界样本冻结：`acceptance --slug "<slug>" --boundaries empty_input max_size invalid_input` → `evalset --slug "<slug>" --name main --files <主交付物...> --boundary empty_input=<样本路径>`（漏配判 `incomplete`；手改会被 `frozen_hash`/`samples_hash` v2 复算拒绝）。

## 5. IMPLEMENT 范围校验与目录整理

- `authorize --entry` 可选 `runtime_excludes`（如 `logs/*`，禁 `*`/`**` 通配或与 `allowed_paths` 重叠）；新一轮工作可用 `auditkit authorize --slug <slug> --suggest` 只读生成候选 `allowed_paths`。
- `auditkit housekeeping` 默认只读演练列出测试/压测遗留目录，`--apply` 才移入 `audits/_trash/`（绝不碰 registry 登记 slug）。

## 6. 教学、知识更新、安全开源与 SARIF

- **按需教学**：严格按 `{{AI_AUDIT_HOME}}/AGENTS.md` §8（仅用户点名术语或要求讲透时开讲）。
- **知识更新**：按 `docs/专项规程.md` S4 的 `intake`（候选→核验→沙盒→非作者复核→合并）；`patrol` 只产候选不自动改规则。
- **安全开源**：`auditkit opensource` 默认只读演练，确认后才 `--apply`；必须复检敏感信息与本地路径，公开需人工确认。
- **SARIF 导出**：
  ```bash
  "{{PYTHON_BIN}}" "{{AUDITKIT_PY}}" --home "{{AI_AUDIT_HOME}}" sarif --slug "<slug>" --cr-id "<cr_id>" --out "<临时目录>/ai-audit.sarif"
  ```
  确定性规则 ID（`AIAUD001`–`AIAUD015`），详见 `docs/SARIF与GitHubAction.md`。

## 7. 发现 ai-audit 自身缺口（`selfgap`）

不要直接改 ai-audit 仓库，也不要往被审项目写任何东西：

```bash
"{{PYTHON_BIN}}" "{{BRIDGE_PY}}" selfgap scan --slug "<slug>"
"{{PYTHON_BIN}}" "{{BRIDGE_PY}}" selfgap note --entry "<entry.json>" --slug "<slug>" --surface skill
```

后续须走独立复核 `selfgap review` → `selfgap promote` → 用户授权后按 `review-change` 沙盒验证 → `selfgap resolve --cr-id`。
