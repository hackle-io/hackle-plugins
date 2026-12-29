// hackle-migration/HackleAttributionBridge.kt
object HackleAttributionBridge {
    data class AppsFlyerOptions(val devKey: String)
    data class AirbridgeOptions(val appName: String, val sdkToken: String)

    @Volatile private var hackle: HackleApp? = null
    private val pending = mutableListOf<(HackleApp) -> Unit>()

    // Application.onCreate에서 한 번 호출.
    // Analytics.stopAmplitudeFlagId·stopBrazeFlagId는 start()보다 먼저 설정한다(초기화 완료 시 판단에 쓰임)
    fun start(app: Application, hackleSdkKey: String,
              appsFlyer: AppsFlyerOptions? = null, airbridge: AirbridgeOptions? = null) {
        airbridge?.let { initAirbridge(app, it) }
        // deviceId는 initializeApp 반환 직후 사용 가능 → MMP를 기다리지 않고 바로 시작
        val h = HackleApp.initializeApp(app, hackleSdkKey) {
            synchronized(pending) { hackle = HackleApp.getInstance() }
            Analytics.refreshFlags() // 래퍼 전환 플래그는 초기화 완료 시점에 판단
            flushPending() // 대기열은 Hackle 사용자 속성 저장에만 사용
        }
        appsFlyer?.let { initAppsFlyer(app, h, it) }
        airbridge?.let {
            Airbridge.fetchDeviceUUID(onSuccess = { uuid -> updateProps { set("ab_device_uuid", uuid) } })
        }
    }

    private fun initAppsFlyer(app: Application, h: HackleApp, opt: AppsFlyerOptions) {
        val af = AppsFlyerLib.getInstance()
        af.setAdditionalData(hashMapOf<String, Any>("hackleCustomId" to h.deviceId)) // start() 전
        af.init(opt.devKey, object : AppsFlyerConversionListener {
            override fun onConversionDataSuccess(data: MutableMap<String, Any>?) {
                data ?: return
                val first = data["is_first_launch"]?.toString()?.toBoolean() ?: false
                saveAttribution("af", mapOf(
                    "status" to data["af_status"], "media_source" to data["media_source"],
                    "campaign" to data["campaign"], "adset" to (data["adset"] ?: data["af_adset"]),
                    "ad" to data["af_ad"], "channel" to data["af_channel"]), first)
            }
            override fun onConversionDataFail(error: String?) {}
            override fun onAppOpenAttribution(data: MutableMap<String, String>?) {
                data ?: return
                saveAttribution("af", mapOf(
                    "media_source" to (data["media_source"] ?: data["pid"]),
                    "campaign" to (data["campaign"] ?: data["c"])), firstTouch = false)
            }
            override fun onAttributionFailure(error: String?) {}
        }, app)
        af.start(app)
        af.getAppsFlyerUID(app)?.let { uid -> updateProps { set("af_uid", uid) } }
    }

    private fun initAirbridge(app: Application, opt: AirbridgeOptions) {
        val option = AirbridgeOptionBuilder(opt.appName, opt.sdkToken)
            .setOnAttributionReceived(object : OnAttributionResultReceiveListener {
                override fun onAttributionResultReceived(result: Map<String, String>) {
                    saveAttribution("ab", mapOf(
                        "channel" to result["attributedChannel"], "campaign" to result["attributedCampaign"],
                        "ad_group" to result["attributedAdGroup"], "ad_creative" to result["attributedAdCreative"]),
                        firstTouch = true)
                }
            })
            .build()
        Airbridge.initializeSDK(app, option)
    }

    fun onLogin(userId: String) {
        runCatching { AppsFlyerLib.getInstance().setCustomerUserId(userId) }
        runCatching { Airbridge.setUserID(userId) }
        // withHackle을 일부러 쓰지 않는다. setUserId는 초기화 완료 전에도 바로 적용되고,
        // 대기열에 넣으면 그 사이의 track 이벤트가 바뀌기 전 사용자로 기록된다.
        // start() 전에는 getInstance()가 예외를 던지므로 runCatching으로 감싼다(호출은 무시된다)
        runCatching { HackleApp.getInstance().setUserId(userId) }
    }

    fun onLogout() {
        runCatching { AppsFlyerLib.getInstance().setCustomerUserId(null) }
        runCatching { Airbridge.clearUser() }
        // onLogin과 같은 이유로 withHackle을 쓰지 않는다
        runCatching { HackleApp.getInstance().setUserId(null) } // resetUser는 서버의 사용자 속성까지 지운다
    }

    // {source}_first_{key}는 처음 한 번만(setOnce), {source}_last_{key}는 매번(set)
    private fun saveAttribution(source: String, touch: Map<String, Any?>, firstTouch: Boolean) {
        val clean = touch.mapNotNull { (k, v) ->
            v?.toString()?.trim()?.takeIf { it.isNotEmpty() && it != "null" }?.let { k to it }
        }
        if (clean.isEmpty()) return
        updateProps {
            clean.forEach { (k, v) ->
                if (firstTouch) setOnce("${source}_first_$k", v)
                set("${source}_last_$k", v)
            }
        }
    }

    private fun withHackle(block: (HackleApp) -> Unit) {
        // 확인과 추가를 한 락에서 해야 flushPending과 겹쳐도 작업이 남지 않는다
        val h = synchronized(pending) { hackle.also { if (it == null) pending += block } }
        if (h != null) block(h)
    }

    private fun flushPending() {
        val h = hackle ?: return
        val jobs = synchronized(pending) { pending.toList().also { pending.clear() } }
        jobs.forEach { runCatching { it(h) } }
    }

    private fun updateProps(build: PropertyOperations.Builder.() -> Unit) {
        withHackle { h -> h.updateUserProperties(PropertyOperations.builder().apply(build).build()) }
    }
}