package com.example.myflight.ui.i18n

import android.content.Context
import androidx.compose.runtime.staticCompositionLocalOf

enum class AppLang(val code: String, val displayLabel: String) {
    EN("en", "English"),
    JA("ja", "日本語")
}

data class UiStrings(
    val lang: AppLang,
    val navHome: String,
    val navFlights: String,
    val navMap: String,
    val navAi: String,
    val account: String,
    val settingsTitle: String,
    val connectedPrefix: String,
    val disconnectedLabel: String,
    val done: String,
    val syncBtn: String,
    val languageLabel: String,
    val gateDelayAlerts: String,
    val metricUnits24h: String,
    val travelerProfile: String,
    val savedFlightsSynced: (Int) -> String,
    val close: String,
    val searchFavPlaceholder: String,
    val upcomingFlight: String,
    val yourFavouriteFlights: String,
    val savedCount: (Int) -> String,
    val favMatching: (String) -> String,
    val noFavMatch: String,
    val noFavYet: String,
    val searchAllFlights: String,
    val showLess: String,
    val andMore: (Int) -> String,
    val airportMap: String,
    val security: String,
    val fastTrack: String,
    val amenities: String,
    val foodAndLounge: String,
    val flightGuide: String,
    val searchFlightsPlaceholder: String,
    val allChip: (Int) -> String,
    val departuresChip: (Int) -> String,
    val arrivalsChip: (Int) -> String,
    val noSavedFlightsMsg: String,
    val noFlightsFoundMsg: (String) -> String,
    val serverLive: String,
    val serverOffline: String,
    val refresh: String,
    val selectedTag: String,
    val selectTag: String,
    val loadingBoardTitle: (String) -> String,
    val serverUnavailableTitle: String,
    val connectToServerBtn: String,
    val departureCard: String,
    val arrivalCard: String,
    val gateLabel: String,
    val infoLabel: String,
    val localTime: String,
    val providerCard: String,
    val statusCard: String,
    val zoneGate: String,
    val zoneSecurity: String,
    val zoneHelp: String,
    val zoneTable: String,
    val askAiGreetingEmpty: String,
    val askAiGreetingFlight: (String, String, String, String, String) -> String,
    val askAiPlaceholder: String,
    val askAiDetach: String,
    val statusMap: (String) -> String
)

private val EnglishStrings = UiStrings(
    lang = AppLang.EN,
    navHome = "Home",
    navFlights = "Flights",
    navMap = "Map",
    navAi = "Ask AI",
    account = "Account",
    settingsTitle = "Remote Gateway Server",
    connectedPrefix = "Connected • ",
    disconnectedLabel = "Server disconnected",
    done = "Done",
    syncBtn = "Sync",
    languageLabel = "Language",
    gateDelayAlerts = "Gate & Delay Push Alerts",
    metricUnits24h = "24-Hour Time & Metric Units",
    travelerProfile = "Traveler Profile",
    savedFlightsSynced = { n -> "$n saved flights synced" },
    close = "Close",
    searchFavPlaceholder = "Search favourite flights",
    upcomingFlight = "Upcoming flight",
    yourFavouriteFlights = "Your favourite flights:",
    savedCount = { n -> "$n saved" },
    favMatching = { q -> "Favourites matching \"$q\":" },
    noFavMatch = "No matching favourite flights found.",
    noFavYet = "No saved flights yet.",
    searchAllFlights = "Search all flights →",
    showLess = "Show less",
    andMore = { n -> "and $n more.." },
    airportMap = "Airport Map",
    security = "Security",
    fastTrack = "Fast Track",
    amenities = "Amenities",
    foodAndLounge = "Food & Lounge",
    flightGuide = "Flight Guide",
    searchFlightsPlaceholder = "Callsign, ICAO24 or airport",
    allChip = { n -> "All ($n)" },
    departuresChip = { n -> "Departures ($n)" },
    arrivalsChip = { n -> "Arrivals ($n)" },
    noSavedFlightsMsg = "No saved flights yet.\nTap the bookmark icon on any flight to save it.",
    noFlightsFoundMsg = { hub -> "No matching flights found at $hub." },
    serverLive = "Gateway Remote Server • Live",
    serverOffline = "Gateway Server • Offline",
    refresh = "↻ Refresh",
    selectedTag = "✓ Selected",
    selectTag = "Select",
    loadingBoardTitle = { icao -> "Loading live $icao board from server…" },
    serverUnavailableTitle = "Remote Gateway Server Unavailable",
    connectToServerBtn = "Connect to Server",
    departureCard = "Departure",
    arrivalCard = "Arrival",
    gateLabel = "Gate:",
    infoLabel = "Info:",
    localTime = "Local time",
    providerCard = "Provider",
    statusCard = "Status",
    zoneGate = "Gate",
    zoneSecurity = "Security",
    zoneHelp = "Help",
    zoneTable = "Table",
    askAiGreetingEmpty = "Hello! I am the GatewayHub Airport Assistant. Ask about gates, security queues, baggage, or terminal navigation.",
    askAiGreetingFlight = { cs, code, dep, gate, dur ->
        "Chat bound to $cs ($code).\n• Departure: $dep • Gate $gate\n• Est. duration: $dur\nAsk me anything about this flight or terminal."
    },
    askAiPlaceholder = "Ask about gate, security, baggage…",
    askAiDetach = "Detach",
    statusMap = { raw -> raw }
)

private val JapaneseStrings = UiStrings(
    lang = AppLang.JA,
    navHome = "ホーム",
    navFlights = "便一覧",
    navMap = "マップ",
    navAi = "AI案内",
    account = "保存済み",
    settingsTitle = "Gateway サーバー設定",
    connectedPrefix = "接続中 • ",
    disconnectedLabel = "サーバー未接続",
    done = "完了",
    syncBtn = "同期",
    languageLabel = "言語 / Language",
    gateDelayAlerts = "搭乗口・遅延通知",
    metricUnits24h = "24時間表記・メートル法",
    travelerProfile = "トラベラープロフィール",
    savedFlightsSynced = { n -> "保存済みフライト $n 件" },
    close = "閉じる",
    searchFavPlaceholder = "お気に入り便を検索",
    upcomingFlight = "次のフライト",
    yourFavouriteFlights = "お気に入りのフライト:",
    savedCount = { n -> "$n 件保存" },
    favMatching = { q -> "「$q」の一致結果:" },
    noFavMatch = "一致するお気に入り便はありません。",
    noFavYet = "保存済みのフライトはありません。",
    searchAllFlights = "すべての便から検索 →",
    showLess = "折りたたむ",
    andMore = { n -> "他 $n 件を表示" },
    airportMap = "空港マップ",
    security = "保安検査",
    fastTrack = "ファストトラック",
    amenities = "施設案内",
    foodAndLounge = "食事・ラウンジ",
    flightGuide = "フライト案内",
    searchFlightsPlaceholder = "便名・ICAO24・空港で検索",
    allChip = { n -> "すべて ($n)" },
    departuresChip = { n -> "出発 ($n)" },
    arrivalsChip = { n -> "到着 ($n)" },
    noSavedFlightsMsg = "保存済みのフライトはありません。\nブックマークアイコンを押してお気に入りに追加できます。",
    noFlightsFoundMsg = { hub -> "$hub で一致する便が見つかりませんでした。" },
    serverLive = "Gateway リモートサーバー • ライブ",
    serverOffline = "Gateway サーバー • オフライン",
    refresh = "↻ 更新",
    selectedTag = "✓ 選択中",
    selectTag = "選択",
    loadingBoardTitle = { icao -> "サーバーから $icao のライブ案内板を読み込み中…" },
    serverUnavailableTitle = "Gateway サーバーに接続できません",
    connectToServerBtn = "サーバーに接続",
    departureCard = "出発",
    arrivalCard = "到着",
    gateLabel = "搭乗口:",
    infoLabel = "情報:",
    localTime = "現地時刻",
    providerCard = "航空会社",
    statusCard = "運航状況",
    zoneGate = "搭乗口",
    zoneSecurity = "保安検査",
    zoneHelp = "案内所",
    zoneTable = "案内板",
    askAiGreetingEmpty = "こんにちは！GatewayHub 空港アシスタントです。搭乗口、保安検査、手荷物、ターミナル内の移動についてお聞きください。",
    askAiGreetingFlight = { cs, code, dep, gate, dur ->
        "$cs ($code) のフライト案内を開始しました。\n• 出発: $dep • Gate $gate\n• 所要時間: $dur\n搭乗口や保安検査について質問できます。"
    },
    askAiPlaceholder = "搭乗口・保安検査・手荷物について質問…",
    askAiDetach = "解除",
    statusMap = { raw ->
        when (raw.lowercase()) {
            "on time" -> "定刻"
            "boarding", "onboarding" -> "搭乗中"
            "gate closed" -> "搭乗終了"
            "in flight" -> "飛行中"
            "delayed" -> "遅延"
            "cancelled" -> "欠航"
            "landed" -> "着陸済"
            "arrived" -> "到着済"
            else -> raw
        }
    }
)

object AppI18nStore {
    private const val PREFS = "myflight_i18n_prefs"
    private const val KEY_LANG = "app_lang"

    fun loadLang(context: Context): AppLang {
        val code = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
            .getString(KEY_LANG, AppLang.EN.code)
        return if (code == AppLang.JA.code) AppLang.JA else AppLang.EN
    }

    fun saveLang(context: Context, lang: AppLang) {
        context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
            .edit()
            .putString(KEY_LANG, lang.code)
            .apply()
    }

    fun stringsFor(lang: AppLang): UiStrings = when (lang) {
        AppLang.EN -> EnglishStrings
        AppLang.JA -> JapaneseStrings
    }
}

val LocalAppStrings = staticCompositionLocalOf { EnglishStrings }
