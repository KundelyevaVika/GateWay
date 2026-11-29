package com.example.myflight.data

import android.content.Context
import com.example.myflight.model.Flight
import com.example.myflight.model.RouteCoords
import com.example.myflight.model.StatusStyle
import com.example.myflight.model.TrackState
import java.net.HttpURLConnection
import java.net.URL
import java.time.OffsetDateTime
import java.time.format.DateTimeFormatter
import kotlin.math.abs
import kotlin.math.max
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import org.json.JSONArray
import org.json.JSONObject

data class GatewayBoardResult(
    val bundle: BratislavaFeedBundle?,
    val fromLiveServer: Boolean,
    val serverUrlUsed: String?,
    val errorMessage: String? = null
)

data class LlmProviderOption(
    val id: String,
    val label: String,
    val backend: String,
    val model: String
)

/**
 * Чистый удалённый HTTP-клиент для сервера gateway23 (FastAPI).
 * Все списки аэропортов, расписания вылетов/прилётов (bts.aero + OpenSky) и живые ADS-B векторы
 * загружаются исключительно с удалённого сервера без локальных JSON-заглушек.
 */
object GatewayApiClient {
    private const val PREFS_NAME = "gateway_server_prefs"
    private const val KEY_CUSTOM_URL = "custom_base_url"
    private val hhMmFmt: DateTimeFormatter = DateTimeFormatter.ofPattern("HH:mm")
    @Volatile
    private var lastWorkingBaseUrl: String? = null

    val defaultHubs: List<AirportHubOption> = listOf(
        AirportHubOption("LZIB", "BTS", "LZIB — Bratislava (BTS)", isAvailable = true),
        AirportHubOption("EKCH", "CPH", "EKCH — Copenhagen (CPH)", isAvailable = true),
        AirportHubOption("LOWW", "VIE", "LOWW — Vienna (VIE)", isAvailable = true),
        AirportHubOption("LGAV", "ATH", "LGAV — Athens (ATH)", isAvailable = true),
        AirportHubOption("LKPR", "PRG", "LKPR — Prague (PRG)", isAvailable = true),
        AirportHubOption("EGSS", "STN", "EGSS — London Stansted (STN)", isAvailable = true),
        AirportHubOption("LEBL", "BCN", "LEBL — Barcelona (BCN)", isAvailable = true)
    )

    private data class HubCoordInfo(
        val icao: String,
        val iata: String,
        val city: String,
        val name: String,
        val tzShort: String,
        val lat: Double,
        val lon: Double
    )

    private val hubCatalog: Map<String, HubCoordInfo> = mapOf(
        "LZIB" to HubCoordInfo("LZIB", "BTS", "Bratislava", "M. R. Štefánik Airport (Bratislava)", "CET", 48.1702, 17.2127),
        "EKCH" to HubCoordInfo("EKCH", "CPH", "Copenhagen", "Copenhagen Airport, Kastrup", "CET", 55.6180, 12.6508),
        "LOWW" to HubCoordInfo("LOWW", "VIE", "Vienna", "Vienna International Airport", "CET", 48.1103, 16.5697),
        "LGAV" to HubCoordInfo("LGAV", "ATH", "Athens", "Athens International Airport", "EET", 37.9364, 23.9445),
        "LKPR" to HubCoordInfo("LKPR", "PRG", "Prague", "Václav Havel Airport Prague", "CET", 50.1008, 14.2600),
        "EGSS" to HubCoordInfo("EGSS", "STN", "London Stansted", "London Stansted Airport", "GMT", 51.8850, 0.2350),
        "LEBL" to HubCoordInfo("LEBL", "BCN", "Barcelona", "Barcelona–El Prat Airport", "CET", 41.2974, 2.0833)
    )

    fun getCustomBaseUrl(context: Context): String {
        return context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
            .getString(KEY_CUSTOM_URL, "")
            ?.trim()
            .orEmpty()
    }

    fun setCustomBaseUrl(context: Context, url: String) {
        val normalized = url.trim().removeSuffix("/")
        lastWorkingBaseUrl = null
        context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
            .edit()
            .putString(KEY_CUSTOM_URL, normalized)
            .apply()
    }

    fun effectiveServerDisplayUrl(context: Context?): String {
        val custom = context?.let(::getCustomBaseUrl).orEmpty()
        return custom.ifEmpty { lastWorkingBaseUrl ?: "http://10.0.2.2:8000" }
    }

    private fun candidateBaseUrls(context: Context?): List<String> {
        val custom = context?.let(::getCustomBaseUrl).orEmpty()
        if (custom.isNotEmpty()) {
            val withScheme = if (custom.startsWith("http://") || custom.startsWith("https://")) {
                custom
            } else {
                "http://$custom"
            }
            return listOf(withScheme.removeSuffix("/"))
        }
        return buildList {
            lastWorkingBaseUrl?.let { add(it) }
            add("http://127.0.0.1:8000")
            add("http://10.0.2.2:8000")
        }.distinct()
    }

    suspend fun fetchAirports(context: Context?): List<AirportHubOption> = withContext(Dispatchers.IO) {
        for (base in candidateBaseUrls(context)) {
            val raw = httpGet("$base/api/airports", timeoutMs = 4000) ?: continue
            val parsed = runCatching {
                val arr = JSONArray(raw)
                buildList {
                    for (i in 0 until arr.length()) {
                        val o = arr.optJSONObject(i) ?: continue
                        val icao = o.optString("icao", "").uppercase()
                        val iata = o.optString("iata", "").uppercase()
                        val city = o.optString("city", icao)
                        if (icao.isNotEmpty() && iata.isNotEmpty()) {
                            add(
                                AirportHubOption(
                                    icao = icao,
                                    iata = iata,
                                    title = "$icao — $city ($iata)",
                                    isAvailable = true
                                )
                            )
                        }
                    }
                }
            }.getOrNull()
            if (!parsed.isNullOrEmpty()) return@withContext parsed
        }
        defaultHubs
    }

    suspend fun fetchAirportBoard(
        context: Context?,
        airportCode: String
    ): GatewayBoardResult = withContext(Dispatchers.IO) {
        val normCode = airportCode.trim().uppercase().ifEmpty { "LZIB" }
        val hub = hubCatalog[normCode]
            ?: hubCatalog.values.firstOrNull { it.iata == normCode }
            ?: hubCatalog.getValue("LZIB")

        val urls = candidateBaseUrls(context)
        for (base in urls) {
            val rawJson = httpGet("$base/api/flights?airport=${hub.icao}", timeoutMs = 20_000) ?: continue
            val parsedBundle = runCatching {
                parseGatewayFlightsArray(rawJson, hub)
            }.getOrNull()
            if (parsedBundle != null && parsedBundle.allFlights.isNotEmpty()) {
                return@withContext GatewayBoardResult(
                    bundle = parsedBundle,
                    fromLiveServer = true,
                    serverUrlUsed = base,
                    errorMessage = null
                )
            }
        }

        GatewayBoardResult(
            bundle = null,
            fromLiveServer = false,
            serverUrlUsed = null,
            errorMessage = "Could not connect to remote Gateway server (${urls.firstOrNull().orEmpty()})."
        )
    }

    /**
     * Живое ADS-B положение борта исключительно через сервер gateway23 (/api/opensky/state/{icao24}).
     */
    suspend fun fetchLiveAircraftState(context: Context?, icao24: String): OpenSkyLiveVector? =
        withContext(Dispatchers.IO) {
            val cleanHex = icao24.trim().lowercase()
            if (cleanHex.isEmpty()) return@withContext null

            for (base in candidateBaseUrls(context)) {
                val gwJson = httpGet("$base/api/opensky/state/$cleanHex", timeoutMs = 3500) ?: continue
                val obj = runCatching { JSONObject(gwJson) }.getOrNull() ?: continue
                if (obj.has("latitude") && obj.has("longitude") && !obj.isNull("latitude") && !obj.isNull("longitude")) {
                    return@withContext OpenSkyLiveVector(
                        icao24 = obj.optString("icao24", cleanHex),
                        callsign = obj.optString("callsign", ""),
                        lat = obj.optDouble("latitude"),
                        lon = obj.optDouble("longitude"),
                        altitudeM = if (obj.isNull("baro_altitude_m")) null else obj.optDouble("baro_altitude_m"),
                        speedKmh = if (obj.isNull("velocity_kmh")) null else obj.optInt("velocity_kmh"),
                        trueTrackDeg = if (obj.isNull("true_track_deg")) null else obj.optDouble("true_track_deg").toFloat(),
                        onGround = obj.optBoolean("on_ground", false)
                    )
                }
            }
            null
        }

    private fun parseGatewayFlightsArray(rawJson: String, hub: HubCoordInfo): BratislavaFeedBundle {
        val arr = JSONArray(rawJson)
        val orderedRaw = mutableListOf<Flight>()

        for (i in 0 until arr.length()) {
            val obj = arr.optJSONObject(i) ?: continue
            val mapped = mapGatewayJsonFlight(obj, hub, i) ?: continue
            orderedRaw.add(mapped)
        }

        val combined = FlightGeoMath.refreshFlightsWithLiveClock(orderedRaw)
        val departures = combined.filter { it.direction == MovementDirection.DEPARTURE }
        val arrivals = combined.filter { it.direction == MovementDirection.ARRIVAL }

        // Выбираем ближайший предстоящий или текущий вылет с табло аэропорта
        val hero = departures.firstOrNull {
            it.statusText.equals("Boarding", ignoreCase = true) ||
                it.statusText.equals("Gate Closed", ignoreCase = true) ||
                it.trackState == TrackState.PLANE
        } ?: departures.firstOrNull {
            it.trackState == TrackState.START && !it.statusText.equals("Cancelled", ignoreCase = true)
        } ?: combined.firstOrNull {
            it.trackState == TrackState.PLANE || it.trackState == TrackState.START
        } ?: combined.first()

        val savedIds = linkedSetOf<String>().apply {
            val upcomingDeps = departures.filter { it.id != hero.id && it.trackState != TrackState.END }
            val sourcePool = if (upcomingDeps.size >= 5) upcomingDeps else (departures + arrivals).filter { it.id != hero.id }
            sourcePool.take(5).forEach { add(it.id) }
        }

        val feedDto = AirportFeedDto(
            airport = AirportMetaDto(
                icao = hub.icao,
                name = hub.name,
                bbox = BoundingBoxDto(
                    minLatitude = hub.lat - 0.25,
                    maxLatitude = hub.lat + 0.25,
                    minLongitude = hub.lon - 0.35,
                    maxLongitude = hub.lon + 0.35
                )
            ),
            query = QueryMetaDto(
                authenticated = true,
                fetchedAtUtc = "",
                begin = 0L,
                end = 0L,
                beginUtc = "",
                endUtc = ""
            ),
            summary = FeedSummaryDto(
                arrivalsCount = arrivals.size,
                departuresCount = departures.size,
                liveAircraftInAreaCount = combined.count { it.trackState == TrackState.PLANE }
            ),
            arrivals = emptyList(),
            departures = emptyList(),
            liveStates = LiveStatesDto(time = 0L, timeUtc = "", aircraft = emptyList())
        )

        return BratislavaFeedBundle(
            feed = feedDto,
            allFlights = combined,
            departures = departures,
            arrivals = arrivals,
            defaultHeroFlightId = hero.id,
            defaultSavedIds = savedIds
        )
    }

    private fun formatDurationCompact(minutes: Int): String {
        val h = minutes / 60
        val m = minutes % 60
        return if (h > 0) "${h}h ${m}m" else "${m}m flight"
    }

    private fun mapGatewayJsonFlight(obj: JSONObject, hub: HubCoordInfo, idx: Int): Flight? {
        val flightId = obj.optString("flight_id", "").trim()
        if (flightId.isEmpty()) return null

        val typeStr = obj.optString("type", "departure").lowercase()
        val direction = if (typeStr == "arrival") MovementDirection.ARRIVAL else MovementDirection.DEPARTURE

        val airline = obj.optString("airline", "Airline").ifBlank { "Airline" }
        val originCityName = obj.optString("origin", hub.city).ifBlank { hub.city }
        val destCityName = obj.optString("destination", "Destination").ifBlank { "Destination" }
        val otherIcao = obj.optString("other_airport_icao", "").takeIf { it != "null" }?.uppercase().orEmpty()

        val origIata = obj.optString("origin_iata", "").takeIf { it != "null" }?.uppercase().orEmpty().ifBlank {
            if (direction == MovementDirection.DEPARTURE) hub.iata
            else originCityName.take(3).uppercase()
        }
        val destIata = obj.optString("destination_iata", "").takeIf { it != "null" }?.uppercase().orEmpty().ifBlank {
            if (direction == MovementDirection.ARRIVAL) hub.iata
            else destCityName.take(3).uppercase()
        }

        val origLat = obj.optDouble("origin_lat", if (direction == MovementDirection.DEPARTURE) hub.lat else 50.0379)
        val origLon = obj.optDouble("origin_lon", if (direction == MovementDirection.DEPARTURE) hub.lon else 8.5622)
        val destLat = obj.optDouble("destination_lat", if (direction == MovementDirection.ARRIVAL) hub.lat else 50.0379)
        val destLon = obj.optDouble("destination_lon", if (direction == MovementDirection.ARRIVAL) hub.lon else 8.5622)

        val estDurMin = FlightGeoMath.estimateFlightDurationMinutes(
            origin = GeoPoint(origLat, origLon),
            dest = GeoPoint(destLat, destLon),
            callsign = flightId
        )
        val durationMin = obj.optInt("duration_minutes", estDurMin).coerceAtLeast(30)

        val scheduledIso = obj.optString("scheduled", "")
        val expectedIso = obj.optString("expected", scheduledIso)
        val boardingIso = obj.optString("boarding_start", "")

        val scheduledDt = parseIsoSafe(scheduledIso)
        val expectedDt = parseIsoSafe(expectedIso) ?: scheduledDt

        // Для табло вылетов отображаем плановое/ожидаемое время вылета точно как на bts.aero (02:00, 06:00, 06:05...)
        val depDt = if (direction == MovementDirection.DEPARTURE) {
            expectedDt
        } else {
            expectedDt?.minusMinutes(durationMin.toLong())
        }
        val arrDt = if (direction == MovementDirection.DEPARTURE) {
            expectedDt?.plusMinutes(durationMin.toLong())
        } else {
            expectedDt
        }
        val boardDt = parseIsoSafe(boardingIso) ?: depDt?.minusMinutes(40)

        val depTime = depDt?.format(hhMmFmt) ?: "12:00"
        val arrTime = arrDt?.format(hhMmFmt) ?: "14:00"
        val boardingTime = boardDt?.format(hhMmFmt) ?: "11:20"

        val delayMin = max(0, obj.optInt("delay_minutes", 0))
        val rawStatus = obj.optString("status", "on_time").lowercase()
        val liveBoardFlag = obj.optBoolean("live_status", false)
        val isCancelled = rawStatus == "cancelled"
        val isDelayed = delayMin > 0 || rawStatus == "delayed"

        val rawGate = obj.optString("gate", "").takeIf { it != "null" }?.removePrefix("Gate ")?.trim().orEmpty()
        val rawBelt = obj.optString("belt", "").takeIf { it != "null" }?.removePrefix("Belt ")?.trim().orEmpty()
        val gateClean = when {
            rawGate.isNotEmpty() -> rawGate
            rawBelt.isNotEmpty() -> rawBelt
            else -> "—"
        }

        val liveEval = FlightGeoMath.evaluateLiveSchedule(
            depTime = depTime,
            arrTime = arrTime,
            origin = GeoPoint(origLat, origLon),
            dest = GeoPoint(destLat, destLon),
            callsign = flightId,
            isDelayed = isDelayed
        )

        val (finalStatusText, finalStatusStyle, finalTrackState, finalProgress) = when {
            isCancelled -> Quad("Cancelled", StatusStyle.ORANGE, TrackState.START, 0f)
            liveBoardFlag && rawStatus == "boarding" && !liveEval.isLiveAirborne ->
                Quad("Boarding", StatusStyle.GREEN, TrackState.START, 0f)
            liveBoardFlag && rawStatus == "gate_closed" && !liveEval.isLiveAirborne ->
                Quad("Gate Closed", StatusStyle.ORANGE, TrackState.START, 0f)
            liveBoardFlag && rawStatus == "landed" ->
                Quad("Landed", StatusStyle.GREEN, TrackState.END, 1f)
            else -> Quad(liveEval.statusText, liveEval.statusStyle, liveEval.trackState, liveEval.progress)
        }

        val delayLabel = when {
            isCancelled -> "Cancelled"
            delayMin > 0 -> "+${delayMin}m delay"
            else -> formatDurationCompact(durationMin)
        }

        val terminalLabel = when {
            gateClean.firstOrNull()?.isLetter() == true -> gateClean.take(1)
            else -> "A"
        }
        val secMinutes = (abs((flightId + idx).hashCode()) % 8) + 4

        return Flight(
            id = "${hub.icao}_${direction.name}_$flightId",
            code = "$origIata-$destIata",
            flightNo = flightId,
            provider = airline,
            originCity = "$originCityName ($origIata)",
            destCity = "$destCityName ($destIata)",
            midCity = obj.optString("country", "Europe"),
            coastCity = hub.city,
            depTime = depTime,
            boardingTime = boardingTime,
            arrTime = arrTime,
            tzLabel = hub.tzShort,
            gate = gateClean,
            delayText = delayLabel,
            isDelayed = isDelayed || isCancelled,
            terminal = terminalLabel,
            secWait = "${secMinutes}m",
            secZone = if (abs(gateClean.hashCode()) % 2 == 0) "A" else "B",
            statusText = finalStatusText,
            statusStyle = finalStatusStyle,
            trackState = finalTrackState,
            trackProgress = finalProgress,
            routeCoords = RouteCoords(48f, 160f, 288f, 64f),
            favStatusText = finalStatusText,
            favStatusColor = finalStatusStyle.color,
            icao24 = obj.optString("icao24", "").takeIf { it != "null" }.orEmpty(),
            callsign = flightId,
            estDepartureIcao = if (direction == MovementDirection.DEPARTURE) hub.icao else otherIcao,
            estArrivalIcao = if (direction == MovementDirection.ARRIVAL) hub.icao else otherIcao,
            direction = direction,
            originLat = origLat,
            originLon = origLon,
            destLat = destLat,
            destLon = destLon,
            serverStatusRaw = rawStatus,
            hasLiveBoardStatus = liveBoardFlag
        )
    }

    private data class Quad<A, B, C, D>(val a: A, val b: B, val c: C, val d: D)

    private fun parseIsoSafe(iso: String): OffsetDateTime? {
        if (iso.isBlank() || iso == "null") return null
        return runCatching { OffsetDateTime.parse(iso) }.getOrNull()
    }

    private fun httpGet(urlStr: String, timeoutMs: Int): String? {
        var conn: HttpURLConnection? = null
        return try {
            conn = (URL(urlStr).openConnection() as HttpURLConnection).apply {
                requestMethod = "GET"
                connectTimeout = timeoutMs.coerceAtMost(1500)
                readTimeout = timeoutMs
                setRequestProperty("Accept", "application/json")
                setRequestProperty("User-Agent", "MyFlightAndroid/2.0")
            }
            if (conn.responseCode != HttpURLConnection.HTTP_OK) return null
            val body = conn.inputStream.bufferedReader(Charsets.UTF_8).use { it.readText() }
            val originIdx = urlStr.indexOf("/api/")
            if (originIdx > 0) {
                lastWorkingBaseUrl = urlStr.substring(0, originIdx)
            }
            body
        } catch (_: Throwable) {
            null
        } finally {
            conn?.disconnect()
        }
    }

    suspend fun fetchLlmProviders(context: Context?): Pair<String, List<LlmProviderOption>> =
        withContext(Dispatchers.IO) {
            for (base in candidateBaseUrls(context)) {
                val raw = httpGet("$base/api/llm/providers", timeoutMs = 4000) ?: continue
                val parsed = runCatching {
                    val root = JSONObject(raw)
                    val active = root.optString("active", "")
                    val arr = root.optJSONArray("providers") ?: JSONArray()
                    val list = buildList {
                        for (i in 0 until arr.length()) {
                            val o = arr.optJSONObject(i) ?: continue
                            add(
                                LlmProviderOption(
                                    id = o.optString("id", ""),
                                    label = o.optString("label", o.optString("model", "AI")),
                                    backend = o.optString("backend", ""),
                                    model = o.optString("model", "")
                                )
                            )
                        }
                    }
                    active to list
                }.getOrNull()
                if (parsed != null && parsed.second.isNotEmpty()) {
                    return@withContext parsed
                }
            }
            val fallback = listOf(
                LlmProviderOption("perun:deepseek-v4.1-flash", "PERUN • DeepSeek v4.1 Flash", "perun", "deepseek-v4.1-flash"),
                LlmProviderOption("perun:gpt-oss-120b", "PERUN • GPT-OSS 120B", "perun", "gpt-oss-120b"),
                LlmProviderOption("perun:glm-5.3-flash", "PERUN • GLM 5.3 Flash", "perun", "glm-5.3-flash"),
                LlmProviderOption("ollama:llama3.2", "Ollama Local • llama3.2", "ollama", "llama3.2")
            )
            fallback.first().id to fallback
        }

    suspend fun sendChatMessage(
        context: Context?,
        message: String,
        flightId: String?,
        aiProvider: String?
    ): String? = withContext(Dispatchers.IO) {
        val payload = JSONObject().apply {
            put("message", message)
            put("context", JSONObject().apply {
                if (!flightId.isNullOrBlank()) put("flight_id", flightId)
            })
            if (!aiProvider.isNullOrBlank()) put("ai_provider", aiProvider)
        }
        val bytes = payload.toString().toByteArray(Charsets.UTF_8)

        for (base in candidateBaseUrls(context)) {
            var conn: HttpURLConnection? = null
            try {
                conn = (URL("$base/api/chat").openConnection() as HttpURLConnection).apply {
                    requestMethod = "POST"
                    doOutput = true
                    connectTimeout = 5000
                    readTimeout = 35_000
                    setRequestProperty("Content-Type", "application/json")
                    setRequestProperty("Accept", "application/json")
                    setFixedLengthStreamingMode(bytes.size)
                }
                conn.outputStream.use { it.write(bytes) }
                if (conn.responseCode == HttpURLConnection.HTTP_OK) {
                    val body = conn.inputStream.bufferedReader(Charsets.UTF_8).use { it.readText() }
                    val replyText = JSONObject(body).optString("reply_text", "").trim()
                    if (replyText.isNotEmpty()) return@withContext replyText
                }
            } catch (_: Throwable) {
                // try next candidate base URL
            } finally {
                conn?.disconnect()
            }
        }
        null
    }
}
