package com.example.myflight.data

import com.example.myflight.model.Flight
import com.example.myflight.model.StatusStyle
import com.example.myflight.model.TrackState
import java.time.Instant
import java.time.ZoneId
import kotlin.math.PI
import kotlin.math.abs
import kotlin.math.acos
import kotlin.math.asin
import kotlin.math.atan
import kotlin.math.atan2
import kotlin.math.cos
import kotlin.math.exp
import kotlin.math.hypot
import kotlin.math.ln
import kotlin.math.log2
import kotlin.math.max
import kotlin.math.min
import kotlin.math.roundToInt
import kotlin.math.sin
import kotlin.math.sqrt

data class GeoPoint(
    val lat: Double,
    val lon: Double
)

data class MercatorViewport(
    val centerWorldX: Double,
    val centerWorldY: Double,
    val zoom: Float
)

data class LiveScheduleEvaluation(
    val progress: Float,
    val trackState: TrackState,
    val statusText: String,
    val statusStyle: StatusStyle,
    val isLiveAirborne: Boolean,
    val minutesToDeparture: Int,
    val remainingMinutes: Int
)

data class FlightTelemetrySnapshot(
    val distanceKm: Int,
    val durationMinutes: Int,
    val aircraftModel: String,
    val cruiseSpeedKmh: Int,
    val cruiseAltitudeM: Int,
    val currentLat: Double,
    val currentLon: Double,
    val bearingDeg: Float,
    val altitudeM: Int,
    val speedKmh: Int,
    val phaseRu: String,
    val remainingKm: Int,
    val remainingMinutes: Int,
    val progress: Float
)

object FlightGeoMath {
    private const val EARTH_RADIUS_KM = 6371.0
    private const val MAX_MERCATOR_LAT = 85.05112878
    private val scheduleZone: ZoneId = ZoneId.of("Europe/Bratislava")

    private fun toRad(deg: Double): Double = Math.toRadians(deg)
    private fun toDeg(rad: Double): Double = Math.toDegrees(rad)

    fun normalizeLon(lon: Double): Double {
        var l = ((lon + 180.0) % 360.0 + 360.0) % 360.0 - 180.0
        if (l == -180.0 && lon > 0.0) l = 180.0
        return l
    }

    fun haversineKm(a: GeoPoint, b: GeoPoint): Double {
        val dLat = toRad(b.lat - a.lat)
        val dLon = toRad(b.lon - a.lon)
        val lat1 = toRad(a.lat)
        val lat2 = toRad(b.lat)
        val h = sin(dLat / 2.0) * sin(dLat / 2.0) +
            cos(lat1) * cos(lat2) * sin(dLon / 2.0) * sin(dLon / 2.0)
        return 2.0 * EARTH_RADIUS_KM * asin(min(1.0, sqrt(h)))
    }

    private fun toCartesian(p: GeoPoint): DoubleArray {
        val lat = toRad(p.lat)
        val lon = toRad(p.lon)
        val cosLat = cos(lat)
        return doubleArrayOf(cosLat * cos(lon), cosLat * sin(lon), sin(lat))
    }

    private fun fromCartesian(v: DoubleArray): GeoPoint {
        val hyp = hypot(v[0], v[1])
        return GeoPoint(
            lat = toDeg(atan2(v[2], hyp)),
            lon = normalizeLon(toDeg(atan2(v[1], v[0])))
        )
    }

    fun interpolateGreatCircle(a: GeoPoint, b: GeoPoint, t: Double): GeoPoint {
        if (t <= 0.0) return a
        if (t >= 1.0) return b

        val v1 = toCartesian(a)
        val v2 = toCartesian(b)
        val dot = (v1[0] * v2[0] + v1[1] * v2[1] + v1[2] * v2[2]).coerceIn(-1.0, 1.0)
        val omega = acos(dot)

        if (omega < 1e-6) {
            return GeoPoint(
                lat = a.lat + (b.lat - a.lat) * t,
                lon = a.lon + (b.lon - a.lon) * t
            )
        }

        if (PI - omega < 1e-4) {
            var ortho = doubleArrayOf(-v1[1], v1[0], 0.0)
            var len = hypot(ortho[0], ortho[1])
            if (len < 1e-6) {
                ortho = doubleArrayOf(0.0, -v1[2], v1[1])
                len = hypot(ortho[1], ortho[2])
            }
            val kx = ortho[0] / len
            val ky = ortho[1] / len
            val kz = ortho[2] / len
            val angle = PI * t
            val cosA = cos(angle)
            val sinA = sin(angle)
            return fromCartesian(
                doubleArrayOf(
                    v1[0] * cosA + kx * sinA,
                    v1[1] * cosA + ky * sinA,
                    v1[2] * cosA + kz * sinA
                )
            )
        }

        val sinOmega = sin(omega)
        val s1 = sin((1.0 - t) * omega) / sinOmega
        val s2 = sin(t * omega) / sinOmega

        return fromCartesian(
            doubleArrayOf(
                s1 * v1[0] + s2 * v2[0],
                s1 * v1[1] + s2 * v2[1],
                s1 * v1[2] + s2 * v2[2]
            )
        )
    }

    fun sampleGreatCircle(a: GeoPoint, b: GeoPoint, steps: Int = 96): List<GeoPoint> {
        val count = max(8, steps)
        return List(count + 1) { idx ->
            interpolateGreatCircle(a, b, idx.toDouble() / count.toDouble())
        }
    }

    fun computeBearing(p1: GeoPoint, p2: GeoPoint): Double {
        val lat1 = toRad(p1.lat)
        val lat2 = toRad(p2.lat)
        val dLon = toRad(p2.lon - p1.lon)
        val y = sin(dLon) * cos(lat2)
        val x = cos(lat1) * sin(lat2) - sin(lat1) * cos(lat2) * cos(dLon)
        return (toDeg(atan2(y, x)) + 360.0) % 360.0
    }

    // === Web Mercator (EPSG:3857) normalized [0..1] world coordinates ===

    fun lonToWorldX(lon: Double): Double = ((lon + 180.0) / 360.0)

    fun latToWorldY(lat: Double): Double {
        val clamped = lat.coerceIn(-MAX_MERCATOR_LAT, MAX_MERCATOR_LAT)
        val sinLat = sin(toRad(clamped))
        return (0.5 - ln((1.0 + sinLat) / (1.0 - sinLat)) / (4.0 * PI)).coerceIn(0.0, 1.0)
    }

    fun worldXToLon(wx: Double): Double = normalizeLon(wx * 360.0 - 180.0)

    fun worldYToLat(wy: Double): Double {
        val n = PI - 2.0 * PI * wy.coerceIn(0.0, 1.0)
        return toDeg(atan(0.5 * (exp(n) - exp(-n))))
    }

    fun computeOptimalViewport(
        origin: GeoPoint,
        dest: GeoPoint,
        widthPx: Float,
        heightPx: Float,
        horizontalPaddingPx: Float,
        topPaddingPx: Float,
        bottomPaddingPx: Float
    ): MercatorViewport {
        val sampled = sampleGreatCircle(origin, dest, steps = 64)
        // Unwrap longitudes relative to origin so antimeridian routes stay contiguous
        val refLon = origin.lon
        var minWx = Double.POSITIVE_INFINITY
        var maxWx = Double.NEGATIVE_INFINITY
        var minWy = Double.POSITIVE_INFINITY
        var maxWy = Double.NEGATIVE_INFINITY

        sampled.forEach { pt ->
            var dLon = pt.lon - refLon
            while (dLon > 180.0) dLon -= 360.0
            while (dLon < -180.0) dLon += 360.0
            val unwrappedLon = refLon + dLon
            val wx = (unwrappedLon + 180.0) / 360.0
            val wy = latToWorldY(pt.lat)
            if (wx < minWx) minWx = wx
            if (wx > maxWx) maxWx = wx
            if (wy < minWy) minWy = wy
            if (wy > maxWy) maxWy = wy
        }

        val usableW = max(80f, widthPx - horizontalPaddingPx * 2f).toDouble()
        val usableH = max(60f, heightPx - topPaddingPx - bottomPaddingPx).toDouble()

        val spanWx = max(0.0008, maxWx - minWx)
        val spanWy = max(0.0008, maxWy - minWy)

        val zoomX = log2(usableW / (256.0 * spanWx))
        val zoomY = log2(usableH / (256.0 * spanWy))
        val fitZoom = min(zoomX, zoomY).toFloat().coerceIn(1.6f, 8.2f)

        val worldPx = 256.0 * Math.pow(2.0, fitZoom.toDouble())
        val rawCenterWx = (minWx + maxWx) * 0.5
        val rawCenterWy = (minWy + maxWy) * 0.5

        // Shift center slightly if top/bottom HUD padding is asymmetric
        val verticalBiasPx = (bottomPaddingPx - topPaddingPx) * 0.5
        val adjustedCenterWy = (rawCenterWy + verticalBiasPx / worldPx).coerceIn(0.08, 0.92)
        val wrappedCenterWx = ((rawCenterWx % 1.0) + 1.0) % 1.0

        return MercatorViewport(
            centerWorldX = wrappedCenterWx,
            centerWorldY = adjustedCenterWy,
            zoom = fitZoom
        )
    }

    fun pickAircraftSpec(distanceKm: Int, callsign: String): Triple<String, Int, Int> {
        val upper = callsign.uppercase()
        return when {
            upper.startsWith("RYR") || upper.startsWith("RUK") -> Triple("Boeing 737-8200 MAX", 839, 10900)
            upper.startsWith("WZZ") || upper.startsWith("WMT") -> Triple("Airbus A321neo", 845, 11000)
            upper.startsWith("TVQ") -> Triple("Boeing 737-800", 835, 10700)
            upper.startsWith("PGT") -> Triple("Airbus A320neo", 840, 10800)
            upper.startsWith("ABP") || upper.startsWith("ELJ") || upper.startsWith("VJH") ->
                Triple("Cessna Citation Longitude", 870, 12500)
            distanceKm < 2500 -> Triple("Airbus A320neo", 840, 10600)
            distanceKm < 7500 -> Triple("Boeing 787-9 Dreamliner", 903, 11900)
            else -> Triple("Airbus A350-900", 910, 12100)
        }
    }

    fun estimateFlightDurationMinutes(origin: GeoPoint, dest: GeoPoint, callsign: String = ""): Int {
        val distKm = max(40, haversineKm(origin, dest).roundToInt())
        val (_, cruiseSpeed, _) = pickAircraftSpec(distKm, callsign)
        return max(35, ((distKm.toDouble() / cruiseSpeed) * 60.0 + 22.0).roundToInt())
    }

    fun parseHhMmToSeconds(hhMm: String): Int? {
        val clean = hhMm.trim()
        val colonIdx = clean.indexOf(':')
        if (colonIdx <= 0 || colonIdx >= clean.length - 1) return null
        val h = clean.substring(0, colonIdx).toIntOrNull() ?: return null
        val m = clean.substring(colonIdx + 1).take(2).toIntOrNull() ?: return null
        if (h !in 0..23 || m !in 0..59) return null
        return h * 3600 + m * 60
    }

    /**
     * Самостоятельный нативный расчёт текущего положения и статуса самолёта
     * по реальному времени устройства, расписанию вылета/прилёта и ортодромии маршрута.
     */
    fun evaluateLiveSchedule(
        depTime: String,
        arrTime: String,
        origin: GeoPoint,
        dest: GeoPoint,
        callsign: String = "",
        isDelayed: Boolean = false,
        nowMillis: Long = System.currentTimeMillis()
    ): LiveScheduleEvaluation {
        val estMin = estimateFlightDurationMinutes(origin, dest, callsign)
        val depSec = parseHhMmToSeconds(depTime)
        val rawArrSec = parseHhMmToSeconds(arrTime)

        val durationSec = if (depSec != null && rawArrSec != null) {
            var diff = rawArrSec - depSec
            if (diff <= 0) diff += 86400
            // Если время прилёта совпадает с вылетом или нереалистично обрезано ADS-B окном, берём баллистику маршрута
            if (diff < 20 * 60 || diff > estMin * 60 * 2) {
                estMin * 60
            } else {
                diff
            }
        } else {
            estMin * 60
        }

        if (depSec == null) {
            return LiveScheduleEvaluation(
                progress = 0.5f,
                trackState = TrackState.PLANE,
                statusText = "In Flight",
                statusStyle = StatusStyle.BLUE,
                isLiveAirborne = true,
                minutesToDeparture = 0,
                remainingMinutes = (durationSec / 120).coerceAtLeast(1)
            )
        }

        val zonedNow = Instant.ofEpochMilli(nowMillis).atZone(scheduleZone)
        val nowSecOfDay = zonedNow.toLocalTime().toSecondOfDay() + (zonedNow.nano / 1_000_000_000.0)

        // Проверяем как текущие сутки, так и переход через полночь (например рейс 23:50 -> 00:45 в 00:15 ночи)
        val elapsedToday = nowSecOfDay - depSec
        val elapsedFromYesterday = (nowSecOfDay + 86400.0) - depSec

        val activeElapsedSec: Double? = when {
            elapsedToday in 0.0..durationSec.toDouble() -> elapsedToday
            elapsedFromYesterday in 0.0..durationSec.toDouble() -> elapsedFromYesterday
            else -> null
        }

        if (activeElapsedSec != null) {
            val rawP = (activeElapsedSec / durationSec.toDouble()).toFloat().coerceIn(0.015f, 0.99f)
            val remMin = max(1, ((durationSec - activeElapsedSec) / 60.0).roundToInt())
            return LiveScheduleEvaluation(
                progress = rawP,
                trackState = TrackState.PLANE,
                statusText = "In Flight",
                statusStyle = StatusStyle.BLUE,
                isLiveAirborne = true,
                minutesToDeparture = 0,
                remainingMinutes = remMin
            )
        }

        // Проверяем окно посадки (за 45 минут до вылета, с учётом полуночи)
        val secondsUntilDep = when {
            depSec >= nowSecOfDay -> depSec - nowSecOfDay
            else -> (depSec + 86400.0) - nowSecOfDay
        }

        if (secondsUntilDep <= 45 * 60.0) {
            val minsToDep = max(1, (secondsUntilDep / 60.0).roundToInt())
            return LiveScheduleEvaluation(
                progress = 0f,
                trackState = TrackState.START,
                statusText = if (isDelayed) "Delayed" else "Onboarding",
                statusStyle = if (isDelayed) StatusStyle.ORANGE else StatusStyle.GREEN,
                isLiveAirborne = false,
                minutesToDeparture = minsToDep,
                remainingMinutes = durationSec / 60
            )
        }

        // Если вылет ещё впереди сегодня (например дневной/вечерний рейс утром), статус On Time / Scheduled;
        // если время рейса сегодня уже полностью прошло — Arrived
        val arrEndToday = depSec + durationSec
        return if (nowSecOfDay < depSec) {
            val minsToDep = max(1, ((depSec - nowSecOfDay) / 60.0).roundToInt())
            LiveScheduleEvaluation(
                progress = 0f,
                trackState = TrackState.START,
                statusText = if (isDelayed) "Delayed" else "On Time",
                statusStyle = if (isDelayed) StatusStyle.ORANGE else StatusStyle.BLUE,
                isLiveAirborne = false,
                minutesToDeparture = minsToDep,
                remainingMinutes = durationSec / 60
            )
        } else if (nowSecOfDay > arrEndToday) {
            LiveScheduleEvaluation(
                progress = 1f,
                trackState = TrackState.END,
                statusText = "Arrived",
                statusStyle = StatusStyle.GREEN,
                isLiveAirborne = false,
                minutesToDeparture = 0,
                remainingMinutes = 0
            )
        } else {
            LiveScheduleEvaluation(
                progress = 1f,
                trackState = TrackState.END,
                statusText = "Arrived",
                statusStyle = StatusStyle.GREEN,
                isLiveAirborne = false,
                minutesToDeparture = 0,
                remainingMinutes = 0
            )
        }
    }

    /**
     * Обновляет список рейсов строго по реальному системному времени устройства
     * и живому статусу с удалённого сервера Gateway (без искусственного сдвига часов).
     */
    fun refreshFlightsWithLiveClock(
        baseFlights: List<Flight>,
        nowMillis: Long = System.currentTimeMillis(),
        @Suppress("UNUSED_PARAMETER") sessionStartMillis: Long = nowMillis
    ): List<Flight> {
        if (baseFlights.isEmpty()) return baseFlights

        return baseFlights.map { flight ->
            val origin = GeoPoint(flight.originLat, flight.originLon)
            val dest = GeoPoint(flight.destLat, flight.destLon)
            val eval = evaluateLiveSchedule(
                depTime = flight.depTime,
                arrTime = flight.arrTime,
                origin = origin,
                dest = dest,
                callsign = flight.callsign,
                isDelayed = flight.isDelayed,
                nowMillis = nowMillis
            )

            val raw = flight.serverStatusRaw.lowercase()
            when {
                raw == "cancelled" -> flight.copy(
                    trackState = TrackState.START,
                    trackProgress = 0f,
                    statusText = "Cancelled",
                    statusStyle = StatusStyle.ORANGE,
                    favStatusText = "Cancelled",
                    favStatusColor = StatusStyle.ORANGE.color
                )
                flight.hasLiveBoardStatus && raw == "boarding" && !eval.isLiveAirborne -> flight.copy(
                    trackState = TrackState.START,
                    trackProgress = 0f,
                    statusText = "Boarding",
                    statusStyle = StatusStyle.GREEN,
                    favStatusText = "Boarding",
                    favStatusColor = StatusStyle.GREEN.color
                )
                flight.hasLiveBoardStatus && raw == "gate_closed" && !eval.isLiveAirborne -> flight.copy(
                    trackState = TrackState.START,
                    trackProgress = 0f,
                    statusText = "Gate Closed",
                    statusStyle = StatusStyle.ORANGE,
                    favStatusText = "Gate Closed",
                    favStatusColor = StatusStyle.ORANGE.color
                )
                flight.hasLiveBoardStatus && raw == "landed" -> flight.copy(
                    trackState = TrackState.END,
                    trackProgress = 1f,
                    statusText = "Landed",
                    statusStyle = StatusStyle.GREEN,
                    favStatusText = "Landed",
                    favStatusColor = StatusStyle.GREEN.color
                )
                else -> flight.copy(
                    trackState = eval.trackState,
                    trackProgress = eval.progress,
                    statusText = eval.statusText,
                    statusStyle = eval.statusStyle,
                    favStatusText = eval.statusText,
                    favStatusColor = eval.statusStyle.color
                )
            }
        }
    }

    private fun smoothstep(edge0: Double, edge1: Double, x: Double): Double {
        val t = ((x - edge0) / (edge1 - edge0)).coerceIn(0.0, 1.0)
        return t * t * (3.0 - 2.0 * t)
    }

    fun computeTelemetry(
        origin: GeoPoint,
        dest: GeoPoint,
        progress: Float,
        callsign: String = ""
    ): FlightTelemetrySnapshot {
        val distKm = max(1, haversineKm(origin, dest).roundToInt())
        val (aircraft, cruiseSpeed, cruiseAlt) = pickAircraftSpec(distKm, callsign)
        val durationMin = max(35, ((distKm.toDouble() / cruiseSpeed) * 60.0 + 22.0).roundToInt())

        val t = progress.toDouble().coerceIn(0.0, 1.0)
        val pos = interpolateGreatCircle(origin, dest, t)
        val dt = 0.005
        val bearing = if (t < 1.0 - dt) {
            computeBearing(pos, interpolateGreatCircle(origin, dest, t + dt))
        } else {
            computeBearing(interpolateGreatCircle(origin, dest, max(0.0, t - dt)), pos)
        }

        val (altFactor, speedFactor, phase) = when {
            t <= 0.005 -> Triple(0.0, 0.0, "Departure • At Gate")
            t < 0.14 -> {
                val k = smoothstep(0.005, 0.14, t)
                Triple(k, 0.34 + 0.66 * k, if (t < 0.04) "Takeoff" else "Climbing")
            }
            t <= 0.86 -> Triple(1.0, 1.0, "Cruising")
            t < 0.995 -> {
                val k = 1.0 - smoothstep(0.86, 0.995, t)
                Triple(k, 0.28 + 0.72 * k, if (t > 0.95) "Final Approach" else "Descending")
            }
            else -> Triple(0.0, 0.0, "Arrived at Airport")
        }

        val altitudeM = ((cruiseAlt * altFactor) / 50.0).roundToInt() * 50
        val speedKmh = (cruiseSpeed * speedFactor).roundToInt()
        val remainingKm = max(0, (distKm * (1.0 - t)).roundToInt())
        val remainingMin = max(0, (durationMin * (1.0 - t)).roundToInt())

        return FlightTelemetrySnapshot(
            distanceKm = distKm,
            durationMinutes = durationMin,
            aircraftModel = aircraft,
            cruiseSpeedKmh = cruiseSpeed,
            cruiseAltitudeM = cruiseAlt,
            currentLat = pos.lat,
            currentLon = pos.lon,
            bearingDeg = (bearing.toFloat() + 360f) % 360f,
            altitudeM = altitudeM,
            speedKmh = speedKmh,
            phaseRu = phase,
            remainingKm = remainingKm,
            remainingMinutes = remainingMin,
            progress = t.toFloat()
        )
    }

    fun formatDurationRu(minutes: Int): String {
        val h = minutes / 60
        val m = minutes % 60
        return if (h > 0) "${h}h ${m}m" else "${m}m"
    }
}
