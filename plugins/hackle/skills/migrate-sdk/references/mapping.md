# Phase 1: Move the tracking plan

Find every event and user property call in the old SDKs and write them into two mapping files. The mapping becomes the wrapper's conversion rules (phase 2) and the baseline for comparing counts (phase 3).

Put both files at the repository root, or next to the wrapper in `hackle-migration/` if the user prefers.

Read the vendor reference too (`references/amplitude.md`, `references/braze.md`): its search patterns and API table are part of this phase.

## Event keys

Hackle event keys must match `^[a-zA-Z0-9_/|\-.]+$` and be at most 128 characters.

- A key that passes is kept as it is.
- Disallowed characters such as spaces become underscores. Keep the case. `Purchase Completed` → `Purchase_Completed`.
- Korean keys get an English key. Propose one; the user decides.
- New keys follow the style of the keys being kept in the same project (e.g. `Purchase_Completed` next to `Add_To_Cart`), so one plan does not mix styles.
- A renamed key keeps its original name in two places, both set by the user in the dashboard's event management once the event exists in Hackle (an event registers itself the first time the SDK sends it):
  - **Alias**: the dashboard shows the original name instead of the key.
  - **Description**: the origin, e.g. `원본: 구매완료 (Braze)`, at most 512 characters.
- When Amplitude and Braze have the same behavior under different names, put both names in one row and pick one of them as the Hackle key. The alias is the name the team reads in its reports; ask when it is not clear. Each old tool keeps receiving its own original name.
- Revenue calls (Amplitude `revenue()`, Braze `logPurchase()`) have no event name. They get one row whose `hackle_key` is the wrapper's revenue key (one that does not collide with an existing purchase event), with `revenue()` in `amplitude_key` and `logPurchase()` in `braze_key` for the tools that received them. The wrapper's `revenue()` method sends them.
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
Signup_Started,Signup Started,,Signup Started,web:src/signup.ts:10,Braze로는 보내지 않던 이벤트
purchase,revenue(),logPurchase(),,web:src/checkout.ts:51,매출. value = price × quantity
```

- `hackle_key`: the Hackle event key, the one code passes to `analytics.track()`.
- `amplitude_key`, `braze_key`: the original names. Empty = not sent to that tool.
- `alias`: the dashboard alias, when `hackle_key` differs from the original name.
- `locations`: every call site, as `<platform>:<path from the repository root>:<line>`, separated by `;`. Use the line grep reports (for a chained call, the line where `.logCustomEvent(` stands). A call made through a shared helper is listed at the helper's caller, prefixed `via:` (`via:web:web/src/search.ts:10`). Constant or enum definitions go in `note`, not here.
- There is no separate merge column: being in one row is the merge.

**`properties.csv`**

```csv
scope,source_property,hackle_property,amplitude_property,braze_property,original_type,rule
Purchase_Completed,product,product_*,product,product,object,flatten
Purchase_Completed,결제수단,pay_method,,,string,rename
user,member_grade,member_grade,,회원등급,string,
```

- `scope`: the event's `hackle_key`, or `user` for a user property.
- `source_property`: the name the code passes.
- `amplitude_property`, `braze_property`: only when the original name differs; empty means the code's name is sent as it is. Whether the event goes to a tool at all is decided by `events.csv`.
- `rule`: the conversion (`flatten`, `split`, `rename`, `to_string`, ...). Type differences between platforms (an ID sent as a number on web and a string on iOS) go here too.
- The wrapper sends the same properties to every tool it sends the event to. When the old calls sent different property sets to Amplitude and Braze, write it in `note` and ask the user whether the tool that got fewer may now get all of them.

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

grep counts lines, not calls. The check is:

- send-call grep lines = `locations` without `via:` + one line per shared helper.

Report both numbers and the helpers. Any other difference is a call the mapping missed, or a reason to write in `note`.

grep alone misses two kinds of calls; follow them by hand:

- **Shared helpers** (e.g. `trackEvent()`): grep finds the one line inside the helper. Follow every caller of the helper.
- **Event names in constants or enums**: map the definition and every place it is used.
- **Renamed receivers and named imports**: grep needs `amplitude` or `braze` in the receiver. Search the import lines of the old SDK packages for named imports (`import { track } from "@amplitude/analytics-browser"`) and aliases (`const a = amplitude`), and follow those names.

Legacy SDK calls go in the same mapping:

| SDK | Legacy call | Current call |
| --- | --- | --- |
| Amplitude web | `amplitude.getInstance().logEvent(name, props)` (amplitude-js) | `amplitude.track(name, props)` |
| Amplitude Android | `Amplitude.getInstance().logEvent(name, json)` | `amplitude.track(name, props)` (Kotlin SDK) |
| Amplitude iOS | `Amplitude.instance().logEvent(name, withEventProperties:)` | `amplitude.track(eventType:, eventProperties:)` (Swift SDK) |
| Braze Android | `Appboy.getInstance(ctx).logCustomEvent(name, props)` | `Braze.getInstance(ctx).logCustomEvent(name, props)` |
| Braze iOS | `Appboy.sharedInstance()?.logCustomEvent(name, withProperties:)` | `braze.logCustomEvent(name:properties:)` |

For other vendors, write the equivalent patterns from the vendor's API before scanning.

## Also record

These are not rows, but phase 2 needs them. List them in the end-of-phase message:

- Where each old SDK is initialized, and where its keys and config live.
- Identity differences: logout handling (Braze apps often have none; Hackle needs the user ID cleared), Amplitude `reset()` issuing a new device ID while Hackle's logout keeps it.
- Old SDK features with no Hackle equivalent, from the vendor reference.

## End of phase

If a Google Sheets or Google Drive tool is connected in this session, offer to put both tables in one Google Sheet (tabs `events` and `properties`) and give the link; when the review is done, read the sheet back and update the CSV files from it.

Stop and ask the user to review both files and every merge, rename and new key you proposed. Continue from the files as they stand after the review, not from your draft. Then give them the list of aliases and descriptions to set in the dashboard once the events start arriving.
