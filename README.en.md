<div align="center">
  <img src="docs/assets/banner.svg" alt="ai-audit — Evidence-driven engineering audit for AI-built projects" width="100%">
</div>

<p align="center">
  <b>English</b> · <a href="README.md">简体中文</a>
</p>

<p align="center">
  <a href="https://github.com/jinke-dev/ai-audit/actions/workflows/ci.yml"><img src="https://github.com/jinke-dev/ai-audit/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="https://github.com/jinke-dev/ai-audit/releases/latest"><img src="https://img.shields.io/github/v/release/jinke-dev/ai-audit?label=release" alt="Latest release"></a>
  <a href="LICENSE"><img src="https://img.shields.io/github/license/jinke-dev/ai-audit" alt="MIT License"></a>
  <img src="https://img.shields.io/badge/Python-3.12%2B-3776AB?logo=python&logoColor=white" alt="Python 3.12+">
  <img src="https://img.shields.io/badge/interface-Skill%20%C2%B7%20CLI%20%C2%B7%20MCP-6366f1" alt="Skill · CLI · MCP">
</p>

<h1 align="center">ai-audit</h1>

<p align="center"><b>In plain words: an incorruptible supervisor + deliverable inspector + jargon translator for coding AIs.</b><br>
Turn “it works, but nobody dares to change it” into a project you can verify, maintain and deliver.</p>

> **Core vs. host AI boundary (no misunderstandings):**
> - **`auditkit` core:** **0 LLM calls, 0 API keys, pure Python stdlib** — deterministic gates, sandboxed recomputation, deliverable checks, glossary lookup/translation and sanitization.
> - **Host AI (Claude Code / Codex / Gemini, etc.):** gathers evidence and makes qualitative judgments per [`AGENTS.md`](AGENTS.md), but **cannot bypass** `auditkit` hard gates, frozen hashes or test recomputation.
>
> **Who is it for?** Small tools, automations, content/data pipelines and agent workflows built with AI coding assistants, low-code tools or ad-hoc scripts. They already work, but depend on one machine or one person, lack tests or documentation, and their output cannot be reproduced. It also fits ordinary teams doing engineering audits and change reviews.
>
> **What it is not:** an AI security audit, penetration test, vulnerability scanner or compliance certification. It will never force a microservice, database, queue or heavy process onto a small project.

## At a glance

| | |
|---|---|
| **What** | Evidence-driven engineering audit and minimal-change system; deterministic Guard + Review + Score rails for both strong and weak AIs; read-only by default, code changes require explicit user authorization |
| **Interfaces** | Agent Skill · CLI (`auditkit`) · pure-stdlib MCP stdio server · GitHub Action |
| **Three scores** | **A** engineering maturity / **B** deliverable fit / **C** engineering fit (over-engineering + under-engineering); always shown side by side, composite score is only a reference |
| **Evidence** | E0 documentation → E1 code/config → E2 repeatable checks → E3 real deliverables → E4 sustained production outcomes; “unknown” is written as unknown |
| **Loops** | audit → minimal change → verify; beginner-friendly AI engineering learning; private project → safe open-source |
| **Runtime** | Python 3.12+; zero third-party runtime deps; standalone `pip install .` ships bundled glossary/rubric/templates |
| **Version** | `v2.1.0` · [CHANGELOG](CHANGELOG.md) · [Release](https://github.com/jinke-dev/ai-audit/releases/latest) |
| **CI** | Ubuntu / Windows × Python 3.12 / 3.14 full test matrix + read-only open-source self-check |

## Why not another AI code review?

| Typical AI review | ai-audit |
|---|---|
| Suggestions based on vibes, hard to audit | Every claim is bound to an evidence tier and file/line location in `evidence.jsonl` |
| One-shot comments | Acceptance criteria and fixed samples (B score) are frozen first and recomputed by `evaluate --apply` |
| “Trust me, the fix is safe” | `review-change` runs before/after tests on the real baseline in a temporary sandbox; regressions, scope violations, secrets, test weakening/`skip` additions, Python AST tautology/swallowed-assert/empty-test checks, gate-config edits, blanket lint disables and non-red new tests (`--check-new-tests-fail`) are hard gates |
| Anyone can close a finding | Findings need a non-author independent review (`closed_by_review`); self-check does not count |
| Chase buzzwords, add frameworks | Read-only by default; five-question refutation; explicitly lists what should stay unchanged; no over-engineering |
| Make the project heavier | Fix only what is necessary; zero third-party runtime dependencies in the core flow |

## Three focused loops

```mermaid
flowchart LR
    A["1. Audit → minimal change → verify"] --> B["2. Beginner AI engineering learning<br/>decode jargon, question AI, stay in control"]
    B --> C["3. Private project → safe open-source<br/>sanitize / rescan / human approval"]
    A -.-> E["Evidence foundation<br/>E0–E4 · L0–L4 · independent review · review-change AST"]
    B -.-> E
    C -.-> E
```

1. **Engineering audit → minimal change → verification.** The host AI follows [`AGENTS.md`](AGENTS.md), establishes facts and real deliverables, and scores A/B/C separately. AUDIT is read-only by default; IMPLEMENT requires explicit authorization, scope guards, backup/rollback and before/after verification.
2. **Beginner-friendly AI engineering learning (on demand).** Built for non-engineers and non-English speakers: **67 sourced terms across 6 stages** with phonetic pronunciation hints, everyday analogies, typical AI jargon quotes, anti-BS questions, self-check quizzes, a 0-token jargon translator (`auditkit learn translate`), MCP `explain_terms`, and offline handbook [`docs/零基础AI工程化手册.md`](docs/零基础AI工程化手册.md).
3. **Private project → safe open-source.** `auditkit opensource` is a dry run by default; `--apply` sanitizes, rescans and refuses to publish dirty output without importing private git history.

> v2.0+ intentionally removed four off-core subsystems; see “[Removed in v2.0+](#removed-in-v20)” below — do not assume features mentioned in older docs still exist.

## Cases and data

Public summaries of two real audits (project names and business identifiers anonymized; raw audit archives under `audits/<slug>/` are not published):

| Case | Scale | A / B / C / S | Coverage and evidence | Outcome |
|---|---|---|---|---|
| An e-commerce product-selection automation workflow (anonymized; 8 rounds of audit + authorized fixes + independent review) | ~690 production modules, 2,770 offline tests, 12-step gate | 69.5 / 68.5 / 95.0 / 72.9 (high-risk preset 45/40/15) | A 69/69 items; B 10/10 criteria, 4/4 samples; 100 evidence entries (E0 2 / E1 18 / E2 56 / E3 24) | 21 findings all closed or fixed, 0 open P0/P1/P2; 84 oversized files split to 0; untested targets 67→0; B 58.3→68.5 |
| ai-audit self-audit (dogfooding) | 46 checks, 6 acceptance criteria | 75.0 / 75.0 / 100.0 / 78.8 (lightweight preset 35/50/15) | A 46/46 items; B 6/6 criteria, 5 fresh samples | 18 findings; 0 open P0/P1/P2; 4-matrix CI green (380 passed / 1 skipped, historical v1.x pre-slimming snapshot); first pass 73.6 → 78.8 |

Full process, scoring rules, independent review and limits: [`docs/案例-真实项目审计.md`](docs/案例-真实项目审计.md) (Chinese). Minimal-change walkthrough: [`docs/案例-下载目录整理器.md`](docs/案例-下载目录整理器.md).

## Quick start (10-second live demo + zero-dep install)

```bash
git clone https://github.com/jinke-dev/ai-audit.git
cd ai-audit

python examples/catch-ai-cheating-demo/run_demo.py   # 10s: watch 5 AI cheating/slop traps (incl. AST tautology & mutation check) caught with 0 tokens
pip install .                                        # zero runtime deps; bundles rubric/templates/67-term glossary

python tools/auditkit.py learn path                                                                  # 6-stage learning path
python tools/auditkit.py learn translate --text "Added mocks, ran regression tests, opening PR to CI" # decode jargon (0 tokens)
python tools/auditkit.py precheck --target /path/to/your-project --human                              # readable summary
python tools/auditkit.py deliverable-check --dir /path/to/outputs --human                             # deterministic deliverable check
python tools/auditkit.py acceptance --slug my-project --must "Every output cites real sources" --must "No placeholders" --only-custom
python tools/auditkit.py review-change collect --target /path/to/your-project --goal "Fix export" --human
python tools/auditkit.py review-change verify --cr-id <cr_id> --command "python -m pytest -q" --check-new-tests-fail --approve <confirmer>
python tools/auditkit.py review-change adjudicate --cr-id <cr_id> --human  # 0=PASS 1=FAIL 2=BLOCKED
```

Then send this to your coding agent (Claude Code, Codex, Cursor, Gemini CLI, Kimi, MiniMax Code, WorkBuddy, ZCode, etc.):

> Use ai-audit to audit this project — don't change it yet. Give me an engineering health check, the minimal necessary changes, and what should stay as is.

Or use the CLI directly:

```bash
python tools/auditkit.py scan       --target /path/to/project --slug my-project
python tools/auditkit.py flags      --slug my-project
python tools/auditkit.py acceptance --slug my-project
python tools/auditkit.py deepchecks --slug my-project --target /path/to/project
python tools/auditkit.py checklist  --slug my-project
# The host AI gathers evidence and writes evidence/scoring/report; bind real deliverables with evaluate
python tools/auditkit.py score      --slug my-project
python tools/auditkit.py validate   --slug my-project
python tools/auditkit.py round      --slug my-project --save --note "round 1"
```

> **Built for both strong and weak AIs**: since v1.20, `skills/ai-audit/SKILL.md` uses progressive disclosure (minimal core Skill; advanced commands and the independent-reviewer prompt load on demand under `references/`).
>
> All artifacts stay in ai-audit's own `audits/<slug>/`; the audited project directory is always read-only.

## Core capabilities

| Module | What you get | Entry points |
|---|---|---|
| **Engineering audit** | Project profile, applicability flags, itemized checklist, evidence tiers (E0–E4 → L0–L4), A/B/C/S scoring, 18-section report | `scan` · `flags` · `checklist` · `score` · `validate` |
| **Deep checks** | God files / oversized modules / function complexity, duplicate code / mechanical split / dead-code clues, delivery index, sibling deliverable consistency, documented commands executed for real | `deepchecks` |
| **Agent engineering practice clues** | 12 read-only cue families: tool_contract, bounded_loop, trajectory_eval, eval_isolation, memory_governance, human_approval, deterministic_gate, plus architecture_fitness, actionable_feedback, harnessability, multi_trial_eval, grader_calibration | `deepchecks` → `agent_practice` |
| **Coding-agent guardrails** | Instruction file size, `.claude/settings*.json` allow/deny, hook script refs, CI PR triggers, CODEOWNERS; since v1.17 also MCP config and Skill script reference clues | `agentchecks` |
| **Deliverable acceptance (B score)** | Frozen criteria (including `--must`/`--checklist`/`--only-custom`) and boundary samples, 1-command `deliverable-check`, `evaluate --apply` write-back | `acceptance` · `deliverable-check` · `evalset` · `evaluate` |
| **Change review** | Hard gates for paths/secrets/test weakening/scope, `git mv` rename guards, suite-shrink detection; Python AST + JS/TS/Go/Rust lexical anti-tamper & opt-in `--check-mutants`; real-baseline sandbox tests; 16 SARIF rules (`AIAUD001–AIAUD016`) | `review-change` · `ai_bridge.py` · MCP |
| **Beginner learning engine** | 67 sourced terms in 6 stages (phonetics, analogies, anti-BS questions, quizzes), jargon translator & offline handbook | `learn` · `teaching` · `glossary` · MCP `explain_terms` |
| **Safe open-source** | Dry run → staging sanitize/rescan; never imports private history, never publishes automatically | `opensource` |
| **Readable output & standalone install** | `--human` summary mode (JSON remains default); standalone `pip install .` works outside repo clone | `--human` · `pip install .` |
| **Cross-harness access** | Skill + CLI + pure-stdlib MCP stdio server; every harness calls the same deterministic core | `integrate` |

![review-change sandbox review demo](docs/assets/review-change-demo.gif)

*`review-change`: collect a change → run before/after tests in a temporary sandbox → rule verdict → semantic report. It is not “look at the diff and approve by feeling”.*

## How it works

```mermaid
flowchart TB
    U["Your project / change"] --> P["precheck / scan / deepchecks<br/>read-only deterministic clues"]
    P --> H["Host AI gathers evidence per AGENTS.md"]
    H --> F["acceptance: freeze criteria<br/>evalset: fix samples"]
    F --> E["evidence.jsonl + scoring.json"]
    E --> S["auditkit score / validate<br/>A maturity · B deliverable fit · C engineering fit"]
    S --> R["report.md + findings.json"]
    R -->|explicit user authorization| I["IMPLEMENT<br/>authorize · baseline · plan"]
    I --> V["review-change verify<br/>before / after tests in a sandbox"]
    V --> C["Non-author review closes findings<br/>closed_by_review"]
    R --> T["Beginner learning / opensource"]
```

- **A** engineering maturity (requirements, architecture, data, reliability, tests, security, observability, ops, docs, resource efficiency);
- **B** deliverable fit (freeze criteria and samples first; judge real deliverables as `pass / partial / fail / unknown`; “the program runs” is not “the deliverable is good”);
- **C** engineering fit (100 − over-engineering deduction − under-engineering deduction; every deduction answers five questions, cites evidence and survives refutation);
- **S** composite reference score (default 0.40A + 0.45B + 0.15C; lightweight tools preset 35/50/15). A/B/C are always shown together, with warnings when any score <60 or the gap is ≥30.

## Evidence and quality

- **Evidence, not vibes.** E0 docs cap at L1, E1 code/config at L2, E2 repeatable checks and E3 real deliverables at L3, E4 sustained production outcomes at L4. Missing evidence is reported as unknown; low coverage is not passed off as a complete audit.
- **Independent review and tamper resistance.** Findings require a non-author review to close; B-score levels and evidence are recomputed and bound from `evaluate` output, so manual edits are rejected; independence levels are disclosed.
- **Deterministic change gates.** `review-change` runs tests on the real baseline in a temporary before/after copy and returns PASS / FAIL / BLOCKED on scope, secrets, test weakening, regressions and architecture impact. `adjudicate` never accepts a caller verdict; missing verification fails closed.
- **Publicly checkable.** CI runs the full suite on Ubuntu/Windows × Python 3.12/3.14; 16 real-world open-source change benchmarks (including `test_tamper` AST tautology and `gate_tamper` lint-disable + skip), run records and unfinished items live in [`CHANGELOG.md`](CHANGELOG.md), [`bench/real-world/README.md`](bench/real-world/README.md) and [`docs/外部评审与回应.md`](docs/外部评审与回应.md).

## Threat model & honest limits

| Risk / Boundary | Deterministic enforcement today | Honest limit |
|---|---|---|
| **Indirect prompt injection** (malicious instructions in target code/comments) | `injection-scan` logs cues (override phrases, zero-width, BiDi, Unicode Tag, ANSI) without turning them into a DoS switch; `untrusted.py` strips hidden control/tag chars and wraps framed previews with random nonces; MCP sanitizes returned strings | Delimiters reduce confusion, not semantic susceptibility inside a shared LLM context. Real enforcement lives in action-layer gates (read-only hashes, `authorization.json`, `score` recomputation, protected CI `change-gate`) |
| **Fake & shallow tests** | Python `ast` + JS/TS/Go/Rust lexical anti-tamper catch tautologies, swallowed asserts/`contextlib.suppress`, empty bodies, early `return`, `pytestmark` skips, empty `parametrize`, cross-function laundering, `git mv` test moves, and silent suite shrinkage; opt-in `--check-mutants` catches 0/N killed diff-scoped Python mutants | Static syntax checks cannot prove business semantics on their own. Mutation testing is opt-in and Python-only today; final value proof requires frozen acceptance criteria + independent review |
| **Host secrets & local tampering** | Subprocess test/probe runs scrub host env vars to a minimal allowlist (stripping `*KEY*/*TOKEN*/*SECRET*`, etc.); `deliverable-check` blocks credential-like filenames before reading bytes; `frozen_hash`, `runtime_excludes`, and P0 close gates fail closed | Any process with full local write access can still rewrite unsigned local `audits/` files. Tamper-proof enforcement belongs in protected GitHub Actions CI with branch protection (`enforce_admins=true`) |

## Language & detection depth boundaries

| Language | Deterministic anti-tamper depth today | Not covered / limit |
|---|---|---|
| **Python** | Deepest: full `ast` (tautologies, swallowed asserts/`suppress`, empty bodies, early `return`, `pytestmark` skips, empty `parametrize`, cross-function laundering) + opt-in diff-scoped `--check-mutants` (`AIAUD016`) | Mutation testing is opt-in, Python non-test changed lines only, capped at 8/20 mutants |
| **JS / TS / Go / Rust** | Lexical + brace-level (`change_lex_tamper.py`): skips/ignores, empty bodies, swallowed asserts, early `return`, JS/Rust tautologies, `git mv` test deletion, suite shrinkage, gate-config edits | No full AST or mutation testing; complex semantic rewrites still need sandbox tests + independent review |
| **Java / C# / others** | Line-level regex (`@Test`/`@Disabled`/`@Ignore`/assertion count delta), test deletion/rename, gate-config edits, and suite shrinkage when the runner reports counts | No AST, no brace-level empty/swallow analysis, no mutation testing |

## Removed in v2.0+

Do **not** assume capabilities from older releases or historical docs still exist in `v2.1.0`:

| Removed v1.x feature | Status & replacement |
|---|---|
| `intake` / `patrol` web knowledge ingestion | **Permanently removed** (9 modules + 2 tests + source list doc); rule updates now go through reviewed PRs |
| `selfgap` internal gap ticket tracker | **Permanently removed** (6 modules + 2 tests); use GitHub Issues / PRs instead |
| `sonar` / `hotspots` / `review-change external-review` | **Permanently removed** (3 modules + 2 tests + adoption doc); focused on built-in deterministic sandbox & gates |
| Legacy 12-case synthetic `bench`, `bench/ocr-signal-pilot/`, `housekeeping` | **Permanently removed** (6 modules + 1 test); replaced by real open-source `bench/real-world/` |

> **Historical snapshot notice:** [`CHANGELOG.md`](CHANGELOG.md), [`docs/外部评审与回应.md`](docs/外部评审与回应.md), [`docs/四条主闭环复验.md`](docs/四条主闭环复验.md), [`docs/实现记录.md`](docs/实现记录.md), and the “380 passed” self-audit row above are historical point-in-time snapshots — **not** the current feature list. Current `v2.1.0` capabilities are defined strictly by this page and [`AGENTS.md`](AGENTS.md).

## Explicit non-goals

- Not an AI security audit, network security audit, penetration test or compliance certification; secret/path/injection clues are only an engineering baseline.
- Not an agent runtime or general-purpose agent harness: it does not run, orchestrate or host agents, nor collect agent trajectories. It is invoked by a host harness as a Skill / CLI / MCP / GitHub Action, while `agent_practice` / `agentchecks` provide read-only clues only.
- Never decides to change code, merge, rewrite rules from web pages, or open-source a private project on its own.
- Does not claim A/B/C/S scores are certified against a human gold standard, nor that any scanner guarantees zero leakage.
- No web console, database, message queue, vector store or paid-model calls; the deterministic core uses only the Python standard library.

## Documentation map

| Topic | Where |
|---|---|
| Execution rules and hard constraints | [`AGENTS.md`](AGENTS.md) |
| All commands, parameters and data formats | [`docs/命令参考.md`](docs/命令参考.md) |
| Specialized workflows (coding-agent guardrails, acceptance, authorized implementation, teaching/incremental, cross-environment) | [`docs/专项规程.md`](docs/专项规程.md) |
| Architecture and trade-offs | [`docs/架构设计报告.md`](docs/架构设计报告.md) · [`PROJECT.md`](PROJECT.md) |
| Worked case studies | [`docs/案例-下载目录整理器.md`](docs/案例-下载目录整理器.md) · [`docs/案例-真实项目审计.md`](docs/案例-真实项目审计.md) |
| Agent / Harness read-only self-check checklist | [`docs/Agent-Harness自检清单.md`](docs/Agent-Harness自检清单.md) |
| Change review, SARIF and GitHub Action | [`docs/SARIF与GitHubAction.md`](docs/SARIF与GitHubAction.md) |
| Beginner AI engineering handbook (67 terms, Chinese) | [`docs/零基础AI工程化手册.md`](docs/零基础AI工程化手册.md) |
| External reviews and responses | [`docs/外部评审与回应.md`](docs/外部评审与回应.md) |
| Releases and changelog | [`CHANGELOG.md`](CHANGELOG.md) |

Most deep documentation is currently Chinese-first; issues and PRs in English are welcome.

## Development and checks

```bash
python -m pip install pytest pytest-xdist   # same test runner as CI
python -m pytest -q                        # full test suite
python tools/auditkit.py opensource         # read-only open-source dry run; must have no blocking findings
```

- Contributing guide and PR conventions: [`CONTRIBUTING.md`](CONTRIBUTING.md)
- Report security issues privately: [`SECURITY.md`](SECURITY.md)
- License: [`MIT`](LICENSE)

<p align="center"><sub>Give a project engineering discipline — not extra weight. If ai-audit helps, Star, open an Issue or send a PR.</sub></p>
