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

A web app inside a native app's WebView needs the bridge described in the platform's webapp-integration page, not two independent SDKs. Set the bridge and load the page after the app SDK has finished initializing.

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

## Platform notes

Pitfalls seen in real integrations that the docs pages do not stress. Read the section for the platform at hand; the docs page stays the API reference.

### JavaScript (browser), React, Next.js

- Wait with `onInitialized()` (`onReady` is deprecated). Calls made from code outside any React provider, such as an existing tracking wrapper, are chained after it in order, so the user ID is set before the events that follow.
- Server-rendered frameworks (Next.js and similar): create the client in the browser only, behind `typeof window !== "undefined"`. A `"use client"` file is still rendered on the server, and a client created at module scope there starts a second SDK inside the server process. Keep the check even where the docs example omits it. A client created on the server on purpose (to evaluate remote config there) is different: leave it.
- `HackleProvider` renders nothing until initialization finishes (up to a few seconds); with its SSR option it renders before initialization, so its hooks do not wait either. Add the provider when A/B tests or feature flags need its hooks; plain event tracking through a client module does not need it.
- Page tracking: the SDK tracks route changes of history-based routers by default; manual page tracking on top counts each view twice. The page name is the document title read when the URL changes: when every route has the same title, or the framework sets the title after the URL changes (Next.js App Router does), turn off automatic route tracking and set the page name per route.
- React effects: a child's effect runs before its parent's, so a view event from a child can be queued before a user ID restored in a provider's effect; restore it in a layout effect or before the first render. Strict mode runs effects twice in development: guard effect-based events so the debug log does not show each twice.
- Next.js builds rewrite `tsconfig.json` and add `next-env.d.ts`; say so, so they are not mistaken for your edits.
- The JavaScript SDK has no web push. Push is available on Android, iOS, React Native and Flutter.

### React Native

- An app that switches screens with state instead of a navigator gets no automatic screen views; screen names must be set by hand, or the funnel step needs its own event.
- The SDK loads a native module on import, so Jest tests that import it need a module mock.
- After adding the SDK, rebuild the native app (and run `pod install` on iOS).

## Known errors in the docs

Follow the SDK, not the page, where they disagree:

- Some React pages import from `@hackle/react-sdk`. The package is `@hackler/react-sdk`.
- The consent status table lists `SUBSCRIPTION` / `UNSUBSCRIPTION`. The SDK values are `SUBSCRIBED` / `UNSUBSCRIBED`, as the code examples on the same page use.
