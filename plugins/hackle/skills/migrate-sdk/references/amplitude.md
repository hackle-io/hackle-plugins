# Amplitude → Hackle

Hackle examples use the JavaScript SDK. For other platforms the concept is the same and the syntax differs: read the platform page listed in `../../integrate-sdk/references/platforms.md`.

Amplitude's API differs between SDK generations. Confirm which one the project uses from its dependency file before mapping.

## Find the usage

| Platform | Dependencies to look for | Code patterns to search |
| --- | --- | --- |
| Web (current) | `@amplitude/analytics-browser`, `@amplitude/unified` | `amplitude.init(`, `amplitude.track(`, `amplitude.identify(`, `new amplitude.Identify(`, `amplitude.setUserId(`, `amplitude.reset(`, `amplitude.revenue(`, `amplitude.setGroup(`, named imports `{ init, track, identify, Identify, setUserId, reset }` |
| Web (legacy) | `amplitude-js`, CDN snippet with `amplitude.getInstance()` | `.logEvent(`, `.setUserProperties(`, `.identify(`, `.logRevenueV2(`, `.setUserId(`, `.regenerateDeviceId(` |
| React Native | `@amplitude/analytics-react-native` | same names as web (current) |
| Android | `com.amplitude:analytics-android` (current), `com.amplitude:android-sdk` (legacy) | `Amplitude(`, `.track(`, `.identify(`, `Identify()`, `.setUserId(`, `.reset()`, `.revenue(`; legacy `Amplitude.getInstance()`, `.logEvent(` |
| iOS | `AmplitudeSwift` (current), `Amplitude` pod (legacy) | `Amplitude(configuration:`, `.track(eventType:`, `.identify(identify:`, `.setUserId(userId:`, `.reset()`; legacy `Amplitude.instance()`, `logEvent` |
| Flutter | `amplitude_flutter` | `Amplitude(`, `.track(`, `.identify(`, `.setUserId(` |
| Server | `@amplitude/analytics-node`, `amplitude-analytics` (Python), `com.amplitude:java-sdk`, calls to `api2.amplitude.com/2/httpapi` | `track(`, `identify(`, `flush(` |
| Experiment | `@amplitude/experiment-js-client`, `@amplitude/experiment-node-server`, mobile experiment SDKs | `Experiment.initialize(`, `.fetch(`, `.variant(` |
| Other | `@amplitude/plugin-session-replay-browser`, `@amplitude/plugin-autocapture-browser`, tag manager templates | plugin registration with `amplitude.add(` |

Also search for `AMPLITUDE` in environment and config files.

## Mapping

### Setup and identity

| Amplitude | Hackle | Notes |
| --- | --- | --- |
| `init(API_KEY, options)` | `Hackle.createInstance(SDK_KEY, config)` then `await hackleClient.onInitialized()` | Hackle calls must wait for initialization |
| `init(API_KEY, userId)` | `createInstance(SDK_KEY, { user: { userId } })` | |
| `setUserId(id)` | `await hackleClient.setUserId(id)` | |
| `setDeviceId(id)` | `await hackleClient.setDeviceId(id)` | Only needed to keep the same device ID as the old data. Otherwise let Hackle manage it |
| `getDeviceId()`, `getUserId()` | `hackleClient.getUser().deviceId`, `.userId` | |
| `getSessionId()` | `hackleClient.getSessionId()` | Sessions are automatic. Timeout is set with the `sessionPolicy` config |
| `reset()` | `await hackleClient.setUserId(undefined)` | **Behavior differs.** Amplitude's `reset()` also issues a new device ID. Hackle's logout keeps the device ID, so the anonymous user stays the same device. Use `resetUser()` only if a brand-new anonymous user is required: it also clears the properties stored on the server |
| `setOptOut(true)` | `hackleClient.setOptOutTracking(true)` | Or `optOutTracking: true` in the config |
| `flush()` | No equivalent needed | |

### User properties

`amplitude.identify(new Identify()...)` becomes `hackleClient.updateUserProperties(new PropertyOperationsBuilder()....build())`.

| Amplitude `Identify` | Hackle `PropertyOperationsBuilder` |
| --- | --- |
| `.set(k, v)` | `.set(k, v)` |
| `.setOnce(k, v)` | `.setOnce(k, v)` |
| `.add(k, n)` | `.increment(k, n)` |
| `.append(k, v)` | `.append(k, v)` |
| `.prepend(k, v)` | `.prepend(k, v)` |
| `.postInsert(k, v)` | `.appendOnce(k, v)` |
| `.preInsert(k, v)` | `.prependOnce(k, v)` |
| `.remove(k, v)` | `.remove(k, v)` |
| `.unset(k)` | `.unset(k)` |
| `.clearAll()` | `.clearAll()` |
| Legacy `setUserProperties({...})` | One `.set(k, v)` per key |

Limits to check against the existing attributes: 128 user properties, names up to 128 characters and case-insensitive, string values up to 1024 characters.

### Events

| Amplitude | Hackle | Notes |
| --- | --- | --- |
| `track("Event Name", props)` | `hackleClient.track({ key: "Event Name", properties: props })` | Up to 64 properties. Values: boolean, string, number, array. Flatten nested objects |
| `track({ event_type, event_properties })` | same | |
| Legacy `logEvent(name, props)` | same | |
| `revenue(new Revenue().setProductId(p).setPrice(x).setQuantity(q).setRevenueType(t))` | `hackleClient.track({ key: REVENUE_KEY, value: x * q, properties: { product_id: p, price: x, quantity: q, revenue_type: t } })` | Hackle has no revenue object. The amount goes in `value`. `REVENUE_KEY` is the wrapper's revenue key: agree on one that does not collide with an existing purchase event |
| Event time, insert ID, IP and other event options | Not settable from the client SDK | |

### Automatic collection

| Amplitude | Hackle |
| --- | --- |
| Page views (`defaultTracking.pageViews`, autocapture) | `$page_view` and `$engagement` are automatic. Route changes of history-based routers are tracked too. To set page names by hand with `hackleClient.setCurrentPage({ pageName })`, turn off `automaticRouteTracking` in the config, or each view is counted twice |
| Sessions | `$session_start`, `$session_end` are automatic |
| App lifecycle (mobile) | `$app_install`, `$app_update`, `$app_open`, `$app_background` are automatic |
| Attribution (UTM) | Collected as campaign properties; see the docs page `event-management/properties/campaign-properties` |
| Form interactions, file downloads, element clicks (autocapture) | Not automatic. Add explicit `track` calls for the ones that are used in reports |

Amplitude's automatic events have names like `[Amplitude] Page Viewed`. They do not arrive in Hackle under those names: reports built on them must use the `$` events instead.

### No equivalent in the Hackle SDK

Report these in the gap list:

| Amplitude feature | Closest alternative |
| --- | --- |
| Groups and account-level analytics (`setGroup`, `groupIdentify`) | Store the group as a user property. No group-level analysis |
| Session Replay | None |
| Guides and Surveys | In-app messages cover announcements and prompts; surveys have no SDK equivalent |
| Custom plugins (`amplitude.add(...)`) for enrichment or routing | Do the enrichment before calling `track` |

### Amplitude Experiment

| Amplitude Experiment | Hackle |
| --- | --- |
| `Experiment.initialize(...)`, `await experiment.fetch(user)` | No separate client: the same Hackle client evaluates after initialization |
| `experiment.variant("flag-key").value` | `hackleClient.variation(experimentKey)` for an A/B test; `hackleClient.isFeatureOn(featureKey)` for a flag |
| Variant payload | Remote config, or the parameters of the variation |
| Exposure tracking | Automatic when the variation or flag is evaluated |

Experiments and flags must be recreated in Hackle, and Hackle assigns the keys. Get A/B test keys with the `experiment-list` tool. Users are assigned again under Hackle, so finish running experiments in Amplitude before moving them.

## The Amplitude plugin is not part of this migration

`@hackler/amplitude-plugin` forwards Amplitude Browser SDK calls to Hackle without call-site changes, but it does not forward revenue, group identify, `unset`, `clearAll` or array operations, and it sends Amplitude's names unchanged, so they never get Hackle-compliant keys. The wrapper in `references/wrapper.md` replaces it. Mention the plugin only if the user cannot change call sites at all, together with these limits.
