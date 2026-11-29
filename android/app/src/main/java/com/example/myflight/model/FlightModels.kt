package com.example.myflight.model

import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import com.example.myflight.data.MovementDirection
import com.example.myflight.ui.theme.FlightColors

enum class BottomTab(val label: String) {
    HOME("Home"),
    FLIGHTS("Flights"),
    MAP("Map"),
    AI("Ask AI")
}

enum class TrackState {
    START,
    PLANE,
    END
}

enum class StatusStyle(val color: Color) {
    GREEN(FlightColors.GreenStatus),
    BLUE(FlightColors.BlueStatus),
    ORANGE(FlightColors.OrangeStatus)
}

data class RouteCoords(
    val x1: Float,
    val y1: Float,
    val x2: Float,
    val y2: Float
)

data class Flight(
    val id: String,
    val code: String,
    val flightNo: String,
    val provider: String,
    val originCity: String,
    val destCity: String,
    val midCity: String,
    val coastCity: String,
    val depTime: String,
    val boardingTime: String,
    val arrTime: String,
    val tzLabel: String,
    val gate: String,
    val delayText: String,
    val isDelayed: Boolean,
    val terminal: String,
    val secWait: String,
    val secZone: String,
    val statusText: String,
    val statusStyle: StatusStyle,
    val trackState: TrackState,
    val trackProgress: Float,
    val routeCoords: RouteCoords,
    val favStatusText: String = statusText,
    val favStatusColor: Color = statusStyle.color,
    val icao24: String = "",
    val callsign: String = flightNo,
    val estDepartureIcao: String = "",
    val estArrivalIcao: String = "",
    val direction: MovementDirection = MovementDirection.DEPARTURE,
    val airportDistanceMeters: Int? = null,
    val originLat: Double = 48.1702,
    val originLon: Double = 17.2127,
    val destLat: Double = 37.9364,
    val destLon: Double = 23.9445,
    val serverStatusRaw: String = "",
    val hasLiveBoardStatus: Boolean = false
) {
    val isStarted: Boolean
        get() = trackState == TrackState.PLANE || trackState == TrackState.END

    val originShortCode: String
        get() = code.substringBefore('-', code)

    val destShortCode: String
        get() = code.substringAfter('-', code)
}

enum class AirportZoneType(val label: String) {
    GATE("Gate"),
    SECURITY("Security"),
    HELP("Help"),
    TABLE("Table")
}

data class AirportZoneConfig(
    val type: AirportZoneType,
    val cameraOffsetX: Float,
    val cameraOffsetY: Float,
    val cameraScale: Float,
    val walkPoints: List<Offset>,
    val pinCoords: Offset,
    val hudText: (Flight) -> String
)

enum class PoiCategory(val id: String, val displayLabel: String) {
    ALL("all", "Type"),
    FOOD("food", "Food"),
    ENTERTAINMENT("entertainment", "Intertament"),
    NEEDS("needs", "Needs")
}

enum class PoiIconKind {
    CAR_TOP,
    PICKUP_BANNER,
    COFFEE,
    CUTLERY,
    COCKTAIL,
    LOUNGE_SOFA,
    DUTY_FREE,
    PASSPORT
}

data class TerminalPoi(
    val id: String,
    val category: PoiCategory,
    val title: String,
    val x: Float,
    val y: Float,
    val width: Float,
    val height: Float,
    val iconKind: PoiIconKind
)

data class TerminalInfo(
    val code: String,
    val icao: String = code,
    val fullTitle: String,
    val terminalName: String,
    val gates: List<String>,
    val isAvailable: Boolean = false
)

data class AiSuggestionItem(
    val number: String,
    val title: String,
    val description: String
)

data class AiStructuredCard(
    val title: String,
    val subtitle: String,
    val items: List<AiSuggestionItem>
)

data class ChatMessage(
    val id: Long,
    val text: String,
    val isUser: Boolean,
    val timestamp: String = "",
    val showMapShortcut: Boolean = false,
    val card: AiStructuredCard? = null
)

object FlightRepository {

    val defaultSavedFlightIds: Set<String> = linkedSetOf(
        "FR-102",
        "TKO-ARK",
        "ATH-VIE",
        "BTS-STN",
        "VIE-ZRH"
    )

    val flights: List<Flight> = listOf(
        Flight(
            id = "ATH-BTS",
            code = "ATH-BTS",
            flightNo = "FR 4092",
            provider = "RyanAir",
            originCity = "Athens (ATH)",
            destCity = "Bratislava (BTS)",
            midCity = "Budapest",
            coastCity = "Vienna",
            depTime = "19:39",
            boardingTime = "18:55",
            arrTime = "21:49",
            tzLabel = "BTS(-1)",
            gate = "9",
            delayText = "5 min",
            isDelayed = true,
            terminal = "A2",
            secWait = "8m",
            secZone = "B",
            statusText = "Onboarding",
            statusStyle = StatusStyle.GREEN,
            trackState = TrackState.START,
            trackProgress = 0.045f,
            routeCoords = RouteCoords(28f, 168f, 296f, 56f),
            favStatusText = "Onboarding",
            favStatusColor = Color(0xFF009E1B),
            originLat = 37.9364,
            originLon = 23.9445,
            destLat = 48.1702,
            destLon = 17.2127
        ),
        Flight(
            id = "FR-102",
            code = "ATH-BTS",
            flightNo = "FR 102",
            provider = "RyanAir",
            originCity = "Athens (ATH)",
            destCity = "Bratislava (BTS)",
            midCity = "Budapest",
            coastCity = "Vienna",
            depTime = "18:36",
            boardingTime = "18:00",
            arrTime = "20:45",
            tzLabel = "BTS(-1)",
            gate = "6",
            delayText = "On time",
            isDelayed = false,
            terminal = "A2",
            secWait = "6m",
            secZone = "A",
            statusText = "On Time",
            statusStyle = StatusStyle.ORANGE,
            trackState = TrackState.START,
            trackProgress = 0.045f,
            routeCoords = RouteCoords(30f, 170f, 294f, 58f),
            favStatusText = "Waiting",
            favStatusColor = Color(0xFFB87900),
            originLat = 37.9364,
            originLon = 23.9445,
            destLat = 48.1702,
            destLon = 17.2127
        ),
        Flight(
            id = "TKO-ARK",
            code = "HND-SVO",
            flightNo = "JL 49",
            provider = "Japan Air",
            originCity = "Tokyo (HND)",
            destCity = "Moscow (SVO)",
            midCity = "Novosibirsk",
            coastCity = "Perm",
            depTime = "18:36",
            boardingTime = "18:00",
            arrTime = "03:50",
            tzLabel = "MSK(-6)",
            gate = "3",
            delayText = "On time",
            isDelayed = false,
            terminal = "T2",
            secWait = "5m",
            secZone = "A",
            statusText = "In Flight",
            statusStyle = StatusStyle.BLUE,
            trackState = TrackState.PLANE,
            trackProgress = 0.76f,
            routeCoords = RouteCoords(30f, 172f, 298f, 52f),
            favStatusText = "In Flight",
            favStatusColor = Color(0xFF0876EB),
            originLat = 35.5494,
            originLon = 139.7798,
            destLat = 55.9726,
            destLon = 37.4146
        ),
        Flight(
            id = "ATH-VIE",
            code = "ATH-VIE",
            flightNo = "OS 802",
            provider = "Austrian",
            originCity = "Athens (ATH)",
            destCity = "Vienna (VIE)",
            midCity = "Belgrade",
            coastCity = "Graz",
            depTime = "18:36",
            boardingTime = "17:55",
            arrTime = "20:55",
            tzLabel = "VIE(-1)",
            gate = "4",
            delayText = "On time",
            isDelayed = false,
            terminal = "T1",
            secWait = "4m",
            secZone = "A",
            statusText = "On Time",
            statusStyle = StatusStyle.BLUE,
            trackState = TrackState.START,
            trackProgress = 0.045f,
            routeCoords = RouteCoords(34f, 174f, 278f, 68f),
            favStatusText = "Waiting",
            favStatusColor = Color(0xFFB87900),
            originLat = 37.9364,
            originLon = 23.9445,
            destLat = 48.1103,
            destLon = 16.5697
        ),
        Flight(
            id = "BTS-STN",
            code = "BTS-STN",
            flightNo = "FR 1492",
            provider = "RyanAir",
            originCity = "Bratislava (BTS)",
            destCity = "London (STN)",
            midCity = "Prague",
            coastCity = "Brussels",
            depTime = "21:10",
            boardingTime = "20:30",
            arrTime = "23:25",
            tzLabel = "STN(-1)",
            gate = "6",
            delayText = "On time",
            isDelayed = false,
            terminal = "T1",
            secWait = "7m",
            secZone = "B",
            statusText = "In Flight",
            statusStyle = StatusStyle.BLUE,
            trackState = TrackState.PLANE,
            trackProgress = 0.54f,
            routeCoords = RouteCoords(40f, 164f, 288f, 62f),
            favStatusText = "Scheduled",
            favStatusColor = Color(0xFF3D3D3D),
            originLat = 48.1702,
            originLon = 17.2127,
            destLat = 51.8850,
            destLon = 0.2350
        ),
        Flight(
            id = "VIE-ZRH",
            code = "VIE-ZRH",
            flightNo = "LX 1583",
            provider = "SWISS",
            originCity = "Vienna (VIE)",
            destCity = "Zurich (ZRH)",
            midCity = "Salzburg",
            coastCity = "Innsbruck",
            depTime = "23:05",
            boardingTime = "22:25",
            arrTime = "00:35",
            tzLabel = "ZRH(0)",
            gate = "11",
            delayText = "On time",
            isDelayed = false,
            terminal = "T1",
            secWait = "3m",
            secZone = "A",
            statusText = "In Flight",
            statusStyle = StatusStyle.BLUE,
            trackState = TrackState.PLANE,
            trackProgress = 0.62f,
            routeCoords = RouteCoords(36f, 170f, 284f, 74f),
            favStatusText = "In Flight",
            favStatusColor = Color(0xFF0876EB),
            originLat = 48.1103,
            originLon = 16.5697,
            destLat = 47.4582,
            destLon = 8.5555
        ),
        Flight(
            id = "ATH-FCO",
            code = "ATH-FCO",
            flightNo = "AZ 719",
            provider = "ITA Air",
            originCity = "Athens (ATH)",
            destCity = "Rome (FCO)",
            midCity = "Bari",
            coastCity = "Naples",
            depTime = "18:35",
            boardingTime = "17:55",
            arrTime = "20:35",
            tzLabel = "FCO(-1)",
            gate = "12",
            delayText = "3 min",
            isDelayed = true,
            terminal = "T2",
            secWait = "8m",
            secZone = "C",
            statusText = "Onboarding",
            statusStyle = StatusStyle.GREEN,
            trackState = TrackState.START,
            trackProgress = 0.045f,
            routeCoords = RouteCoords(48f, 178f, 266f, 92f),
            favStatusText = "Onboarding",
            favStatusColor = Color(0xFF009E1B),
            originLat = 37.9364,
            originLon = 23.9445,
            destLat = 41.8003,
            destLon = 12.2389
        ),
        Flight(
            id = "ATH-CDG",
            code = "ATH-CDG",
            flightNo = "AF 1533",
            provider = "AirFrance",
            originCity = "Athens (ATH)",
            destCity = "Paris (CDG)",
            midCity = "Milan",
            coastCity = "Zurich",
            depTime = "21:10",
            boardingTime = "20:25",
            arrTime = "00:25",
            tzLabel = "CDG(-1)",
            gate = "7",
            delayText = "15 min",
            isDelayed = true,
            terminal = "T1",
            secWait = "11m",
            secZone = "B",
            statusText = "Delayed",
            statusStyle = StatusStyle.ORANGE,
            trackState = TrackState.START,
            trackProgress = 0.045f,
            routeCoords = RouteCoords(30f, 180f, 304f, 44f),
            originLat = 37.9364,
            originLon = 23.9445,
            destLat = 49.0097,
            destLon = 2.5479
        ),
        Flight(
            id = "FCO-MAD",
            code = "FCO-MAD",
            flightNo = "IB 3231",
            provider = "Iberia",
            originCity = "Rome (FCO)",
            destCity = "Madrid (MAD)",
            midCity = "Barcelona",
            coastCity = "Valencia",
            depTime = "20:05",
            boardingTime = "19:25",
            arrTime = "22:35",
            tzLabel = "MAD(0)",
            gate = "14",
            delayText = "On time",
            isDelayed = false,
            terminal = "T2",
            secWait = "6m",
            secZone = "C",
            statusText = "On Time",
            statusStyle = StatusStyle.BLUE,
            trackState = TrackState.START,
            trackProgress = 0.045f,
            routeCoords = RouteCoords(42f, 176f, 292f, 60f),
            originLat = 41.8003,
            originLon = 12.2389,
            destLat = 40.4983,
            destLon = -3.5676
        ),
        Flight(
            id = "LHR-ATH",
            code = "LHR-ATH",
            flightNo = "BA 632",
            provider = "British Air",
            originCity = "London (LHR)",
            destCity = "Athens (ATH)",
            midCity = "Munich",
            coastCity = "Sofia",
            depTime = "19:45",
            boardingTime = "19:00",
            arrTime = "23:35",
            tzLabel = "ATH(+2)",
            gate = "5",
            delayText = "2 min",
            isDelayed = true,
            terminal = "T1",
            secWait = "5m",
            secZone = "A",
            statusText = "In Flight",
            statusStyle = StatusStyle.BLUE,
            trackState = TrackState.PLANE,
            trackProgress = 0.36f,
            routeCoords = RouteCoords(32f, 162f, 294f, 58f),
            originLat = 51.4700,
            originLon = -0.4543,
            destLat = 37.9364,
            destLon = 23.9445
        )
    )

    val airportZones: Map<AirportZoneType, AirportZoneConfig> = mapOf(
        AirportZoneType.GATE to AirportZoneConfig(
            type = AirportZoneType.GATE,
            cameraOffsetX = -22f,
            cameraOffsetY = 12f,
            cameraScale = 1.16f,
            walkPoints = listOf(
                Offset(52f, 178f),
                Offset(72f, 154f),
                Offset(72f, 112f),
                Offset(239f, 112f),
                Offset(239f, 92f)
            ),
            pinCoords = Offset(239f, 70f),
            hudText = { f -> "Airport • Gate ${f.gate} (${f.statusText}, 4 min walk)" }
        ),
        AirportZoneType.SECURITY to AirportZoneConfig(
            type = AirportZoneType.SECURITY,
            cameraOffsetX = 28f,
            cameraOffsetY = -18f,
            cameraScale = 1.18f,
            walkPoints = listOf(
                Offset(52f, 178f),
                Offset(72f, 154f)
            ),
            pinCoords = Offset(72f, 154f),
            hudText = { f -> "Security • Zone ${f.secZone} (wait ~${f.secWait})" }
        ),
        AirportZoneType.HELP to AirportZoneConfig(
            type = AirportZoneType.HELP,
            cameraOffsetX = 2f,
            cameraOffsetY = -18f,
            cameraScale = 1.15f,
            walkPoints = listOf(
                Offset(52f, 178f),
                Offset(72f, 154f),
                Offset(72f, 112f),
                Offset(158f, 112f),
                Offset(158f, 132f)
            ),
            pinCoords = Offset(158f, 154f),
            hudText = { "Help Desk #4 • Floor 2 (2 min walk)" }
        ),
        AirportZoneType.TABLE to AirportZoneConfig(
            type = AirportZoneType.TABLE,
            cameraOffsetX = 26f,
            cameraOffsetY = 14f,
            cameraScale = 1.12f,
            walkPoints = listOf(
                Offset(52f, 178f),
                Offset(72f, 154f),
                Offset(72f, 90f)
            ),
            pinCoords = Offset(76f, 70f),
            hudText = { f -> "Departures Board • ${f.code} (${f.depTime})" }
        )
    )

    val airportFilterOptions: List<Pair<String, String>> = listOf(
        "ALL" to "All Airports",
        "ATH" to "ATH — Athens",
        "BTS" to "BTS — Bratislava",
        "VIE" to "VIE — Vienna",
        "FCO" to "FCO — Rome",
        "TKO" to "TKO — Tokyo",
        "LHR" to "LHR — London"
    )

    val terminals: List<TerminalInfo> = listOf(
        TerminalInfo(
            code = "BTS",
            icao = "LZIB",
            fullTitle = "Bratislava (LZIB / BTS) — Terminal A",
            terminalName = "LZIB • Terminal A",
            gates = listOf("1", "2", "3", "4", "5", "6", "7", "8", "9", "10", "11", "12"),
            isAvailable = true
        ),
        TerminalInfo(
            code = "VIE",
            icao = "LOWW",
            fullTitle = "Vienna (LOWW / VIE) — Terminal 3",
            terminalName = "Terminal 3",
            gates = listOf("11", "12", "14", "15", "16"),
            isAvailable = false
        ),
        TerminalInfo(
            code = "ATH",
            icao = "LGAV",
            fullTitle = "Athens (LGAV / ATH) — Terminal A2",
            terminalName = "Terminal A2",
            gates = listOf("6", "7", "8", "9", "10"),
            isAvailable = false
        ),
        TerminalInfo(
            code = "PRG",
            icao = "LKPR",
            fullTitle = "Prague (LKPR / PRG) — Terminal 2",
            terminalName = "Terminal 2",
            gates = listOf("1", "2", "3", "4", "5"),
            isAvailable = false
        )
    )

    val terminalPois: List<TerminalPoi> = listOf(
        TerminalPoi(
            id = "taxi_top",
            category = PoiCategory.NEEDS,
            title = "Такси и высадка у входа",
            x = 154f,
            y = 8f,
            width = 28f,
            height = 20f,
            iconKind = PoiIconKind.CAR_TOP
        ),
        TerminalPoi(
            id = "pickup_banner",
            category = PoiCategory.NEEDS,
            title = "Зона Pick-up / Drop-off (Выход B)",
            x = 232f,
            y = 16f,
            width = 124f,
            height = 56f,
            iconKind = PoiIconKind.PICKUP_BANNER
        ),
        TerminalPoi(
            id = "sky_bistro",
            category = PoiCategory.FOOD,
            title = "Sky Bistro & Coffee • Открыто",
            x = 204f,
            y = 72f,
            width = 36f,
            height = 36f,
            iconKind = PoiIconKind.COFFEE
        ),
        TerminalPoi(
            id = "med_cafe",
            category = PoiCategory.FOOD,
            title = "Mediterranean Café • Возле Gate 7",
            x = 154f,
            y = 126f,
            width = 36f,
            height = 36f,
            iconKind = PoiIconKind.CUTLERY
        ),
        TerminalPoi(
            id = "panorama_bar",
            category = PoiCategory.FOOD,
            title = "Panorama Bar & Snacks • Gate 9",
            x = 264f,
            y = 152f,
            width = 36f,
            height = 36f,
            iconKind = PoiIconKind.COCKTAIL
        ),
        TerminalPoi(
            id = "comfort_lounge",
            category = PoiCategory.ENTERTAINMENT,
            title = "Comfort Lounge Zone • Мягкие кресла и Wi-Fi",
            x = 174f,
            y = 178f,
            width = 36f,
            height = 36f,
            iconKind = PoiIconKind.LOUNGE_SOFA
        ),
        TerminalPoi(
            id = "duty_free",
            category = PoiCategory.ENTERTAINMENT,
            title = "Duty Free & Souvenirs • Скидки 15%",
            x = 4f,
            y = 120f,
            width = 30f,
            height = 36f,
            iconKind = PoiIconKind.DUTY_FREE
        ),
        TerminalPoi(
            id = "passport_ctrl",
            category = PoiCategory.NEEDS,
            title = "Паспортный контроль и инфо-стойка",
            x = 284f,
            y = 96f,
            width = 38f,
            height = 38f,
            iconKind = PoiIconKind.PASSPORT
        )
    )
}
