# Phase 2, apps: WebViews, MMP and push

Besides the wrapper, apps need three connections: WebView screens tied to the same user as the app, AppsFlyer / Airbridge attribution brought into Hackle, and Braze and Hackle push working side by side. Skip the parts the app does not use.

## WebView bridge

With the WebView bridge, the app's Hackle SDK collects the events of the Hackle JavaScript SDK running in the WebView page. A user moving between native and WebView screens stays one user.

```kotlin
// Android: before loadUrl
Hackle.app.setWebViewBridge(webView)
webView.loadUrl(url)
```

```swift
// iOS: pass the existing UIDelegate along if there is one
Hackle.app()?.setWebViewBridge(webView, existingUIDelegate)
```

- The JavaScript SDK in a WebView page must use the **app SDK key**, the same as the app. The web wrapper uses the app key inside a WebView and the web key in a normal browser. Detect the WebView the way the app already does (a User-Agent token, ...).
- Only for WebViews of the company's own domains. Not for payment pages or external pages.
- If the app has a common WebView base class or factory, set it there, once.
- For automatic page views inside WebViews, turn on `automaticScreenTracking` in `HackleWebViewConfig` (version requirements in `references/wrapper.md`).

Read the platform's webapp-integration page before writing this.

## AppsFlyer and Airbridge

Keep the MMP SDK. Store its attribution and identifiers as Hackle user properties, so funnels can be split by acquisition channel.

- First touch is saved once (`setOnce`), last touch every time (`set`). Names carry the source (`af`, `ab`) and the touch (`first`, `last`): `af_first_campaign`, `ab_last_channel`.
- With AppsFlyer's official integration (postback), pass the Hackle device ID to AppsFlyer under the key `hackleCustomId`, before AppsFlyer `start()`.
- Start the MMP right away; do not wait for Hackle initialization to finish. The Hackle device ID is available right after initialization is called. Waiting delays first-launch attribution and deep links.
- On iOS, call AppsFlyer `start()` every time the app becomes active.
- Login and logout set the user ID of Hackle, AppsFlyer and Airbridge in one place.

Examples: `examples/android/HackleAttributionBridge.kt`, `examples/ios/HackleAttributionBridge.swift`. They initialize Hackle too; if the app already initializes Hackle elsewhere, adapt only the initialization part. With only one MMP, pass only its options. The Airbridge calls follow the Airbridge SDK v4 API; check them against the version the app uses.

## Push alongside Braze

- **Android**: nothing to add. Hackle receives push through its own receiver and ignores pushes that are not Hackle's, so it does not interfere with Braze.
- **iOS**: in the notification handling code, let Hackle handle first and pass anything that is not a Hackle push to Braze. `Hackle.userNotificationCenter(...)` returns whether it handled the notification; `Hackle.handleNotification(response:)` returns nil for a non-Hackle push.
- Push links: connect them to the app's existing deep link router with `HackleDelegate` (SDK 4.4.0 or later). Do not change the existing deep link code.
- If Braze push automation (`configuration.push.automation`) is on, Braze handles its own notifications and these delegate methods are not called for them: leave out the Braze lines and add only the Hackle handling. The automation handles only Braze notifications, so it does not conflict with Hackle.

Example: `examples/ios/PushDelegate.swift`. The Hackle methods were checked against the Hackle iOS SDK source, the Braze ones against Braze's manual push handling docs. For the push token, the iOS push docs show `Hackle.app()?.setPushToken(deviceToken)`; the example uses the static `Hackle.setPushToken(deviceToken)`, which the SDK also provides and which keeps the token even when it arrives before Hackle initialization finishes.

The FCM project and APNs key must be registered in the Hackle dashboard by the user.
