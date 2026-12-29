# Braze → Hackle

Hackle examples use the JavaScript SDK. For other platforms the concept is the same and the syntax differs: read the platform page listed in `../../integrate-sdk/references/platforms.md`.

Braze is mostly a messaging tool, so this migration is less about events and more about identity, consent and push. Those three decide whether users can still be reached after the cutover.

## Find the usage

| Platform | Dependencies to look for | Code patterns to search |
| --- | --- | --- |
| Web | `@braze/web-sdk`, legacy `appboy-web-sdk`, CDN snippet | `braze.initialize(`, `braze.openSession(`, `braze.changeUser(`, `braze.logCustomEvent(`, `braze.logPurchase(`, `braze.getUser()`, `braze.automaticallyShowInAppMessages(`, `braze.subscribeTo`, `braze.requestPushPermission(`, `braze.getFeatureFlag(`; legacy `appboy.` |
| Android | `com.braze:android-sdk-ui`, legacy `com.appboy` | `Braze.getInstance(`, `.changeUser(`, `.logCustomEvent(`, `.logPurchase(`, `.currentUser`, `BrazeActivityLifecycleCallbackListener`, `BrazeFirebaseMessagingService`, `BrazeConfig`, `res/values/braze.xml`, `com_braze_` keys |
| iOS | `braze-swift-sdk` (`BrazeKit`, `BrazeUI`, `BrazeNotificationService`), legacy `Appboy-iOS-SDK` | `Braze(configuration:`, `.changeUser(userId:`, `.logCustomEvent(name:`, `.logPurchase(productId:`, `.user.set`, `.notifications.register(deviceToken:`, `BrazeInAppMessageUI`; legacy `Appboy.sharedInstance()` |
| React Native | `@braze/react-native-sdk` | `Braze.changeUser(`, `Braze.logCustomEvent(`, `Braze.logPurchase(`, `Braze.setCustomUserAttribute(` |
| Flutter | `braze_plugin` | `BrazePlugin()`, `.changeUser(`, `.logCustomEvent(` |
| Server | calls to `rest.iad-XX.braze.com` or `rest.fra-XX.braze.eu` | `/users/track`, `/users/identify`, `/campaigns/trigger/send`, `/canvas/trigger/send`, `/messages/send` |

Also check: service workers (`service-worker.js` importing Braze), the iOS Notification Service Extension target, `AndroidManifest.xml` services and metadata, ProGuard rules, and `BRAZE` / `APPBOY` in environment and config files.

## Mapping

### Setup and identity

| Braze | Hackle | Notes |
| --- | --- | --- |
| `braze.initialize(API_KEY, { baseUrl, ... })` | `Hackle.createInstance(SDK_KEY, config)` then `await hackleClient.onInitialized()` | No endpoint to configure |
| `braze.openSession()` | Nothing | Sessions are automatic |
| `braze.changeUser(userId)` | `await hackleClient.setUserId(userId)` | |
| No logout call in Braze | `await hackleClient.setUserId(undefined)` on logout | **Add this.** Braze apps usually have no logout handling, because Braze keeps the last user. Hackle needs the user ID cleared, or the next person on the device is recorded as the previous member |
| `braze.getUser().addAlias(name, label)` | `hackleClient.setUser({ userId, deviceId, identifiers: { label: name } })` | Additional identifiers are not merged into Hackle's unified ID. `setUser` overwrites the whole user, so pass the current user ID and device ID with it |
| `braze.getDeviceId()` | `hackleClient.getUser().deviceId` | |
| `braze.wipeData()` | `await hackleClient.resetUser()` | Also clears the properties stored on the server |
| `braze.disableSDK()` / `enableSDK()` | `hackleClient.setOptOutTracking(true / false)` | |
| `braze.requestImmediateDataFlush()` | No equivalent needed | |

### User attributes

Braze setters on `braze.getUser()` become property operations: `hackleClient.updateUserProperties(new PropertyOperationsBuilder()....build())`.

| Braze | Hackle | Notes |
| --- | --- | --- |
| `setCustomUserAttribute(k, v)` | `.set(k, v)` | Dates: send as an ISO string or a timestamp number. Nested objects: flatten |
| `setCustomUserAttribute(k, null)` | `.unset(k)` | |
| `incrementCustomUserAttribute(k, n)` | `.increment(k, n)` | |
| `addToCustomAttributeArray(k, v)` | `.append(k, v)` | Use `.appendOnce` if the array must not hold duplicates |
| `removeFromCustomAttributeArray(k, v)` | `.remove(k, v)` | |
| `setFirstName`, `setLastName`, `setEmail`, `setGender`, `setDateOfBirth`, `setCountry`, `setHomeCity`, `setLanguage` | `.set("first_name", v)` and so on, **only for the ones the user decides to keep** | Hackle has no built-in profile fields. These are personal data: ask before carrying each one over |
| `setPhoneNumber(v)` | `hackleClient.setPhoneNumber(v)` | A CRM property, stored on the server only. E.164; +82 assumed without a country code |
| `setLastKnownLocation(...)` | No equivalent | |

Limits: 128 user properties, names up to 128 characters and case-insensitive, string values up to 1024 characters.

### Events and purchases

| Braze | Hackle | Notes |
| --- | --- | --- |
| `logCustomEvent(name, props)` | `hackleClient.track({ key: name, properties: props })` | Up to 64 properties. Flatten nested objects |
| `logPurchase(productId, price, currency, quantity, props)` | `hackleClient.track({ key: REVENUE_KEY, value: price * quantity, properties: { product_id: productId, price, currency, quantity, ...props } })` | Hackle's `value` has no currency. If the app sells in several currencies, convert to one before sending and keep the original as properties. `REVENUE_KEY` is the wrapper's revenue key: agree on one that does not collide with an existing purchase event |

Event keys that Hackle campaigns will trigger on must match exactly. List the events Braze campaigns and Canvases are triggered by, and keep those names.

### Consent

Braze has one push subscription state and one email state per user. Hackle has a status per channel (push, Kakao, SMS), each split into **marketing** and **information**.

| Braze | Hackle |
| --- | --- |
| `setPushNotificationSubscriptionType("opted_in" / "subscribed")` | `updatePushSubscriptions` with `SUBSCRIBED` |
| `setPushNotificationSubscriptionType("unsubscribed")` | `updatePushSubscriptions` with `UNSUBSCRIBED` |
| SMS subscription groups | `updateSmsSubscriptions` |
| `setEmailNotificationSubscriptionType(...)` | No email channel in the SDK |

```javascript
const operations = new Hackle.HackleSubscriptionOperationsBuilder()
  .marketing(Hackle.HackleSubscriptionStatus.SUBSCRIBED)
  .information(Hackle.HackleSubscriptionStatus.SUBSCRIBED)
  .build();
hackleClient.updatePushSubscriptions(operations);
```

Ask the user how the single Braze state maps to marketing and information. A user who agreed to marketing push in Braze is `marketing: SUBSCRIBED`; whether that also means `information` is the service's decision, not a default.

Every user starts as `UNKNOWN` in Hackle. Set the status from the service's own consent records at login as well as where consent is changed, or consent collected before the migration is lost.

### Push

| Braze | Hackle |
| --- | --- |
| Android: `BrazeFirebaseMessagingService` in the manifest, `com_braze_firebase_cloud_messaging_*` config | Firebase Cloud Messaging set up in the app; the Hackle SDK collects the token after initialization and receives push through its own receiver, so an existing `FirebaseMessagingService` (Braze's or the app's own) stays as it is. Hackle pushes reach that service too: if the app's own service shows a notification for every message, return early there when `Hackle.isHacklePushMessage(message.toIntent())` is true, or the notification shows twice. Remove the Braze service entry only in the phase 4 cleanup: without it, Braze push stops during the parallel run |
| Android: notification icon and channel in `braze.xml` | Icon and color: `io_hackle_android_default_notification_small_icon`, `..._large_icon` and `..._color` metadata in the manifest. Channel: each Hackle message names a channel ID the app has declared; an ID the app does not have falls back to Hackle's default channel |
| iOS: `braze.notifications.register(deviceToken:)` | Pass the token to Hackle as well in `didRegisterForRemoteNotificationsWithDeviceToken`; `Hackle.setPushToken(deviceToken)` (works before initialization finishes), as in `examples/ios/PushDelegate.swift` |
| iOS: Braze notification delegate handling | Hackle first, then Braze, in the same delegate methods: `references/app.md` |
| iOS: `BrazeNotificationService` extension (rich push) | Hackle's rich push extension; see the iOS rich push page |
| Push deep links | See the platform's deep link page |
| Web push (`requestPushPermission`, service worker) | No equivalent. The Hackle JavaScript SDK has no web push |

The FCM project and APNs key must be registered in the Hackle dashboard. During a dual-run both SDKs can hold the token; make sure only one of them displays a given notification.

### In-app messages and other UI

| Braze | Hackle |
| --- | --- |
| `automaticallyShowInAppMessages()`, `BrazeInAppMessageUI` | Automatic after initialization: a message shows when its trigger event is tracked |
| `subscribeToInAppMessage(callback)`, in-app message delegates | In-app message listener; see the platform's in-app message listener page |
| Custom HTML in-app messages calling `brazeBridge` | Rebuild the message in Hackle. Bridge calls do not carry over |
| Content Cards, News Feed, Banners | No SDK equivalent. A notification inbox can be built with webhooks; see the docs page `crm-marketing/webhook-guide/use-cases/webhook-push-inbox` |

### Feature flags

| Braze | Hackle |
| --- | --- |
| `braze.getFeatureFlag(id).enabled` | `hackleClient.isFeatureOn(featureKey)` |
| Feature flag properties | Remote config |
| `braze.logFeatureFlagImpression(id)` | Automatic on evaluation |

Flags must be recreated in Hackle, which assigns their keys.

### Server-side API

| Braze REST | Hackle |
| --- | --- |
| `/users/track` (events, purchases, attributes) | A Hackle server SDK, or the HTTP API: `development-guide/http-api/api-track`, `development-guide/http-api/api-properties/general-properties` |
| `/campaigns/trigger/send`, `/messages/send` (push) | HTTP API push send: `development-guide/http-api/api-push-message-send` |
| Kakao or SMS through a Braze partner | HTTP API Kakao send: `development-guide/http-api/api-kakao-message-send` |
| `/canvas/trigger/send` | User journeys are built in the dashboard: `crm-marketing/user-journey-guide` |
| Email sends | No email channel. Email can be sent through webhooks: `crm-marketing/webhook-guide/use-cases/webhook-email-nhn` |
| Currents (event export) | Data Export: `data-link/data-integration-data-export` |

Server SDKs and the HTTP API use the **Server** SDK key, which is a secret.

## Braze-specific risks to raise

- **Reach drops at cutover.** Hackle can push only to users who opened an app version containing the Hackle SDK. Keep Braze sending to the rest until adoption is high enough.
- **Consent does not transfer.** See the Consent section.
- **No logout handling exists yet.** See the identity table.
- **Campaigns and Canvases are rebuilt by hand.** Move them during the parallel run as `references/cutover.md` describes.
