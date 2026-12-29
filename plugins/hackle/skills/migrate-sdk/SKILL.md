---
name: migrate-sdk
description: Migrates a web, Android or iOS codebase from Amplitude and/or Braze to the Hackle SDK without a data gap - maps every event and property to Hackle's rules, puts a wrapper in front of all tracking calls that sends to both during a parallel run, then switches the old SDKs off with feature flags. Also guides other analytics SDKs (Mixpanel, Segment, Firebase Analytics, ...) the same way. Use when the user is moving to Hackle from another tool, or says things like "브레이즈에서 핵클로 옮겨줘", "앰플리튜드 SDK를 핵클로 마이그레이션해줘", "기존 트래킹 코드를 핵클로 바꿔줘", "병행 수집 결과 비교해줘", "기존 SDK 꺼도 돼?".
---

# Migrate to the Hackle SDK

Move a service from Amplitude and/or Braze to Hackle with no gap in the data. The old SDKs are not torn out on day one: a wrapper sends to the old tools and to Hackle together for a parallel run, the numbers are compared, and then feature flags switch the old tools off.

Respond in the user's language.

## Before anything else

- AI coding tools send source code to their provider. If the user has not said their company allows it, mention it once.
- **Secrets never enter the chat or the code.** SDK keys and the Amplitude REST API key go into environment variables or config files that the user fills in. Leave named placeholders.

## Principles

1. **Keep event keys as they are** wherever Hackle's rules allow it, so dashboards and segments need little rework.
2. **Change each call site once.** Every tracking call goes through the wrapper (`analytics.track()`), so the parallel run and the cutover need no further call-site changes.
3. **Do not move running experiments.** Let them finish in the old tool and start new ones in Hackle; moving mid-run re-assigns users.
4. **Nothing is dropped silently.** Every old call ends as migrated, removed with the user's agreement, or reported as having no Hackle equivalent.
5. Historical data import is out of scope. Say so if asked, and point to Hackle's data import docs.

## The four phases

| Phase | Typical length | Output | Reference |
| --- | --- | --- | --- |
| 1. Move the tracking plan | 1 week | `events.csv` and `properties.csv`: every event and property mapped to a Hackle key | `references/mapping.md` + the vendor reference |
| 2. Install the wrapper | 1-2 weeks | `hackle-migration/` wrapper, call sites switched, apps wired (WebView, MMP, push) | `references/wrapper.md`, `references/app.md` |
| 3. Parallel run and verify | 2 weeks | Counts compared, Braze campaigns moved to Hackle | `references/cutover.md` |
| 4. Cut over and clean up | 1 week | Old SDKs switched off by flag, then removed | `references/cutover.md` |

Vendor API mappings and search patterns: `references/amplitude.md`, `references/braze.md`. For any other vendor, use the same phases and check every mapping against that vendor's own documentation.

Read only the reference for the phase you are in.

## Instructions

### Step 1: Find where the migration stands

Look at the repository before asking anything:

| Found | Phase |
| --- | --- |
| No `events.csv` / `properties.csv`, no `hackle-migration/` | Start at phase 1 |
| Mapping files, no wrapper | Phase 2 |
| Wrapper in place, old SDKs still called through it | Phase 3 or 4: ask whether the parallel run has started and how long ago |
| No old SDK calls left | Done; offer the phase 4 cleanup checklist |

Also find out, once, from the repository or the user:

- Which old tools are in use: Amplitude, Braze, or both. With only one, everything about the other is skipped (one flag, one key column).
- Platforms: web, Android, iOS, and WebViews inside the apps. Git submodules that hold tracking code.
- The app release cadence and forced-update policy, and the old tools' contract end dates. Old app versions keep sending only to the old tools, so these decide when the cutover can finish.
- Experiments running in Amplitude Experiment and when they end.

Tell the user in a few lines what you found and which phase you will work on.

### Step 2: Work through the phase

Follow the phase's reference. Each phase ends with its checklist below. **Stop at the end of each phase and ask the user to review** before starting the next: the mapping files and the wrapper PR are decisions the user owns.

Before writing Hackle code, read the platform page listed in `../integrate-sdk/references/platforms.md` (relative to this skill's directory). The examples in `examples/` are a starting point, not a drop-in: method names and signatures change between SDK versions.

### Step 3: Report

At the end of every session, state:

- The phase and which checklist items are done
- What was verified and how (build, test, grep counts), and what was not
- What the user has to do next, outside the code (dashboard, release, flag changes)

## Phase checklists

A phase is done when every item is true.

**1. Mapping**

- [ ] Every Amplitude and Braze call on web, Android and iOS (submodules included) is in the mapping. The send-call grep lines equal the direct `locations` plus one per shared helper, and any other difference is explained in `note`. Calls through shared helpers and constant or enum event names are included.
- [ ] Every `hackle_key` passes the event key regex and the 128-character limit.
- [ ] Every renamed key has its original name recorded as the alias.
- [ ] One behavior is one row; an event that existed in only one tool leaves the other column empty.
- [ ] Objects, Korean keys, long strings and large numbers each have a conversion rule.
- [ ] The user has approved both files and has the list of aliases and descriptions to set.

**2. Install**

- [ ] All core funnel events go through the wrapper.
- [ ] The flag IDs are in the wrapper config, and flags are evaluated only when Hackle finishes initializing and when the app returns to the foreground.
- [ ] Sending to the old SDKs continues when Hackle is not ready.
- [ ] The WebView bridge is set only for the company's own domains, after the app SDK finishes initializing and before the page loads. On iOS the existing `UIDelegate` is passed along.
- [ ] Inside a WebView, the web code uses the app SDK key.
- [ ] Login and logout set the user ID of every SDK in one place. Logout clears the Hackle user ID; it does not reset the user.
- [ ] iOS push: Hackle handles first and passes anything else to Braze; the existing deep link code is unchanged.
- [ ] The build meets Hackle's platform requirements (see `references/wrapper.md`).

**After release**

- [ ] Web, Android and iOS events arrive in Hackle.
- [ ] WebView events are attributed to the same user as the app.
- [ ] Non-organic installs carry the MMP attribution properties.
- [ ] Aliases for renamed keys are registered in the dashboard.

**3. Parallel run**

- [ ] Per-event counts and user counts stayed within 2% of Amplitude for two weeks.
- [ ] Every `migration_dropped_keys` value was investigated and accepted.
- [ ] The dashboards people used are rebuilt in Hackle.
- [ ] Every running Braze campaign now sends from Hackle.
- [ ] Adoption of the new app version passed the agreed threshold.

**4. Cutover**

- [ ] `stop_amplitude` and `stop_braze` are at 100%.
- [ ] Hackle collection stayed normal for one week after that.
- [ ] The PR removing the Amplitude and Braze SDKs is merged.
- [ ] Deleting the cutover flags is scheduled.

## Limits

- The Hackle MCP cannot create feature flags or set event aliases. The user does these in the dashboard; give them the exact list. `event-list` shows which event keys have arrived, not the individual events.
- Campaigns, segments and experiments are rebuilt in Hackle by hand. Existing A/B test keys can be read with `experiment-list`, cohorts with `cohort-list`.
- When the user needs something the MCP cannot do, offer to send it to the Hackle team with `feedback-submit`.
