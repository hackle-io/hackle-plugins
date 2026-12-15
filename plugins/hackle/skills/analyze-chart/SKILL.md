---
name: analyze-chart
description: Deep-dives one Hackle analytics chart (funnel, data insight, retention, or user path) to explain trends, drop-offs, anomalies and their likely drivers. Use when a metric looks unusual, when investigating a spike or drop, or when the user says things like "이 차트 분석해줘", "퍼널 어디서 이탈해?", "지표가 왜 떨어졌어?".
---

# Analyze Chart

Explain what one chart shows and why, with evidence. For a whole data report, use the `analyze-data-report` skill.

Respond in the user's language.

## Instructions

### Step 0: Identify the chart

- **Chart name or keyword** → `analytics-chart-list` with `searchKeyword`, and `chartType` if the user named a type. Several matches: show up to 5 with name and type and ask.
- **Chart id** → you still need its type. Find it with `analytics-chart-list` or from a `data-report-detail` response.
- **Nothing given** → ask for a chart name or id and stop.

Chart types are `FUNNEL`, `DATA_INSIGHT`, `RETENTION` and `USER_PATH`.

### Step 1: Retrieve the chart

Call `analytics-chart-detail` with `chartId` and `chartType`. The type must match the chart's real type or the call fails. On a mismatch error, look the type up with `analytics-chart-list`; do not cycle through the four values.

If the chart returns no data, say what is missing (period, events, filters) and stop.

Restate: what is measured, the period and interval, the filters and breakdowns already on the chart.

### Step 2: Read it by chart type

| Type | What to extract |
| --- | --- |
| **FUNNEL** | Conversion at each step, overall conversion, the step with the largest drop, differences between breakdown groups |
| **DATA_INSIGHT** | Level and direction of the trend, spikes and drops with their dates, weekly pattern, differences between series |
| **RETENTION** | The shape of the curve, where it flattens, how recent cohorts compare with older ones |
| **USER_PATH** | The most common paths, where users leave, paths that should exist but are rare |

State the change window explicitly: when it started, the direction, the size, and the baseline you compare against (default: the previous period of equal length).

### Step 3: Rule out artifacts

- The latest bucket is usually incomplete. Do not report a drop in a partial day, week or month.
- Compare the same weekday, not adjacent days.
- Recent retention cohorts have not finished their window yet; a low recent value is expected.
- Low volume makes rates unstable. Give the counts next to the rates.

### Step 4: Look for drivers (anomalies only)

For a spike, drop or shift, check what else happened in the same window. Keep it to these calls:

- `experiment-list` with `experimentStatus: ["RUNNING"]`, and `["COMPLETED"]` for experiments that ended in the window
- `push-message-list`, `in-app-message-list`, `kakao-message-list` and `text-message-list` for campaigns delivered in the window

Mention an experiment or campaign only if its dates line up with the change. Timing is a hypothesis, not proof; say so.

### Step 5: Present

1. **What happened** - the pattern and its size
2. **When** - the window and the baseline
3. **Most likely explanation** - with the supporting numbers
4. **Other explanations** - one to three, and why they are less likely
5. **Impact** - in users or conversions where the data allows
6. **Next step** - one concrete action

Always give the chart name, id and type.

## Limits

- Read-only. The MCP cannot create or edit charts, or add a breakdown the chart does not already have. Tell the user which breakdown to add in the dashboard when one would settle the question.
- Keep observations and hypotheses apart.
- When the user wants something the MCP cannot do, offer to send it to the Hackle team with `feedback-submit`.
