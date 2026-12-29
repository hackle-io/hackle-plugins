# Phase 2: Install Hackle and the wrapper

Replace every `amplitude.track()` and `braze.logCustomEvent()` call with one wrapper call, `analytics.track()`. During the parallel run the wrapper sends to the old SDKs and to Hackle; at cutover, feature flags switch off only the old SDKs. Call sites change once, now.

Get the SDK keys and install and initialize Hackle as the `integrate-sdk` skill describes in its Steps 2 and 3 (`../integrate-sdk/SKILL.md`). Put the initialization where the old SDKs are initialized.

## Platform requirements

Check these against the platform pages before writing code: they change between SDK versions.

| Platform | Requirement (as of the guide this skill follows) |
| --- | --- |
| Android | minSdk 24 or higher; SDK 4.3.0 and later build with compileSdk 35 |
| iOS | Swift Package Manager only (CocoaPods distribution stopped). A CocoaPods project still adds Hackle through SPM |
| WebView bridge | Android SDK 2.29.0 / iOS SDK 2.27.0 or later; JavaScript SDK 11.24.1 (11.25.1 on iOS) or later |
| Automatic page views in WebViews | Android SDK 2.62.0 / iOS SDK 2.57.0 or later; JavaScript SDK 11.51.0 or later |
| iOS push link handling | SDK 4.4.0 or later (`HackleDelegate`) |

## Where the wrapper lives

Create a `hackle-migration/` folder in the repository for the wrapper and its mapping. It is part of the service's code, not an external package.

Examples to start from, in this skill's `examples/` folder:

| File | What it is |
| --- | --- |
| `web/mapping.ts` | The mapping in code, generated from `events.csv` and `properties.csv` |
| `web/analytics.ts` | The full web wrapper: conversion rules, flags, events, identity, user properties, revenue |
| `android/Analytics.kt`, `ios/Analytics.swift` | The core of the app wrappers: flags and `track`. Add identity, user properties and revenue in the same pattern as the web wrapper |
| `android/HackleAttributionBridge.kt`, `ios/HackleAttributionBridge.swift` | Hackle initialization with AppsFlyer / Airbridge, and login / logout for all SDKs (`references/app.md`) |
| `ios/PushDelegate.swift` | iOS notification handling shared by Hackle and Braze (`references/app.md`) |

Verification status: `web/` passes `tsc --strict` with `@hackler/javascript-sdk` 12.2.2 and the current Amplitude and Braze browser SDK types; it has not been run in a browser. The Hackle calls in the Kotlin and Swift files match the public Hackle Android, iOS and Java SDK sources. `HackleAttributionBridge.kt`, `HackleAttributionBridge.swift` and `Analytics.swift` compile against the Hackle SDK with stubs in place of the other vendors' SDKs (Swift 5 and 6 modes); `Analytics.kt` and `PushDelegate.swift` have not been compiled, and the Amplitude, Braze, AppsFlyer and Airbridge calls in them were not checked against those SDKs. Build the code you write from them and say so in the report.

Write the mapping file from the reviewed CSVs; do not edit it by hand separately from the CSVs.

## What the wrapper does

- Converts event keys and properties to Hackle's rules, following the mapping.
- Sends to an old tool only when the mapping has a key for it, under that tool's original name and values. An event that only went to Braze never starts going to Amplitude, or the other way round, so billing and campaign triggers stay the same. Hackle gets the converted key and values.
- A property it could not convert is dropped and its key is attached to the event as `migration_dropped_keys` (string array). There is no separate warning event.
- Login and logout set every SDK's user ID to the same value. **Logout clears the Hackle user ID** (`setUserId(undefined)` / `setUserId(null)`); never `resetUser`, which also wipes the user's properties stored on Hackle's server.
- A key missing from the mapping is a compile error in TypeScript (the mapping is declared with `satisfies` and the key type is `keyof`), and a debug-build assertion in Kotlin and Swift. Names built at runtime (`${screen}_viewed`) must all be in the mapping and checked with `isHackleEventKey()` before the call.

## The cutover switch: two feature flags

The user creates these in the Hackle dashboard. The MCP cannot create them.

| Flag | When on |
| --- | --- |
| `stop_amplitude` | Stops sending to Amplitude, and stops attaching `migration_dropped_keys` |
| `stop_braze` | Stops sending to Braze. Turn on only after the Braze campaigns have moved |

With only one old tool, create only its flag.

- Flags are defined as **"on = stop sending"**. When Hackle is not ready or a flag is not found, a feature flag evaluates to off, so any failure keeps the old SDKs sending. Have the user put "ON = 전송 중지" in each flag's name and description.
- The wrapper config takes the flags' **numeric IDs**.
- Distribution is fixed to the **device ID**. With the user ID, a person would switch groups the moment they log in. No user property or cohort targeting.
- The wrapper evaluates both flags when Hackle finishes initializing and when the app comes back to the foreground, and reuses the result in between. Right after launch, initialization may not be complete (especially the first launch), and evaluating then returns off (inside a WebView, `onInitialized()` does not wait for the app SDK, so the page has to load after it: `references/app.md`): not dangerous, but the share of devices that actually stopped lags behind the configured percentage. Never evaluate per event: flag evaluations are billed.
- In the app wrappers, the flag IDs must be set before Hackle initialization starts, because the initialization callback evaluates them.

## Changing call sites

- Tracking code in one place (e.g. a Redux middleware): change only that place.
- Scattered calls: follow the `locations` in `events.csv`. Core funnel events first; the rest can follow in later PRs. Calls not yet switched keep going to the old SDKs only.
- Mark inserted code with a `// hackle-migration` comment.
- Tracking code in a git submodule: the submodule PR merges first, then the parent repository's submodule reference is updated.
- One PR per repository. Put the phase 2 checklist from `SKILL.md` in the PR description.

After switching, re-run the grep commands from `references/mapping.md`. Old SDK calls left outside `hackle-migration/` are the ones not switched yet; list them.

## Apps

Continue with `references/app.md` for WebViews, AppsFlyer / Airbridge and push.
