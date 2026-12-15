# Phase 1: Move the tracking plan

Find every event and user property call in the old SDKs and write them into two mapping files. The mapping becomes the wrapper's conversion rules (phase 2) and the baseline for comparing counts (phase 3).

Put both files at the repository root, or next to the wrapper in `hackle-migration/` if the user prefers.

## Event keys

Hackle event keys must match `^[a-zA-Z0-9_/|\-.]+$` and be at most 128 characters.

- A key that passes is kept as it is.
- Disallowed characters such as spaces become underscores. Keep the case. `Purchase Completed` → `Purchase_Completed`.
- Korean keys get an English key. `구매완료` → `purchase_completed`. Propose one; the user decides.
- A renamed key keeps its original name in two places:
  - **Alias**: the dashboard shows the original name instead of the key. The user registers it in the dashboard.
  - **Description**: the origin, e.g. `원본: 구매완료 (Amplitude)`, at most 512 characters. Not-yet-collected events are registered with `POST /v1/events`, existing ones with `PATCH /v1/events/description` (Hackle Admin API). Write the requests out for the user to run.
- When Amplitude and Braze have the same behavior under different names, put both names in one row and pick one of them as the Hackle key. Each old tool keeps receiving its own original name.
- Never create event or property keys starting with `$`: Hackle reserves them.

## Properties

| Case | Hackle constraint | Conversion |
| --- | --- | --- |
| Object value | Not supported | Flatten: `product.price` → `product_price`. Deeper than 2 levels → JSON string |
| Array of objects | Array elements must be one scalar type | Split into one array per field (`product_ids`, `product_prices`), or one event per item |
| Korean property key | English keys by policy | Rename, and record the original name |
| Keys that differ only by case | Property keys are case-insensitive | Merge or rename |
| Number of properties | 64 per the docs; the SDK sends up to 128 and drops the rest | Over 64: clean up. Over 128: must reduce. Move common ones to user properties |
| Long string | 1,024 characters; the SDK drops the whole property beyond that | The wrapper truncates to 1,024 UTF-16 units without splitting a surrogate pair |
| Large number | 15 integer digits, 6 decimals | Send order numbers and IDs as strings |
| Date | No date type | ISO 8601 string |
| null or empty | - | Do not send |

Korean property **values** stay as they are.

## The mapping files

One behavior per row. A behavior that exists in both tools under different names is one row with both names. An event that existed in only one tool leaves the other tool's column empty. The wrapper sends to a tool only when its column has a key, under that tool's original name, so the old tools' billing and the Braze campaign triggers stay exactly as they were.

**`events.csv`**

```csv
hackle_key,amplitude_key,braze_key,alias,locations,note
Purchase_Completed,Purchase Completed,구매완료,구매완료,web:src/checkout.ts:42;ios:Checkout.swift:88,Braze 캠페인 트리거
Signup_Started,Signup Started,,,web:src/signup.ts:10,Braze로는 보내지 않던 이벤트
```

- `hackle_key`: the Hackle event key, the one code passes to `analytics.track()`.
- `amplitude_key`, `braze_key`: the original names. Empty = not sent to that tool.
- `alias`: the dashboard alias, when `hackle_key` differs from the original name.
- `locations`: every call site. Used for the scan check below.
- There is no separate merge column: being in one row is the merge.

**`properties.csv`**

```csv
scope,source_property,hackle_property,amplitude_property,braze_property,original_type,rule
Purchase_Completed,product,product_*,product,product,object,flatten
Purchase_Completed,결제수단,pay_method,결제수단,결제수단,string,rename
user,member_grade,member_grade,member_grade,회원등급,string,
```

- `scope`: the event's `hackle_key`, or `user` for a user property.
- `source_property`: the name the code passes.
- `amplitude_property`, `braze_property`: only when the original name differs; empty means the code's name is sent as it is. Whether the event goes to a tool at all is decided by `events.csv`.

When two old names for the same behavior look alike but you are not sure they are the same, write it in `note` and let the user decide whether to merge.

## Check that the scan found every call

Run both commands from the repository root, submodules included. The wrapper folder is excluded so the commands can be re-run after phase 2.

```bash
# 1) Send calls: the count must equal the number of locations in events.csv
grep -rnE \
  --include='*.ts' --include='*.tsx' --include='*.js' --include='*.jsx' \
  --include='*.kt' --include='*.java' --include='*.swift' --include='*.m' \
  --exclude-dir=node_modules --exclude-dir=Pods --exclude-dir=build --exclude-dir=hackle-migration \
  -e '[Aa]mplitude[^;]*\.(track|logEvent|logRevenueV2|revenue)\(' \
  -e '(braze|Braze|appboy|Appboy)[^;]*\.(logCustomEvent|logPurchase)\(' \
  -e '^[[:space:]]*\.(logCustomEvent|logPurchase)\(' \
  .

# 2) Identity and user property calls
#    Identity (setUserId, reset, changeUser): check all are replaced by analytics.identify / analytics.reset
#    Properties (Identify(), setCustomUserAttribute, ...): compare the count with the user rows of properties.csv
grep -rnE \
  --include='*.ts' --include='*.tsx' --include='*.js' --include='*.jsx' \
  --include='*.kt' --include='*.java' --include='*.swift' --include='*.m' \
  --exclude-dir=node_modules --exclude-dir=Pods --exclude-dir=build --exclude-dir=hackle-migration \
  -e '[Aa]mplitude[^;]*\.(setUserId|identify|reset)\(' \
  -e '(braze|Braze|appboy|Appboy)[^;]*\.changeUser\(' \
  -e '(setCustomUserAttribute|setCustomAttribute|incrementCustomUserAttribute|Identify\(\))' \
  .
```

The first command skips initialization lines such as `Amplitude.getInstance().initialize(...)`. Its third pattern catches chained calls where `.logCustomEvent(` starts the line after `Braze.getInstance(ctx)`. Legacy SDK calls are included.

Report the counts. When the send-call count differs from the `locations` count, write the reason in `note`.

grep alone misses two kinds of calls; follow them by hand:

- **Shared helpers** (e.g. `trackEvent()`): grep finds the one line inside the helper. Follow every caller of the helper.
- **Event names in constants or enums**: map the definition and every place it is used.

Legacy SDK calls go in the same mapping:

| SDK | Legacy call | Current call |
| --- | --- | --- |
| Amplitude web | `amplitude.getInstance().logEvent(name, props)` (amplitude-js) | `amplitude.track(name, props)` |
| Amplitude Android | `Amplitude.getInstance().logEvent(name, json)` | `amplitude.track(name, props)` (Kotlin SDK) |
| Amplitude iOS | `Amplitude.instance().logEvent(name, withEventProperties:)` | `amplitude.track(eventType:, eventProperties:)` (Swift SDK) |
| Braze Android | `Appboy.getInstance(ctx).logCustomEvent(name, props)` | `Braze.getInstance(ctx).logCustomEvent(name, props)` |
| Braze iOS | `Appboy.sharedInstance()?.logCustomEvent(name, withProperties:)` | `braze.logCustomEvent(name:properties:)` |

For other vendors, write the equivalent patterns from the vendor's API before scanning.

## End of phase

Stop and ask the user to review both files. Then give them the list of Admin API requests (event registration and descriptions) and dashboard aliases to create.
