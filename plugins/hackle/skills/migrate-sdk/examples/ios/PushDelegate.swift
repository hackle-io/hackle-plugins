// AppDelegate.swift — Braze와 Hackle 푸시를 함께 처리
import Hackle
import UserNotifications

func application(_ application: UIApplication,
                 didRegisterForRemoteNotificationsWithDeviceToken deviceToken: Data) {
    Hackle.setPushToken(deviceToken)
    AppDelegate.braze?.notifications.register(deviceToken: deviceToken)
}

extension AppDelegate: UNUserNotificationCenterDelegate {
    // 앱이 켜져 있을 때 도착한 알림
    func userNotificationCenter(_ center: UNUserNotificationCenter,
                                willPresent notification: UNNotification,
                                withCompletionHandler completionHandler: @escaping (UNNotificationPresentationOptions) -> Void) {
        if Hackle.userNotificationCenter(center: center, willPresent: notification,
                                         withCompletionHandler: completionHandler) {
            return // Hackle 푸시
        }
        AppDelegate.braze?.notifications.handleForegroundNotification(notification: notification)
        completionHandler([.list, .banner]) // Braze·기존 알림 표시 (iOS 13 이하는 [.alert])
    }

    // 알림을 눌렀을 때
    func userNotificationCenter(_ center: UNUserNotificationCenter,
                                didReceive response: UNNotificationResponse,
                                withCompletionHandler completionHandler: @escaping () -> Void) {
        if Hackle.handleNotification(response: response) != nil {
            completionHandler() // Hackle 푸시
            return
        }
        if let braze = AppDelegate.braze,
           braze.notifications.handleUserNotification(response: response,
                                                     withCompletionHandler: completionHandler) {
            return // Braze 푸시
        }
        completionHandler()
    }
}

// 푸시·인앱 메시지 링크를 앱의 기존 라우터로 (SDK 4.4.0 이상)
final class HackleLinkHandler: HackleDelegate {
    @MainActor func handleURL(_ context: HackleURLContext) {
        DeepLinkRouter.open(context.url) // 기존 딥링크 처리 함수
    }
}
// Hackle.initialize 뒤에 등록. 초기화 전에 눌린 푸시 링크도 받으려면
// Info.plist에 HackleDeferPushLinkUntilInitialized(Boolean) = YES
Hackle.setDelegate(HackleLinkHandler())