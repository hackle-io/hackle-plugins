---
name: analyze-crm-campaign
description: Measures the performance of Hackle CRM campaigns - push, in-app, Kakao and text messages - by send, click, conversion, revenue and cost, for one campaign or across a channel. Use when the user asks how a campaign or message performed, wants campaigns compared, or says things like "푸시 성과 알려줘", "캠페인 전환율 비교해줘", "지난주 카카오 메시지 어땠어?".
---

# Analyze CRM Campaign

Report how CRM messages performed, without mixing up numbers that are not comparable.

Respond in the user's language and show the Korean `*Label` fields instead of raw status codes to Korean users.

## Channels and tools

| Channel | List | Detail | Statistics | Click measured | Send cost measured |
| --- | --- | --- | --- | --- | --- |
| Push | `push-message-list` | `push-message-detail` | `push-message-statistics` | yes | no |
| In-app | `in-app-message-list` | `in-app-message-detail` | `in-app-message-statistics` | yes | no |
| Kakao | `kakao-message-list` | `kakao-message-detail` | `kakao-message-statistics` | with link tracking | yes |
| Text (SMS) | `text-message-list` | `text-message-detail` | `text-message-statistics` | with link tracking | yes |

## Rules for reading statistics

These decide whether the analysis is right. Apply all of them.

1. **Null is not zero.** A metric listed in `unsupportedMetrics` is not measured for that channel. Write "not measured", never 0.
   Kakao and text collect clicks only when link tracking is configured. When `click.count` is 0, check `linkPolicy` in the detail tool (`kakaoMessageExecution.linkPolicy`, `textMessageExecution.linkPolicy`). If it is null, clicks and conversions were not measured for that campaign, so write "not measured" for both.
2. **Rates are fractions.** `rates.sentRate`, `rates.clickRate` and `rates.conversionRate` are 0 to 1. Show them as percentages.
3. **Conversion rate has two different denominators.** Push and in-app: conversions / clicks. Kakao and text: conversions / successful sends, even though they also have clicks. Never rank, average or compare conversion rates across these two groups. Compare conversion counts and revenue instead, and state the denominator next to every conversion rate.
4. **Name the conversion.** Every statistics response includes `conversionContext`. State the conversion event (`event.eventKey`) and the attribution window with the numbers. The same rate means something different for a purchase than for a survey completion.
5. **`valuePerConversion` is send cost per conversion** (`cash.amount / conversion.count`). It exists for Kakao and text only.
6. Counts are event counts, not unique users, and match the Hackle dashboard.

## Instructions

### Step 1: Find the campaigns

- A named campaign → the channel's list tool with `searchKeyword`.
- "Recent" or a period → the list tool with a `status` filter. Push, Kakao and text: `["DELIVERED", "DELIVERING", "FINISHED"]`. In-app: `["ACTIVE", "FINISHED"]`.
- Channel not given → ask, or check all four when the user wants an overall view.

### Step 2: Set the time range

Statistics need `timeRange` with `startDateTime` and `endDateTime` in ISO 8601 **with a UTC offset**, e.g. `2026-11-01T00:00:00+09:00`.

- Default range: from the campaign's delivery start to now.
- Use the user's time zone offset. Use `+09:00` when the user writes in Korean and has not said otherwise.
- State the range you used in the answer.

### Step 3: Get the numbers

**One campaign, or a few**: call the channel's statistics tool for each. Call the detail tool too when you need the message content or targeting to explain the result. For in-app messages the detail also has `impressionUniqueCount` and `clickedUniqueCount`.

**Every campaign of one channel**: use `crm-discovery-result` instead of one statistics call per campaign.

1. Call `crm-conversion-context` to get the conversion event and `windowSeconds`.
2. Call `crm-discovery-result` with:
   - `campaignType`: `PUSH_MESSAGE`, `IN_APP_MESSAGE`, `KAKAO_MESSAGE` or `TEXT_MESSAGE`
   - `timeRange`: as in Step 2
   - `conversionSeconds`: the `windowSeconds` from the context
   - `attributionType`: `DIRECT` (click-based) for push and in-app. `INDIRECT` is the only allowed value for Kakao and text; their clicks are still in `performance.click`.
   - `steps`: one step built from the context's conversion event - its `eventType` and `eventKey`, plus a `key` and a readable `alias`

### Step 4: Present

For each campaign, in a table:

| Column | Source |
| --- | --- |
| Sent | `send.requestCount`, `send.successCount`, send success rate |
| Clicks / CTR | `click.count`, `rates.clickRate` - or "not measured" |
| Conversions / CVR | `conversion.count`, `rates.conversionRate` with its denominator |
| Revenue | `conversion.amount` |
| Send cost / per conversion | `cash.amount`, `valuePerConversion` - or "not measured" |

Then:

1. **Verdict** - which campaign worked best, and on which measure
2. **Why** - what differs in content, audience or timing between the best and the worst
3. **Conversion definition** - event and window, in one line
4. **Next step** - one concrete action, e.g. a follow-up campaign to try

## Limits

- Statistics cannot be broken down by user segment through the MCP.
- When the user wants something the MCP cannot do, offer to send it to the Hackle team with `feedback-submit`.
