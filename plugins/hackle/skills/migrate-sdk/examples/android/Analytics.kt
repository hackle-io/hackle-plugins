// hackle-migration/Analytics.kt (핵심 부분)
object Analytics {
    var stopAmplitudeFlagId: Long = 0
    var stopBrazeFlagId: Long = 0
    @Volatile private var stopAmplitude = false
    @Volatile private var stopBraze = false

    // ① Hackle 초기화 완료 콜백: HackleApp.initializeApp(app, sdkKey) { Analytics.refreshFlags() }
    // ② 포그라운드 전환(ProcessLifecycleOwner ON_START)
    // 앱 시작 직후에만 판단하면 초기화 전이라 off로 나올 수 있다
    fun refreshFlags() {
        val hackle = runCatching { HackleApp.getInstance() }.getOrNull() ?: return // 초기화 전에는 getInstance()가 예외를 던진다
        stopAmplitude = hackle.isFeatureOn(stopAmplitudeFlagId)
        stopBraze = hackle.isFeatureOn(stopBrazeFlagId)
    }

    // hackleKey = 매핑표의 Hackle 이벤트 키. 기존 도구에는 키가 있는 경우에만 원래 이름으로 보낸다
    fun track(hackleKey: String, props: Map<String, Any?> = emptyMap(), value: Double? = null) {
        val rule = Mapping.events[hackleKey]
        if (BuildConfig.DEBUG) check(rule != null) { "매핑표에 없는 이벤트: $hackleKey" }
        val ampKey = rule?.amplitudeKey
        if (ampKey != null && !stopAmplitude) {
            amplitude.track(ampKey, Convert.rename(props, rule?.amplitudeProps))
        }
        val brazeKey = rule?.brazeKey
        if (brazeKey != null && !stopBraze) {
            Braze.getInstance(context).logCustomEvent(
                brazeKey, BrazeProperties(JSONObject(Convert.rename(props, rule?.brazeProps))))
        }

        val (hp, dropped) = Convert.toHackleProps(props, rule?.hackleProps.orEmpty()) // 웹 예제와 같은 규칙
        val builder = Event.builder(hackleKey)
        value?.let { builder.value(it) }
        hp.forEach { (k, v) -> builder.property(k, v) }
        if (dropped.isNotEmpty() && !stopAmplitude) builder.property("migration_dropped_keys", dropped)
        runCatching { HackleApp.getInstance().track(builder.build()) } // 초기화 전 호출로 앱이 죽지 않게 한다
    }

    // UTF-16 기준 1,024 유닛 이하, 서로게이트 쌍 보존
    fun truncate(s: String, max: Int = 1024): String {
        if (s.length <= max) return s
        val cut = if (Character.isHighSurrogate(s[max - 1])) max - 1 else max
        return s.substring(0, cut)
    }
}