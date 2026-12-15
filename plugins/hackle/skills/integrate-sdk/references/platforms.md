# Hackle SDK platforms

Documentation lives at `https://docs.hackle.io/`. Append `.md` to any page path to get Markdown, e.g. `https://docs.hackle.io/development-guide/android.md`. `https://docs.hackle.io/llms.txt` lists section index files (`llms/section-*.txt`); the page paths are in those.

Read the platform page before writing code. Take versions from the package registry, not from this file.

## Detect the platform

| Signal in the repo | Platform | Package | Docs path | SDK key |
| --- | --- | --- | --- | --- |
| `package.json` with `next` | Next.js | `@hackler/react-sdk` (npm) | `development-guide/nextjs-index` | App/Browser |
| `package.json` with `react-native` | React Native | `@hackler/react-native-sdk` (npm) | `development-guide/react-native` | App/Browser |
| `package.json` with `react` | React | `@hackler/react-sdk` (npm) | `development-guide/react` | App/Browser |
| `package.json`, browser code, other framework (Vue, Angular, Svelte, plain) | JavaScript | `@hackler/javascript-sdk` (npm) | `development-guide/javascript` | App/Browser |
| `build.gradle(.kts)` with an Android application plugin | Android | `io.hackle:hackle-android-sdk` (Maven Central) | `development-guide/android` | App/Browser |
| `.xcodeproj`, `Package.swift`, `Podfile` | iOS | `https://github.com/hackle-io/hackle-ios-sdk.git` (Swift Package Manager; CocoaPods is no longer supported) | `development-guide/ios` | App/Browser |
| `pubspec.yaml` | Flutter | `hackle` (pub.dev) | `development-guide/flutter` | App/Browser |
| Unity project (`Assets/`, `ProjectSettings/`) | Unity | see docs | `development-guide/unity` | App/Browser |
| `package.json`, server code (Express, Nest, ...) | Node.js | `@hackler/javascript-sdk` (npm) | `development-guide/nodejs` | Server |
| `build.gradle(.kts)` / `pom.xml`, JVM server | Java / Kotlin | `io.hackle:hackle-server-sdk` (Maven Central) | `development-guide/java-kotlin` | Server |
| `requirements.txt`, `pyproject.toml` | Python | see docs | `development-guide/python` | Server |
| `go.mod` | Go | see docs | `development-guide/go` | Server |
| `composer.json` | PHP | see docs | `development-guide/php` | Server |
| `Gemfile` | Ruby | see docs | `development-guide/ruby` | Server |
| No SDK possible (other language, batch job) | HTTP API | - | `development-guide/http-api/overview` | Server |
| Tags managed in Google Tag Manager | GTM | - | `development-guide/google-tag-manager` | App/Browser |
| Cafe24 or imweb store | No-code integration | - | `cafe-24/integration`, `imweb/integration` | - |

Check `next` and `react-native` before `react`: those projects also depend on `react`.

A web app inside a native app's WebView needs the bridge described in the platform's webapp-integration page, not two independent SDKs.

## Topic pages

Each client platform has the same set of topic pages under its own path. Exact file names differ per platform; look them up in the section index files. Next.js has no topic pages of its own: use the React ones.

| Topic | Path pattern |
| --- | --- |
| Install and initialize | `development-guide/<platform>` |
| User ID, device ID, properties | `development-guide/<platform>/user-identifier` |
| Phone number, marketing consent | `development-guide/<platform>/user-identifier/...-user-info-crm` |
| Event tracking | `development-guide/<platform>/event-tracking` |
| Page / screen tracking | `development-guide/<platform>/event-tracking/...-track-page` or `...-track-screen` |
| A/B test, feature flag, remote config | `...-variation`, `...-feature-flag`, `...-remote-config` |
| In-app messages | `development-guide/<platform>/in-app-message` |
| Push messages (Android, iOS, React Native, Flutter) | `...push-message...` |
| Opt-out | `...-optout` |
| User explorer dev tool | `...-user-explorer` |

Cross-platform background:

| Topic | Path |
| --- | --- |
| Client vs server SDK | `development-guide/sdk/client-vs-server` |
| Keys used by the SDK | `development-guide/sdk/get-your-key` |
| Identifiers and the unified Hackle ID | `getting-started/user-identifier`, `getting-started/user-identifier/hackle-id` |
| Automatically collected events | `event-management/hackle-event` |
| Event auto-registration | `event-management/event-auto-regist` |
| CRM consent model | `development-guide/sdk/user-identifier/crm-subscription` |

## Concepts shared by every client SDK

| Concept | Behavior |
| --- | --- |
| Device ID | Created and stored by the SDK. Can be overridden. |
| User ID | Set on login, cleared on logout. |
| Reset user | Clears identifiers and properties, including properties stored on the server. Not a logout. |
| User properties | Updated with property operations: `set`, `setOnce`, `unset`, `increment`, `append`, `appendOnce`, `prepend`, `prependOnce`, `remove`, `clearAll`. |
| Event | A key, an optional numeric `value`, and optional properties. |
| CRM properties | Phone number and consent status. Stored on the server only, and not cleared by reset user or `clearAll`. They have their own unset functions. |
| Consent status | `SUBSCRIBED`, `UNSUBSCRIBED`, `UNKNOWN` (default), set separately for marketing and information, per channel (push, Kakao, SMS). |

## JavaScript reference (browser)

Checked against the SDK source. Other platforms use the same concepts with different syntax; read their pages.

```javascript
import * as Hackle from "@hackler/javascript-sdk";

// Initialize once. `debug: true` logs every SDK action to the console.
const hackleClient = Hackle.createInstance(BROWSER_SDK_KEY, { debug: isDevelopment });
await hackleClient.onInitialized();

// Login / logout. These return a Promise; await them.
await hackleClient.setUserId("member-142");
await hackleClient.setUserId(undefined);

// User properties
const operations = new Hackle.PropertyOperationsBuilder()
  .set("grade", "GOLD")
  .setOnce("sign_up_date", "2026-01-15")
  .increment("order_count", 1)
  .build();
await hackleClient.updateUserProperties(operations);

// Event with a summable value and properties
hackleClient.track({
  key: "purchase",
  value: 32000,
  properties: { pay_method: "CARD", item_count: 2 },
});

// Manual page tracking for single-page apps
hackleClient.setCurrentPage({ pageName: "Product Detail" });

// CRM: phone number and consent
hackleClient.setPhoneNumber("+821012341234");
const subscriptions = new Hackle.HackleSubscriptionOperationsBuilder()
  .marketing(Hackle.HackleSubscriptionStatus.SUBSCRIBED)
  .information(Hackle.HackleSubscriptionStatus.SUBSCRIBED)
  .build();
hackleClient.updatePushSubscriptions(subscriptions); // also updateKakaoSubscriptions, updateSmsSubscriptions

// Tracking opt-out
hackleClient.setOptOutTracking(true);
```

Notes:

- `onReady(callback)`, `setUserProperty` and `setUserProperties` are deprecated. Use `onInitialized()` and `updateUserProperties`.
- React and Next.js wrap the same client: `createInstance` plus `<HackleProvider hackleClient={...}>`, with hooks for use inside components.
- The JavaScript SDK has no web push. Push is available on Android, iOS, React Native and Flutter.

## Known errors in the docs

Follow the SDK, not the page, where they disagree:

- Some React pages import from `@hackle/react-sdk`. The package is `@hackler/react-sdk`.
- The consent status table lists `SUBSCRIPTION` / `UNSUBSCRIPTION`. The SDK values are `SUBSCRIBED` / `UNSUBSCRIBED`, as the code examples on the same page use.
