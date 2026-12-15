// hackle-migration/Analytics.swift (핵심 부분)
enum Analytics {
    static var stopAmplitudeFlagId = 0
    static var stopBrazeFlagId = 0
    private static var stopAmplitude = false
    private static var stopBraze = false

    // ① Hackle 초기화 완료 콜백: Hackle.initialize(sdkKey: key) { Analytics.refreshFlags() }
    // ② didBecomeActive
    // Hackle.app()은 initialize 호출 직후부터 값이 있지만, 초기화 완료 전에는 플래그가 off로 나온다
    static func refreshFlags() {
        guard let hackle = Hackle.app() else { return } // initialize 호출 전
        stopAmplitude = hackle.isFeatureOn(featureKey: stopAmplitudeFlagId)
        stopBraze = hackle.isFeatureOn(featureKey: stopBrazeFlagId)
    }

    // hackleKey = 매핑표의 Hackle 이벤트 키. 기존 도구에는 키가 있는 경우에만 원래 이름으로 보낸다
    static func track(_ hackleKey: String, props: [String: Any] = [:], value: Double? = nil) {
        let rule = Mapping.events[hackleKey]
        assert(rule != nil, "매핑표에 없는 이벤트: \(hackleKey)") // 디버그 빌드에서만 동작
        if let ampKey = rule?.amplitudeKey, !stopAmplitude {
            amplitude.track(eventType: ampKey, eventProperties: Convert.rename(props, rule?.amplitudeProps))
        }
        if let brazeKey = rule?.brazeKey, !stopBraze {
            AppDelegate.braze?.logCustomEvent(name: brazeKey, properties: Convert.rename(props, rule?.brazeProps))
        }

        var (hp, dropped) = Convert.toHackleProps(props, rename: rule?.hackleProps ?? [:]) // 웹 예제와 같은 규칙
        if !dropped.isEmpty && !stopAmplitude { hp["migration_dropped_keys"] = dropped }
        let event = value.map { Hackle.event(key: hackleKey, value: $0, properties: hp) }
            ?? Hackle.event(key: hackleKey, properties: hp)
        Hackle.app()?.track(event: event)
    }

    // UTF-16 기준 1,024 유닛 이하, 서로게이트 쌍 보존
    static func truncate(_ s: String, max: Int = 1024) -> String {
        let units = Array(s.utf16)
        if units.count <= max { return s }
        var cut = max
        if UTF16.isLeadSurrogate(units[cut - 1]) { cut -= 1 }
        return String(utf16CodeUnits: Array(units[0..<cut]), count: cut)
    }
}