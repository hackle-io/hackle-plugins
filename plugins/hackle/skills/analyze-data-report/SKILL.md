---
name: analyze-data-report
description: Reviews a Hackle data report end to end - reads every chart in it and produces key takeaways, concerns and talking points. Use when the user wants a data report (dashboard) summarized or reviewed before a meeting, or says things like "데이터 리포트 요약해줘", "이 리포트 리뷰해줘", "회의 전에 대시보드 정리해줘".
---

# Analyze Data Report

A data report is Hackle's dashboard: a saved collection of analytics charts. Read all of it and tell the user what matters.

For one chart in depth, use the `analyze-chart` skill.

Respond in the user's language.

## Instructions

### Step 1: Pick the report

Call `data-report-list`. It returns every report in the workspace.

- User named a report → match it by name.
- No name and several reports → show the list and ask.
- Only one report → use it.

### Step 2: Get its charts

Call `data-report-detail` with `dataReportId`. It returns the `(chartId, chartType)` pairs in the report.

### Step 3: Read the charts

Call `analytics-chart-detail` for each pair, passing the `chartType` exactly as the report gave it.

- Up to 12 charts: read all of them.
- More than 12: read the first 12 in report order, say how many were left out, and offer to continue.
- If a chart fails or is empty, note it and move on. Do not stop the review.

For each chart keep: what it measures, the current level, the change against the previous period, and anything unusual. Drop the raw series once you have these.

### Step 4: Synthesize

Look across charts, not at each one alone:

- Which metrics moved together, and does one explain another (e.g. traffic up, conversion down)?
- Which changes are real and which are artifacts of an incomplete latest period?
- What is missing from the report that the audience will ask about?

### Step 5: Present

1. **Headline** - the single most important thing, in one sentence
2. **Key takeaways** - three to five, each with its number and the chart it comes from
3. **Concerns** - metrics moving the wrong way, with size and since when
4. **What is working** - positive signals worth mentioning
5. **Chart by chart** - one line per chart
6. **Open questions** - what the report cannot answer, and which chart would

If the user said who the audience is (executives, a product team, a marketing review), order and word the takeaways for them.

## Limits

- Read-only. The MCP cannot create or edit data reports or charts.
- Give counts next to rates, and flag low-volume charts.
- When the user wants something the MCP cannot do, offer to send it to the Hackle team with `feedback-submit`.
