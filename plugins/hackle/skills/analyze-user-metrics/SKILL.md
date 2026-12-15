---
name: analyze-user-metrics
description: Analyzes Hackle's built-in user health metrics - active users (DAU/WAU/MAU), retention and stickiness - and explains the trend. Use when the user asks how active users, retention or engagement are doing, or says things like "DAU 추이 알려줘", "리텐션 어때?", "활성 사용자 줄었어?".
---

# Analyze User Metrics

Hackle computes three health metrics for every workspace without any chart setup. Use them to answer "how are our users doing?".

Respond in the user's language.

## The three tools

| Tool | Measures | `unit` values |
| --- | --- | --- |
| `active-user-series` | Active users. `DAY` = DAU, `WEEK` = WAU, `MONTH` = MAU | `DAY` (default), `WEEK`, `MONTH` |
| `retention-series` | Share of users who come back | `DAY` (default), `WEEK`, `MONTH` |
| `stickiness-series` | How often active users return (e.g. DAU/WAU) | `WEEK` (default), `MONTH` only |

Each takes an optional `date` (`YYYY-MM-DD`), the last date of the series. Omit it for the latest available data.

## Instructions

### Step 1: Decide what to fetch

- A question about one metric → that tool, at the unit the user asked for.
- A general health question → all three: `active-user-series` with `DAY` and `WEEK`, `retention-series` with `WEEK`, `stickiness-series` with `WEEK`.

Run the calls in parallel.

### Step 2: Compare against an earlier period when needed

A series ends at `date`. To compare with an earlier period that the first response does not cover, call the tool again with an earlier `date`. Do this only when the user asks for a comparison the first series cannot answer.

### Step 3: Read the trend

- **Level**: the latest complete bucket.
- **Direction**: against the previous bucket and against the average of the series.
- **Pattern**: weekly cycle, steady growth or decline, a sudden break.

Avoid these mistakes:

- The last bucket may be incomplete. Check its date against today and exclude it from comparisons if it is partial.
- Compare a day with the same weekday of the previous week, not with the day before.
- Recent retention cohorts are not finished. A lower value at the end of the series is expected, not a decline.
- Rising active users with falling stickiness means more visitors who return less often. Report both, not just the larger number.

### Step 4: Explain a break

When there is a clear break in the series, check what happened around that date:

- `experiment-list` with `experimentStatus: ["RUNNING"]`
- `push-message-list` and `kakao-message-list` for large campaigns delivered then

Offer these as hypotheses only when the dates line up.

### Step 5: Present

1. **Summary** - one sentence on overall user health
2. **Active users** - DAU / WAU / MAU as fetched, with the change
3. **Retention** - level and direction
4. **Stickiness** - level and direction
5. **What to look at next** - one or two concrete follow-ups

Skip the sections you did not fetch.

## Limits

- These metrics are workspace-wide. They cannot be filtered by segment, platform or event. For that, point the user to an analytics chart and the `analyze-chart` skill.
- When the user wants something the MCP cannot do, offer to send it to the Hackle team with `feedback-submit`.
