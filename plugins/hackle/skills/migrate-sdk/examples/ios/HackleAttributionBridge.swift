// hackle-migration/HackleAttributionBridge.swift
import Foundation
import UIKit
import Hackle
import AppsFlyerLib
import Airbridge

// hackle·pending은 lock으로 보호한다
final class HackleAttributionBridge: NSObject, AppsFlyerLibDelegate, @unchecked Sendable {
    static let shared = HackleAttributionBridge()
    struct AppsFlyerOptions { let devKey: String; let appleAppId: String }
    struct AirbridgeOptions { let appName: String; let sdkToken: String }

    private var hackle: HackleApp?
    private var pending: [(HackleApp) -> Void] = []
    private let lock = NSLock()

    // didFinishLaunching에서 한 번 호출.
    // Analytics.stopAmplitudeFlagId·stopBrazeFlagId는 start()보다 먼저 설정한다(초기화 완료 시 판단에 쓰임)
    func start(hackleSdkKey: String, appsFlyer: AppsFlyerOptions? = nil, airbridge: AirbridgeOptions? = nil) {
        if let ab = airbridge { initAirbridge(ab) }
        Hackle.initialize(sdkKey: hackleSdkKey) { [weak self] in
            guard let self = self, let app = Hackle.app() else { return }
            self.lock.lock(); self.hackle = app; self.lock.unlock()
            Analytics.refreshFlags() // 래퍼 전환 플래그는 초기화 완료 시점에 판단
            self.flushPending() // 대기열은 Hackle 사용자 속성 저장에만 사용
        }
        // deviceId는 initialize 호출 직후 사용 가능 → MMP를 기다리지 않고 바로 시작
        if let app = Hackle.app(), let af = appsFlyer { initAppsFlyer(app, af) }
        if airbridge != nil {
            // onSuccess·onFailure를 이름으로 넘긴다(후행 클로저는 onFailure에 붙는다)
            _ = Airbridge.fetchDeviceUUID(
                onSuccess: { [weak self] uuid in self?.updateProps { $0.set("ab_device_uuid", uuid) } },
                onFailure: { _ in })
        }
    }

    private func initAppsFlyer(_ app: HackleApp, _ opt: AppsFlyerOptions) {
        let af = AppsFlyerLib.shared()
        af.appsFlyerDevKey = opt.devKey
        af.appleAppID = opt.appleAppId
        af.delegate = self
        af.customData = ["hackleCustomId": app.deviceId] // start() 전
        // start()는 앱이 활성화될 때마다 호출(첫 실행 포함)
        NotificationCenter.default.addObserver(self, selector: #selector(onBecomeActive),
                                               name: UIApplication.didBecomeActiveNotification, object: nil)
        updateProps { $0.set("af_uid", af.getAppsFlyerUID()) }
    }

    @objc private func onBecomeActive() { AppsFlyerLib.shared().start() }

    private func initAirbridge(_ opt: AirbridgeOptions) {
        let option = AirbridgeOptionBuilder(name: opt.appName, token: opt.sdkToken)
            .setOnAttributionReceived { [weak self] r in
                self?.saveAttribution(source: "ab", touch: [
                    "channel": r["attributedChannel"], "campaign": r["attributedCampaign"],
                    "ad_group": r["attributedAdGroup"], "ad_creative": r["attributedAdCreative"]],
                    firstTouch: true)
            }
            .build()
        Airbridge.initializeSDK(option: option)
    }

    func onLogin(userId: String) {
        AppsFlyerLib.shared().customerUserID = userId
        Airbridge.setUserID(userId)
        // withHackle을 일부러 쓰지 않는다. setUserId는 초기화 완료 전에도 바로 적용되고,
        // 대기열에 넣으면 그 사이의 track 이벤트가 바뀌기 전 사용자로 기록된다. start() 이후에 호출할 것
        Hackle.app()?.setUserId(userId: userId) {}
    }

    func onLogout() {
        AppsFlyerLib.shared().customerUserID = nil
        Airbridge.clearUser()
        // onLogin과 같은 이유로 withHackle을 쓰지 않는다
        Hackle.app()?.setUserId(userId: nil) {} // resetUser는 서버의 사용자 속성까지 지운다
    }

    // AppsFlyerLibDelegate
    func onConversionDataSuccess(_ data: [AnyHashable: Any]) {
        saveAttribution(source: "af", touch: [
            "status": data["af_status"], "media_source": data["media_source"],
            "campaign": data["campaign"], "adset": data["adset"] ?? data["af_adset"],
            "ad": data["af_ad"], "channel": data["af_channel"]],
            firstTouch: (data["is_first_launch"] as? Bool) ?? false)
    }
    func onConversionDataFail(_ error: Error) {}
    func onAppOpenAttribution(_ data: [AnyHashable: Any]) {
        saveAttribution(source: "af", touch: [
            "media_source": data["media_source"] ?? data["pid"],
            "campaign": data["campaign"] ?? data["c"]], firstTouch: false)
    }

    private func saveAttribution(source: String, touch: [String: Any?], firstTouch: Bool) {
        let clean: [(String, String)] = touch.compactMap { k, v in
            guard let v = v, let s = (v as? CustomStringConvertible)?.description
                    .trimmingCharacters(in: .whitespaces), !s.isEmpty, s != "null" else { return nil }
            return (k, s)
        }
        guard !clean.isEmpty else { return }
        updateProps { b in
            for (k, v) in clean {
                if firstTouch { b.setOnce("\(source)_first_\(k)", v) }
                b.set("\(source)_last_\(k)", v)
            }
        }
    }

    private func withHackle(_ block: @escaping (HackleApp) -> Void) {
        lock.lock()
        if let h = hackle { lock.unlock(); block(h) } else { pending.append(block); lock.unlock() }
    }

    private func flushPending() {
        lock.lock(); let jobs = pending; pending.removeAll(); let h = hackle; lock.unlock()
        guard let app = h else { return }
        jobs.forEach { $0(app) }
    }

    private func updateProps(_ build: @escaping (PropertyOperationsBuilder) -> Void) {
        withHackle { app in
            let b = PropertyOperations.builder()
            build(b)
            app.updateUserProperties(operations: b.build()) {}
        }
    }
}