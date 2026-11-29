package com.example.myflight.data

import com.example.myflight.model.Flight
import org.json.JSONArray
import org.json.JSONObject

data class BratislavaFeedBundle(
    val feed: AirportFeedDto,
    val allFlights: List<Flight>,
    val departures: List<Flight>,
    val arrivals: List<Flight>,
    val defaultHeroFlightId: String,
    val defaultSavedIds: Set<String>
)

data class OpenSkyLiveVector(
    val icao24: String,
    val callsign: String,
    val lat: Double,
    val lon: Double,
    val altitudeM: Double?,
    val speedKmh: Int?,
    val trueTrackDeg: Float?,
    val onGround: Boolean
)

enum class MovementDirection {
    DEPARTURE,
    ARRIVAL
}

data class BoundingBoxDto(
    val minLatitude: Double,
    val maxLatitude: Double,
    val minLongitude: Double,
    val maxLongitude: Double
)

data class AirportMetaDto(
    val icao: String,
    val name: String,
    val bbox: BoundingBoxDto
)

data class QueryMetaDto(
    val authenticated: Boolean,
    val fetchedAtUtc: String,
    val begin: Long,
    val beginUtc: String,
    val end: Long,
    val endUtc: String
)

data class FeedSummaryDto(
    val arrivalsCount: Int,
    val departuresCount: Int,
    val liveAircraftInAreaCount: Int
)

data class OpenSkyMovementDto(
    val icao24: String,
    val callsign: String?,
    val firstSeen: Long,
    val firstSeenUtc: String,
    val estDepartureAirport: String?,
    val lastSeen: Long,
    val lastSeenUtc: String,
    val estArrivalAirport: String?,
    val estDepartureAirportHorizDistance: Int?,
    val estDepartureAirportVertDistance: Int?,
    val estArrivalAirportHorizDistance: Int?,
    val estArrivalAirportVertDistance: Int?,
    val departureAirportCandidatesCount: Int,
    val arrivalAirportCandidatesCount: Int
)

data class LiveAircraftDto(
    val icao24: String,
    val callsign: String?,
    val latitude: Double?,
    val longitude: Double?,
    val baroAltitude: Double?,
    val velocity: Double?,
    val trueTrack: Double?,
    val onGround: Boolean
)

data class LiveStatesDto(
    val time: Long,
    val timeUtc: String,
    val aircraft: List<LiveAircraftDto>
)

data class AirportFeedDto(
    val airport: AirportMetaDto,
    val query: QueryMetaDto,
    val summary: FeedSummaryDto,
    val arrivals: List<OpenSkyMovementDto>,
    val departures: List<OpenSkyMovementDto>,
    val liveStates: LiveStatesDto
)

data class AirportHubOption(
    val icao: String,
    val iata: String,
    val title: String,
    val isAvailable: Boolean
)

object AirportFeedJsonParser {

    fun parse(jsonText: String): AirportFeedDto {
        val root = JSONObject(jsonText)

        val airportObj = root.getJSONObject("airport")
        val bboxObj = airportObj.getJSONObject("bbox")
        val airport = AirportMetaDto(
            icao = airportObj.optString("icao", "LZIB"),
            name = airportObj.optString("name", "M. R. Štefánik Airport (Bratislava)"),
            bbox = BoundingBoxDto(
                minLatitude = bboxObj.optDouble("min_latitude", 47.95),
                maxLatitude = bboxObj.optDouble("max_latitude", 48.35),
                minLongitude = bboxObj.optDouble("min_longitude", 16.9),
                maxLongitude = bboxObj.optDouble("max_longitude", 17.55)
            )
        )

        val queryObj = root.optJSONObject("query") ?: JSONObject()
        val query = QueryMetaDto(
            authenticated = queryObj.optBoolean("authenticated", true),
            fetchedAtUtc = queryObj.optString("fetchedAtUtc", ""),
            begin = queryObj.optLong("begin", 0L),
            beginUtc = queryObj.optString("beginUtc", ""),
            end = queryObj.optLong("end", 0L),
            endUtc = queryObj.optString("endUtc", "")
        )

        val summaryObj = root.optJSONObject("summary") ?: JSONObject()
        val arrivals = parseMovementArray(root.optJSONArray("arrivals"))
        val departures = parseMovementArray(root.optJSONArray("departures"))
        val summary = FeedSummaryDto(
            arrivalsCount = summaryObj.optInt("arrivalsCount", arrivals.size),
            departuresCount = summaryObj.optInt("departuresCount", departures.size),
            liveAircraftInAreaCount = summaryObj.optInt("liveAircraftInAreaCount", 0)
        )

        val liveObj = root.optJSONObject("liveStates") ?: JSONObject()
        val liveStates = LiveStatesDto(
            time = liveObj.optLong("time", 0L),
            timeUtc = liveObj.optString("timeUtc", ""),
            aircraft = parseLiveAircraftArray(liveObj.optJSONArray("aircraft"))
        )

        return AirportFeedDto(
            airport = airport,
            query = query,
            summary = summary,
            arrivals = arrivals,
            departures = departures,
            liveStates = liveStates
        )
    }

    private fun parseMovementArray(arr: JSONArray?): List<OpenSkyMovementDto> {
        if (arr == null) return emptyList()
        return buildList(arr.length()) {
            for (i in 0 until arr.length()) {
                val obj = arr.optJSONObject(i) ?: continue
                add(
                    OpenSkyMovementDto(
                        icao24 = obj.optString("icao24", ""),
                        callsign = obj.optNullableString("callsign")?.trim(),
                        firstSeen = obj.optLong("firstSeen", 0L),
                        firstSeenUtc = obj.optString("firstSeenUtc", ""),
                        estDepartureAirport = obj.optNullableString("estDepartureAirport"),
                        lastSeen = obj.optLong("lastSeen", 0L),
                        lastSeenUtc = obj.optString("lastSeenUtc", ""),
                        estArrivalAirport = obj.optNullableString("estArrivalAirport"),
                        estDepartureAirportHorizDistance = obj.optNullableInt("estDepartureAirportHorizDistance"),
                        estDepartureAirportVertDistance = obj.optNullableInt("estDepartureAirportVertDistance"),
                        estArrivalAirportHorizDistance = obj.optNullableInt("estArrivalAirportHorizDistance"),
                        estArrivalAirportVertDistance = obj.optNullableInt("estArrivalAirportVertDistance"),
                        departureAirportCandidatesCount = obj.optInt("departureAirportCandidatesCount", 0),
                        arrivalAirportCandidatesCount = obj.optInt("arrivalAirportCandidatesCount", 0)
                    )
                )
            }
        }
    }

    private fun parseLiveAircraftArray(arr: JSONArray?): List<LiveAircraftDto> {
        if (arr == null) return emptyList()
        return buildList(arr.length()) {
            for (i in 0 until arr.length()) {
                val obj = arr.optJSONObject(i) ?: continue
                add(
                    LiveAircraftDto(
                        icao24 = obj.optString("icao24", ""),
                        callsign = obj.optNullableString("callsign")?.trim(),
                        latitude = obj.optNullableDouble("latitude"),
                        longitude = obj.optNullableDouble("longitude"),
                        baroAltitude = obj.optNullableDouble("baroAltitude"),
                        velocity = obj.optNullableDouble("velocity"),
                        trueTrack = obj.optNullableDouble("trueTrack"),
                        onGround = obj.optBoolean("onGround", false)
                    )
                )
            }
        }
    }

    private fun JSONObject.optNullableString(key: String): String? {
        if (!has(key) || isNull(key)) return null
        val v = optString(key, "").trim()
        return v.ifEmpty { null }
    }

    private fun JSONObject.optNullableInt(key: String): Int? {
        if (!has(key) || isNull(key)) return null
        return optInt(key)
    }

    private fun JSONObject.optNullableDouble(key: String): Double? {
        if (!has(key) || isNull(key)) return null
        return optDouble(key)
    }
}
