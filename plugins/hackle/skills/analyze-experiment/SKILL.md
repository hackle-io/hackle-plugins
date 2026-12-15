---
name: analyze-experiment
description: Analyzes a single Hackle A/B test - setup, validity, per-metric variant results - and gives a ship / iterate / keep running / stop recommendation. Use when the user asks to analyze or interpret an experiment, asks whether to ship a variant, or says things like "실험 결과 분석해줘", "A/B 테스트 결과 봐줘", "이 실험 배포해도 돼?".
---

# Analyze Experiment

Deep-dive one A/B test and end with a decision the user can act on. For a scan of many experiments, use the `monitor-experiments` skill instead.

Respond in the user's language. Status codes come back with a Korean `*Label` field next to them (e.g. `status: "RUNNING"`, `statusLabel: "진행 중"`); show the label, not the code, to Korean users.

## Instructions

### Step 0: Identify the experiment

- **Numeric id given** → go to Step 1.
- **Dashboard URL given** → take the numeric id in the path and try it in Step 1. If the call fails, fall back to searching by name.
- **Name or keyword given** → `experiment-list` with `searchKeyword` (matches name, description and experimentKey). One match: proceed. Several: show up to 5 with name, key and status, and ask which one.
- **Nothing given** → ask for a name, key or URL and stop.

`experimentKey` (the key used in SDK code) is not `experimentId`. `experiment-detail` takes `experimentId`, which you get from `experiment-list`.

### Step 1: Retrieve the experiment

Call `experiment-detail` with `experimentId`. Omit `experimentVersion` to get the latest version; pass it only when the user asks about an earlier iteration of a restarted experiment.

Restate before analyzing:

- Name, key, status, start date and how long it has run
- Variants and their traffic allocation
- Metrics: which one is primary, which are secondary
- Targeting or audience restrictions, if any

If the response has no results yet (status READY, or it just started), review the setup only, say that there is nothing to interpret yet, and stop.

### Step 2: Check validity before reading results

Do these checks first. A broken experiment makes every number below meaningless.

| Check | Problem signal |
| --- | --- |
| Duration | Less than one full week: weekday/weekend behavior is not covered |
| Sample size | A variant has too few users for the reported difference to be stable |
| Sample ratio | Observed users per variant differ clearly from the configured allocation (e.g. 50/50 configured, 55/45 observed) |
| Metric setup | No primary metric, or the primary metric has no events |

Report any problem at the top of the answer. On a sample ratio mismatch, do not give a ship recommendation; recommend checking the assignment and exposure setup.

### Step 3: Interpret the results

For each metric, primary first:

- Value per variant, absolute difference, and relative lift against control
- Significance exactly as Hackle reports it (p-value and confidence interval, or probability to be best for Bayesian analysis)
- A one-line plain-language meaning

Rules:

- Use only numbers that are in the response. Never compute your own p-value or re-run a statistical test.
- If a field you need is missing, say it is not available rather than estimating it.
- Separate statistical significance from practical significance. A significant +0.1% may not be worth shipping; a non-significant +8% on a small sample is "not yet known", not "no effect".
- A running experiment checked repeatedly inflates false positives. Say so when the result is barely significant and the experiment is still running.

### Step 4: Recommend

| Recommendation | When |
| --- | --- |
| **Ship** | Primary metric significantly better, secondary metrics not harmed, validity checks pass |
| **Iterate** | Primary better but a secondary metric got worse, or the effect is too small to matter |
| **Keep running** | Not significant yet and the experiment is short or under-sampled |
| **Stop** | Primary significantly worse, or a validity problem that cannot be fixed while running |

### Step 5: Present

1. **Recommendation** - one sentence, with the main number
2. **Setup** - variants, allocation, duration, status
3. **Validity** - passed checks in one line, failed checks in detail
4. **Results** - a table: metric, control, treatment, lift, significance
5. **Risks and unknowns** - what the data does not tell you
6. **Next step** - one concrete action

## Limits

- The Hackle MCP is read-only for experiments. It cannot start, pause, stop, or roll out a variant. Tell the user to do that in the Hackle dashboard.
- Results come as Hackle computed them. Custom segment breakdowns that are not in the response cannot be produced; do not invent them.
- When the user wants something the MCP cannot do, offer to send it to the Hackle team with `feedback-submit`.
