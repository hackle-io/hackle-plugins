# Phases 3 and 4: Parallel run, then cutover

## Phase 3: Parallel run and verification (2 weeks)

After release, collect into the old SDKs and Hackle together for two weeks and compare the numbers. Move the Braze campaigns to Hackle in the same period.

### Right after release

- Events from web, Android and iOS arrive in the Hackle dashboard.
- Events from WebView screens are attributed to the same user as the app.
- Non-organic installs carry the AppsFlyer / Airbridge attribution properties.
- The aliases of renamed keys are registered in the dashboard.

Check which event keys have arrived with the Hackle MCP's `event-list` (`searchKeyword` per key). It does not show individual events, so the user checks the platform, the user a WebView event belongs to, the attribution properties and the aliases in the dashboard. Give them the list.

### Consistency check

| Measure | Threshold |
| --- | --- |
| Count per event | Within 2% of Amplitude |
| Users per event | Within 2% of Amplitude |
| Dropped properties | No events with `migration_dropped_keys`, or only causes that were investigated and accepted |
| Adoption of the new app version | At or above the threshold agreed before cutover |

- Compare only users of the new app version that contains Hackle: old versions send only to Amplitude. For app events, filter the Amplitude charts to the same app versions.
- Match renamed keys through the mapping: Amplitude `Purchase Completed` = Hackle `Purchase_Completed`.
- The Amplitude numbers come from its Dashboard REST API, with a key the user keeps in the environment. Hackle numbers can be read with the Hackle MCP's `data-insight-query` once the event keys are known (`event-list`).
- Rebuild the dashboards people used as Hackle analytics charts during this period.

When the difference is large, look for the cause. The common ones:

- Calls not switched to the wrapper (re-run the grep from `references/mapping.md`)
- A wrong SDK key in WebViews
- Events before login identified differently in the two tools

### Moving Braze campaigns

1. List the running Braze campaigns. Move automated (trigger-based) campaigns first.
2. Rebuild each in Hackle with the same audience, trigger event and content. The trigger event must be a key that passes Hackle's key rules.
3. Send to a small share first and check that send and open rates are close to Braze's.
4. When they are, send the full audience from Hackle and stop the same campaign in Braze. Never let both send at once.

## Phase 4: Cutover and cleanup (1 week)

When the consistency thresholds are met, switch the old SDKs off with the flags. No app release is needed, and turning a flag back off restores sending at once.

### Order

1. Turn on `stop_amplitude` by device-ID percentage, e.g. 10% → 50% → 100%. Turning it on at 100% at once is also acceptable.
2. After each step, check that Hackle's collection stays the same.
3. When the Braze campaigns have all moved, turn on `stop_braze` the same way.
4. Watch Hackle collection for one week at 100%.

The flags are changed by the user in the dashboard. Do not suggest a code change to do it.

### Cleanup

- Merge a PR that removes the Amplitude and Braze SDKs and the vendor branches and conversion code inside the wrapper: dependencies, initialization, keys in config, manifest and plist entries, service workers, ProGuard rules, tag manager tags. It can ship with the next regular release.
- Keep the wrapper's `analytics.track()` shape and switch its insides to Hackle calls only. Call sites do not change again.
- Once the new version is widespread, the user deletes the `stop_amplitude` and `stop_braze` flags in the dashboard.
- `migration_dropped_keys` is no longer attached.

### Users on old app versions

Users who did not update have no Hackle in their app and keep sending to Amplitude only. Weigh the Amplitude contract end date against the adoption rate, and use a forced update if needed.
