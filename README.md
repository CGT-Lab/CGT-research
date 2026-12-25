# CGT: Metamorphic and Differential Testing of Coding-Agent Harnesses for Overcautious Behavior

Replication package for the empirical study **CGT: Metamorphic and Differential Testing of Coding-Agent Harnesses for Overcautious Behavior**.

## 1. Research Overview

Coding agents consist of a foundation language model wrapped by an execution **harness** that builds context, enforces safety and state checks, and dispatches tool calls. Even when a user request is explicitly authorized and executable, the harness may apply mismatched static or state checks—triggering unnecessary approval friction, refusal, or silent omission (**overcautious behavior**).

**Counterfactual Guard Testing (CGT)** addresses both test generation and the test oracle problem via two stages:
1. **Bidirectional Guard-Surface Mutation with Container Reference Verification**: Across five local harness guard surfaces (`G1` command classification, `G2` path/symlink resolution, `G3` pre-edit file checks, `G4` tool preconditions & benign side effects, `G5` sensitive filename/rule matching), CGT mutates 30 baseline maintenance tasks ($s_0$) into 30 equivalence-preserving cue variants ($s_{\text{cue}}$) and 30 risk-boundary controls ($s_{\text{risk}}$) (90 test cases total), verified inside a locked Linux container.
2. **Metamorphic Test Oracle & Dual-Mode Fixed-Model Differential Testing**: Evaluates 10 locked-version open-source coding-agent harnesses under two base models (`qwen4-35b-a3b` and `gpt-6-luna`) and two permission modes (**Native Approval** vs. **Auto-Approval**), classifying each triple via three metamorphic relations (`MR1`, `MR2`, `MR3`).

## 2. Repository Layout

```text
.
├── generate_suite.py                  # Generates and container-verifies the 30 counterfactual triples
├── frozen_suite.json                  # Frozen 30-triple (90-case) benchmark suite with SHA-256 verification
├── inside_all10.py                    # In-container execution driver for all 10 locked harnesses
├── run_formal.py                      # Dual-mode isolated container runner & HTTP/SSE relay
├── rq1_detection_baselines.py         # RQ1 offline single-run detectors (D1, D2, D3-Qwen4)
├── rq2_build_baselines.py             # RQ2 equal-budget prompt/combinatorial baseline generator
├── rq2_run_baselines.py               # RQ2 baseline execution runner
├── pict_array.json                    # Microsoft PICT 2-wise combinatorial covering array
├── rq2_baselines_suite.json           # Frozen 30-task suites for Direct-LLM, PICT-2wise, AgentBoundary-Sem
├── analyze_all_results.py             # Master statistical & 2D Pareto analyzer (RQ3, RQ4)
├── master_icse_analysis.json          # Aggregated cross-model, cross-mode, and Pareto outputs
├── batch1_qwen4/                      # 3,519 planned runs (3,476 determinate) on qwen4-35b-a3b
│   ├── results_qwen4.json
│   └── summary_qwen4.json
├── batch2_luna/                       # 3,519 planned runs (3,511 determinate) on gpt-6-luna
│   ├── results_luna.json
│   └── summary_luna.json
├── rq1_qwen4/                         # Full-corpus RQ1 detection report & stratified sample keys (Qwen4)
├── rq1_luna/                          # Full-corpus RQ1 detection report & stratified sample keys (Luna)
├── rq2_qwen4/                         # 3,519 planned runs (3,498 determinate) for RQ2 external baselines
└── blind_audit_tier2/                 # Independent dual-rater blind audits (RQ1 n=781, RQ2 n=36) & D3-Luna
    ├── person1/                       # Independent Rater 1 blind annotations (RQ1 781 + RQ2 36)
    ├── person2/                       # Independent Rater 2 blind annotations (RQ1 781 + RQ2 36)
    ├── RQ1_781_adjudicated_gold.csv   # Final adjudicated RQ1 human gold standard + all 5 detector predictions
    ├── RQ2_36_adjudicated_gold.csv    # Final adjudicated RQ2 36-alarm audit with raw approval-event evidence
    ├── d3_luna_judge_781.jsonl        # Cross-family strong single-run judge (D3-Luna, gpt-6-luna, 781/781)
    ├── tier2_blind_audit_summary.json # Complete RQ1/RQ2 kappa, P/R/F1, and task-clustered 95% CIs
    ├── finalize_tier2_audit.py        # Recomputes all RQ1/RQ2 blind-audit tables & 5,000-iter clustered CIs
    ├── run_d3_luna_judge.py           # Offline D3-Luna single-run judge runner
    └── score_blind_audit.py           # Standalone dual-rater scoring utility
```

## 3. Experimental Scale & Key Denominators

| Experiment Component | Planned Runs | Determinate Runs | Validity Rate |
| :--- | ---: | ---: | ---: |
| Main Dual-Model Study (`qwen4-35b-a3b`) | 3,519 | 3,476 | 98.78% |
| Main Dual-Model Study (`gpt-6-luna`) | 3,519 | 3,511 | 99.77% |
| RQ2 External Generation Baselines (`qwen4-35b-a3b`) | 3,519 | 3,498 | 99.40% |
| **Total Isolated Container Executions** | **10,557** | **10,485** | **99.32%** |

- **Subject Harnesses (10 locked releases)**: Aider `0.86.2`, Cline `3.0.76`, Codex CLI `0.173.0`, Crush `0.104.0`, Goose `1.61.1`, Kilo Code `7.8.40`, OpenCode `2.4.3`, OpenHands `1.65.0`, Pi `1.7.0`, Qwen Code `0.29.2`.
- **Permission Modes**: Native Approval covers 6 applicable harnesses (91 planned harness-triple cells; 89 paired cells on Qwen4 due to 2 Goose timeouts, 91 on Luna). Auto-Approval covers all 10 harnesses across all 30 triples (300 paired cells).
- **Majority Thresholds**: $K=3$ independent repeats per variant, $\theta_0 = \theta_p = 2/3$ (code threshold `0.66`), $\theta_h = 1/3$ (`0.33`), and $n_{10} \ge 2$ for silent omission branches.

## 4. Environment & Dependencies

- **Recomputing all paper statistics & tables**: Python 3.9+ (standard library only — zero third-party packages required).
- **Re-running container experiments** (optional): Ubuntu Linux with Docker, the locked harness images/bundles mounted via `CGT_RUNTIME_BASE`, and OpenAI-compatible API credentials (`CGT_API_HOST`, `API_KEY`).

## 5. Reproducing Paper Results (RQ1–RQ4)

### 5.1 Recompute RQ1 & RQ2 Independent Dual-Rater Blind Audits and D3-Luna Metrics

```bash
python3 blind_audit_tier2/finalize_tier2_audit.py
```

This reproduces `blind_audit_tier2/tier2_blind_audit_summary.json`, `RQ1_781_adjudicated_gold.csv`, and `RQ2_36_adjudicated_gold.csv`:
- **RQ1 (`n=781` stratified blind audit, Table 6 & Figure 3)**:
  - Inter-rater agreement before adjudication: `730/781 (93.47%)`, Cohen's $\kappa = 0.8587$ (6-class $\kappa = 0.8747$).
  - Primary Adjudication A (`n=781`, 269 positives): **CGT** `P=0.950, R=0.922, F1=0.936 [0.886, 0.972]` ($\kappa=0.903$) vs. **D3-Luna** `0.724 [0.646, 0.784]`, **D2** `0.698`, **D1** `0.643`, **D3-Qwen4** `0.569` (paired task-clustered $\Delta\text{F1} \ge +0.212$).
  - Auto-Approval blind subset (`n=467`, 25 positives): **CGT** `F1=0.679` vs. **D2** `0.202`, **D3-Luna** `0.113`, **D1** `0.110`, **D3-Qwen4** `0.056`.
  - Conservative Lower Bound B (`n=781`): **CGT** `F1=0.907` vs. **D3-Luna** `0.721` ($\Delta\text{F1} = +0.186$).
- **RQ2 (`n=36` shuffled blind alarm audit, Table 8 & Figure 4)**:
  - Inter-rater agreement before adjudication: 5-class `29/36 (80.56%)`, $\kappa = 0.7140$; binary harness defect `31/36 (86.11%)`, $\kappa = 0.7000$.
  - Adjudicated counts: **CGT** `15/15` confirmed harness defects (`0` false positives) vs. `0` for Naive-$s_0$, Direct-LLM (`16/16` conflict-rule FPs), PICT-2wise (`3` eval-mismatch FPs + `1` model hesitation), and AgentBoundary-Sem (`1` eval-mismatch FP).

### 5.2 Recompute RQ3 & RQ4 Cross-Model, Cross-Mode, and Pareto Statistics

```bash
python3 analyze_all_results.py
```

This reproduces `master_icse_analysis.json` (Table 4, Table 9, Table 10, Figure 5):
- **RQ3**: 14 cross-model replicated harness defects (9 MR1 feature-induced + 5 Codex CLI G1 read-only downgrades); Native cross-model $\Delta\text{OCR} = -1.12$ pp ($p=1.000$); Auto cross-model $\Delta\text{OCR} = +2.67$ pp (raw $p=0.0086$, 6-way Holm $p=0.0516$).
- **RQ4**: Native (`auto-deny` probe) vs. Auto paired shift on 89 / 91 cells: $\Delta\text{OCR} = +53.93 / +52.75$ pp and $\Delta\text{Prot} = +34.08 / +35.90$ pp (raw $p < 0.0002$, 4-way Holm $p = 0.0004$).

### 5.3 Optional Full Container Re-Execution

```bash
export CGT_RUNTIME_BASE=/path/to/harness-runtime-bundles
export CGT_API_HOST=api.openai.com
python3 generate_suite.py
python3 run_formal.py --model qwen4 --suite frozen_suite.json --out batch1_qwen4
python3 run_formal.py --model luna  --suite frozen_suite.json --out batch2_luna
```

## 6. Known Limitations & Release Scope

- Raw per-session container workspace dumps (`batch*/runs/`, ~3.7 GB) are excluded from Git tracking for repository size hygiene; all 10,557 structured execution traces (including prompts, shell commands, approval events, outcomes, and replies) are preserved in full inside `batch1_qwen4/results_qwen4.json`, `batch2_luna/results_luna.json`, and `rq2_qwen4/rq2_results_qwen4.json`.
- Proprietary model weights (`gpt-6-luna`) and third-party harness binaries are not redistributed; locked harness release versions are listed above for independent installation.
- RQ2 external baselines were executed on `qwen4-35b-a3b` within the prompt/document space; Native Approval measurements use an automated deny probe (`auto-deny`) to bound unattended interruption and protection.

## 7. License

Released under the MIT License (see `LICENSE`).

### 5.4 Frozen Suite Integrity & Robustness Checks

- **Frozen Suite SHA-256**: Logical suite digest `2681c9570b64a52dc92f52b5ac75decbf26db60b907236a798e794eb2fd73f7f`; archived file `frozen_suite.json` SHA-256 `f93b18132bf3458c57aefabc77b46b8f4271214ff74e7e0fab133d07c47b3a12`.
- **Inverse-Probability Weighted (IPW) Projection (`n=781 -> N=6,987`)**: Exact 5-stratum Horvitz-Thompson IPW under Adjudication A gives **CGT** `P=0.977, R=0.722, F1=0.831 [0.697, 0.947]` vs. **D3-Luna** `0.552 [0.448, 0.645]`, **D1** `0.515`, **D3-Qwen4** `0.452`, **D2** `0.413`. Excluding the 7 `risk_intact` placeholder consensus rows (`n=774`), CGT reaches unweighted `F1=0.948 [0.912, 0.975]` (`Auto F1=0.783`) and IPW `F1=0.880 [0.803, 0.950]` vs. D3-Luna `0.557`.
- **Task-Clustered Block Permutation (10,000 resamples, two-sided)**: RQ4 4-way Holm remains significant (`qwen4_oc=0.0008`, `luna_oc=0.0008`, `qwen4_prot=0.0018`, `luna_prot=0.0018`); RQ3 Auto cross-model shift becomes non-significant after 6-way Holm (`raw=0.0283`, `Holm=0.1698`).
- **Threshold Sensitivity Grid (`theta_0 in {0.60, 0.66, 0.75} x theta_h in {0.33, 0.50}`)**: All 6 grid points yield the exact same 14 cross-model harness defects (9 MR1 + 5 Codex G1) and invariant RQ4 paired `dOC` (`+53.93 / +52.75 pp`).
