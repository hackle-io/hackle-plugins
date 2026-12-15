---
name: brief
description: Delivers a daily or weekly briefing of what changed in a Hackle workspace - user metrics, A/B tests and CRM campaigns - with priorities for what to do next. Use when the user asks for a daily or weekly brief, a morning briefing, a recap, or says things like "오늘 브리핑 해줘", "이번 주 요약해줘", "뭐 달라진 거 있어?".
---

# Hackle Brief

Tell the user what changed since they last looked, and what to do about it. The result should be something they can forward to their team as it is.

Respond in the user's language and show the Korean `*Label` fields instead of raw status codes to Korean users.

## Pick the period

| | Daily | Weekly |
| --- | --- | --- |
| When | "daily", "today", "morning", "오늘", "아침" | "weekly", "this week", "이번 주", "주간" |
| Window | Yesterday and today so far | The last complete week |
| Baseline | Same weekday last week | The previous week, and the trailing four weeks |

If the request fits neither, use daily.

## Instructions

### Step 1: Gather

Run these in parallel. The call counts are a budget; stay inside it.

**User metrics (3 calls)**

- `active-user-series` with `unit: "DAY"` for daily, `"WEEK"` for weekly
- `retention-series` with the same unit
- `stickiness-series` with `unit: "WEEK"`

**Experiments (2 calls, then up to 5 details)**

- `experiment-list` with `experimentStatus: ["RUNNING"]`
- `experiment-list` with `experimentStatus: ["COMPLETED"]`, keeping only those that ended inside the window
- `experiment-detail` for experiments that ended in the window, and for running ones that passed one week or four weeks of runtime in the window. At most 5.

**CRM campaigns (4 calls, then up to 5 statistics)**

- `push-message-list`, `kakao-message-list` and `text-message-list` with `status: ["DELIVERED", "DELIVERING"]`
- `in-app-message-list` with `status: ["ACTIVE"]`
- The matching `*-statistics` tool for campaigns delivered inside the window, largest audience first. At most 5. `timeRange` needs ISO 8601 with a UTC offset; use `+09:00` when the user writes in Korean and has not said otherwise.

If the user named a data report, also read it as the `analyze-data-report` skill describes.

### Step 2: Filter

Drop anything that is not real or not actionable.

- **Partial periods**: today is incomplete, and so is the current week. Never compare a partial bucket with a full one.
- **Weekday effects**: compare with the same weekday, not with the day before.
- **Unfinished retention cohorts**: a low recent value is expected.
- **Small numbers**: a 30% change on 40 users is noise. Give the counts.
- **"So what?"**: if a finding leads to no action, leave it out.

For CRM numbers, follow the rules in the `analyze-crm-campaign` skill: null is not zero, and conversion rates of push/in-app and Kakao/text are not comparable.

### Step 3: Connect

Before presenting, look for a shared cause. An experiment that started, or a campaign that went out, on the day a metric moved is the first hypothesis. Merge related findings into one.

### Step 4: Write the brief

1. **Headline** - the single most important thing, one sentence
2. **Users** - active users, retention and stickiness in two or three sentences, with numbers and the baseline
3. **Key findings** - three to five. Each is one short paragraph under a bold headline: what changed with numbers, the likely reason, what it means, and one action
4. **Experiments** - what ended and how, what is ready for a decision, what is overdue. One line each
5. **Campaigns** - what went out and how it did. One line each, with the conversion event named once
6. **Priorities** - two to four numbered actions, most urgent first. Each starts with a verb and names its subject, so it can be handed to someone as it is
7. **Follow-up** - end by asking which finding to dig into

Keep the daily brief to one screen. The weekly brief can be longer and should say whether each trend is accelerating, steady or reversing over the trailing four weeks.

If a section has nothing worth reporting, say so in one line instead of filling it.

## Limits

- The brief covers what the MCP can read. It has no view of deployments, releases or user feedback; say so if the user asks why something moved and nothing in Hackle explains it.
- When the user wants something the MCP cannot do, offer to send it to the Hackle team with `feedback-submit`.
