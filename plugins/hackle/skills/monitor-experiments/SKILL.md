---
name: monitor-experiments
description: Scans all running, paused and recently completed Hackle A/B tests, triages them, and reports which ones need a decision. Use when the user asks to check on experiments, wants an experiment status report or review, or says things like "실험 현황 알려줘", "지금 돌고 있는 실험 뭐 있어?", "실험 점검해줘".
---

# Monitor Experiments

Give a portfolio view of the workspace's A/B tests: what is running, what is stuck, what is ready for a decision.

This is a monitoring report for a broad audience. Keep it free of statistical jargon. For a full analysis of one experiment, use the `analyze-experiment` skill.

Respond in the user's language and show the Korean `*Label` fields instead of raw status codes to Korean users.

## Instructions

### Step 1: Collect the experiments

Call `experiment-list` twice, with `pageSize: 50`:

1. `experimentStatus: ["RUNNING", "PAUSED"]`
2. `experimentStatus: ["COMPLETED"]`

If a page comes back full, fetch the next `pageNumber` until you have everything for call 1. For call 2, one page is enough.

Keep:

- Every RUNNING and PAUSED experiment
- COMPLETED experiments that ended in the last 14 days, judged by the date fields in the list response

Also call `experiment-list` with `experimentStatus: ["READY"]` and note experiments that were created long ago and never started.

### Step 2: Fetch details for the ones that matter

`experiment-detail` responses are large. Call it for at most 10 experiments, in this order of priority:

1. RUNNING for more than 4 weeks
2. RUNNING for 1 to 4 weeks
3. Recently COMPLETED
4. PAUSED

If more than 10 qualify, say how many were skipped and list them by name.

From each detail keep only: start date, variants and allocation, primary metric name, the primary metric's lift and whether Hackle reports it as significant. Ignore time series arrays.

### Step 3: Assign a verdict

| Verdict | When |
| --- | --- |
| **Decide: ship** | Primary metric clearly better and it has run at least one full week |
| **Decide: stop** | Primary metric clearly worse |
| **Keep watching** | Running, no clear difference yet, under 4 weeks |
| **Overdue** | Running over 4 weeks with no clear difference: more time is unlikely to help |
| **Check setup** | No primary metric, no data, or a variant split far from the configured allocation |
| **Resume or close** | PAUSED with no recent change |
| **Decided** | Recently COMPLETED |

### Step 4: Report

Start with a table that stands on its own:

```
## Experiment Monitor - [workspace name], [date]

| Experiment | Status | Running for | Primary metric | Verdict |
| --- | --- | --- | --- | --- |
```

- **Experiment**: the name, never a bare id
- **Primary metric**: metric name and lift in plain words (e.g. "구매 전환율 +4.2%"), or "-" when there is no data

Then:

1. **Needs your decision** - a numbered list of actions, most urgent first. Each item names the experiment and the action.
2. **Details** - two or three sentences for each experiment with a verdict other than "Keep watching".
3. **Not started** - READY experiments that look abandoned, as a plain list.

Do not repeat the table's content in the details.

## Limits

- Read-only: the MCP cannot start, stop or roll out experiments. Point the user to the Hackle dashboard for the action.
- Use only the numbers Hackle returns. Do not compute significance yourself.
- When the user wants something the MCP cannot do, offer to send it to the Hackle team with `feedback-submit`.
