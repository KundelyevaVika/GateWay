package com.example.myflight.ui.components

import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.FastOutSlowInEasing
import androidx.compose.animation.core.LinearEasing
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.Spring
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.spring
import androidx.compose.animation.core.tween
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.gestures.awaitEachGesture
import androidx.compose.foundation.gestures.awaitFirstDown
import androidx.compose.foundation.gestures.calculateCentroid
import androidx.compose.foundation.gestures.calculatePan
import androidx.compose.foundation.gestures.calculateZoom
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableDoubleStateOf
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.mutableLongStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.FilterQuality
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.PathEffect
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.drawscope.rotate
import androidx.compose.ui.graphics.drawscope.withTransform
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.input.pointer.positionChanged
import androidx.compose.ui.layout.onSizeChanged
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalInspectionMode
import androidx.compose.ui.text.TextMeasurer
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.drawText
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.rememberTextMeasurer
import androidx.compose.ui.unit.IntOffset
import androidx.compose.ui.unit.IntSize
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.example.myflight.data.DarkMapTileManager
import com.example.myflight.data.FlightGeoMath
import com.example.myflight.data.GatewayApiClient
import com.example.myflight.data.GeoPoint
import com.example.myflight.data.OpenSkyLiveVector
import com.example.myflight.model.Flight
import com.example.myflight.model.TrackState
import com.example.myflight.ui.theme.GoogleSansFontFamily
import kotlin.math.atan2
import kotlin.math.floor
import kotlin.math.hypot
import kotlin.math.ln
import kotlin.math.max
import kotlin.math.min
import kotlin.math.pow
import kotlin.math.roundToInt
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch

enum class FlightMapFocusTarget {
    ROUTE_OVERVIEW,
    ORIGIN,
    AIRCRAFT,
    DESTINATION
}

@Composable
fun NativeDarkFlightMap(
    flight: Flight,
    modifier: Modifier = Modifier,
    interactive: Boolean = true,
    focusTarget: FlightMapFocusTarget = FlightMapFocusTarget.ROUTE_OVERVIEW,
    focusTrigger: Int = 0,
    recenterAndPreviewTrigger: Int = 0
) {
    val isPreview = LocalInspectionMode.current
    val context = if (isPreview) null else LocalContext.current
    val density = LocalDensity.current
    val textMeasurer = rememberTextMeasurer()

    val originPt = remember(flight.id, flight.originLat, flight.originLon) {
        GeoPoint(flight.originLat, flight.originLon)
    }
    val destPt = remember(flight.id, flight.destLat, flight.destLon) {
        GeoPoint(flight.destLat, flight.destLon)
    }
    val routeSamples = remember(originPt, destPt) {
        FlightGeoMath.sampleGreatCircle(originPt, destPt, steps = 100)
    }

    // Живое время устройства для самостоятельного расчёта положения самолёта
    val sessionStartMillis = remember { System.currentTimeMillis() }
    var nowMillis by remember { mutableLongStateOf(System.currentTimeMillis()) }
    LaunchedEffect(Unit) {
        while (true) {
            delay(200L)
            nowMillis = System.currentTimeMillis()
        }
    }

    val liveEval = remember(flight.id, flight.depTime, flight.arrTime, nowMillis / 500L) {
        val direct = FlightGeoMath.evaluateLiveSchedule(
            depTime = flight.depTime,
            arrTime = flight.arrTime,
            origin = originPt,
            dest = destPt,
            callsign = flight.callsign,
            isDelayed = flight.isDelayed,
            nowMillis = nowMillis
        )
        if (!direct.isLiveAirborne && flight.trackState == TrackState.PLANE) {
            val distKm = max(50.0, FlightGeoMath.haversineKm(originPt, destPt))
            val (_, cruiseKmh, _) = FlightGeoMath.pickAircraftSpec(distKm.roundToInt(), flight.callsign)
            val elapsedSec = (nowMillis - sessionStartMillis).coerceAtLeast(0L) / 1000.0
            val deltaProgress = ((cruiseKmh / 3600.0) * elapsedSec / distKm).toFloat()
            val dynamicP = (flight.trackProgress.coerceIn(0.08f, 0.92f) + deltaProgress).coerceAtMost(0.99f)
            direct.copy(
                progress = dynamicP,
                trackState = TrackState.PLANE,
                statusText = "In Flight",
                isLiveAirborne = true
            )
        } else {
            direct
        }
    }

    val routeReveal = remember { Animatable(if (isPreview) 1f else 0f) }
    val planeIntroFactor = remember { Animatable(if (isPreview) 1f else 0f) }
    val previewSweepProgress = remember { Animatable(-1f) }

    LaunchedEffect(flight.id) {
        previewSweepProgress.snapTo(-1f)
        routeReveal.snapTo(0f)
        planeIntroFactor.snapTo(0f)
        launch {
            routeReveal.animateTo(
                targetValue = 1f,
                animationSpec = tween(durationMillis = 900, easing = FastOutSlowInEasing)
            )
        }
        if (liveEval.trackState == TrackState.START) {
            // Демонстрируем плавный пролёт по маршруту при открытии карточки и возвращаем борт на старт
            launch {
                previewSweepProgress.snapTo(0f)
                previewSweepProgress.animateTo(
                    targetValue = 1f,
                    animationSpec = tween(durationMillis = 2100, easing = FastOutSlowInEasing)
                )
                delay(180L)
                previewSweepProgress.snapTo(-1f)
            }
        } else {
            launch {
                planeIntroFactor.animateTo(
                    targetValue = 1f,
                    animationSpec = tween(
                        durationMillis = if (liveEval.trackState == TrackState.END) 1900 else 1500,
                        easing = FastOutSlowInEasing
                    )
                )
            }
        }
    }

    var hasUserPanned by remember(flight.id) { mutableStateOf(false) }

    LaunchedEffect(recenterAndPreviewTrigger) {
        if (recenterAndPreviewTrigger > 0) {
            hasUserPanned = false
            previewSweepProgress.snapTo(0f)
            previewSweepProgress.animateTo(
                targetValue = 1f,
                animationSpec = tween(durationMillis = 2300, easing = FastOutSlowInEasing)
            )
            delay(220L)
            if (liveEval.progress < 0.99f) {
                previewSweepProgress.animateTo(
                    targetValue = liveEval.progress,
                    animationSpec = spring(dampingRatio = 0.82f, stiffness = Spring.StiffnessLow)
                )
            }
            previewSweepProgress.snapTo(-1f)
        }
    }

    // Живой ADS-B вектор из OpenSky /states/all (если борт с данным icao24 сейчас в воздухе на этом маршруте)
    var liveAdsbVector by remember(flight.id) { mutableStateOf<OpenSkyLiveVector?>(null) }
    LaunchedEffect(flight.id, flight.icao24, isPreview) {
        liveAdsbVector = null
        if (!isPreview && flight.icao24.isNotBlank()) {
            val routeDistKm = max(50.0, FlightGeoMath.haversineKm(originPt, destPt))
            while (true) {
                val vec = GatewayApiClient.fetchLiveAircraftState(context, flight.icao24)
                if (vec != null && !vec.onGround) {
                    val vPt = GeoPoint(vec.lat, vec.lon)
                    val dOrig = FlightGeoMath.haversineKm(originPt, vPt)
                    val dDest = FlightGeoMath.haversineKm(vPt, destPt)
                    // Проверяем, что борт летит именно по коридору данного маршрута, а не на другом рейсе дня
                    if (dOrig + dDest <= routeDistKm * 1.38) {
                        liveAdsbVector = vec
                    }
                }
                delay(20_000L)
            }
        }
    }

    val displayedPlaneProgress: Float = when {
        previewSweepProgress.value >= 0f -> previewSweepProgress.value
        liveAdsbVector != null -> {
            val vPt = GeoPoint(liveAdsbVector!!.lat, liveAdsbVector!!.lon)
            val dOrig = FlightGeoMath.haversineKm(originPt, vPt)
            val dDest = FlightGeoMath.haversineKm(vPt, destPt)
            val adsbRatio = (dOrig / max(1.0, dOrig + dDest)).toFloat().coerceIn(0.02f, 0.98f)
            (adsbRatio * planeIntroFactor.value).coerceIn(0f, 1f)
        }
        liveEval.trackState == TrackState.START -> 0f
        else -> (liveEval.progress * planeIntroFactor.value).coerceIn(0f, 1f)
    }

    val currentPos = remember(originPt, destPt, displayedPlaneProgress) {
        FlightGeoMath.interpolateGreatCircle(originPt, destPt, displayedPlaneProgress.toDouble())
    }

    // Бесконечные радарные и траекторные анимации
    val infiniteTransition = rememberInfiniteTransition(label = "nativeDarkMapAnim")
    val radarPulse by infiniteTransition.animateFloat(
        initialValue = 0f,
        targetValue = 1f,
        animationSpec = infiniteRepeatable(
            animation = tween(durationMillis = 2000, easing = FastOutSlowInEasing),
            repeatMode = RepeatMode.Restart
        ),
        label = "radarPulse"
    )
    val routeFlowPhase by infiniteTransition.animateFloat(
        initialValue = 36f,
        targetValue = 0f,
        animationSpec = infiniteRepeatable(
            animation = tween(durationMillis = 1100, easing = LinearEasing),
            repeatMode = RepeatMode.Restart
        ),
        label = "routeFlowPhase"
    )
    val routeScannerT by infiniteTransition.animateFloat(
        initialValue = 0f,
        targetValue = 1f,
        animationSpec = infiniteRepeatable(
            animation = tween(durationMillis = 2600, easing = FastOutSlowInEasing),
            repeatMode = RepeatMode.Restart
        ),
        label = "routeScannerT"
    )

    var canvasSize by remember { mutableStateOf(IntSize.Zero) }

    val hPadPx = with(density) { 58.dp.toPx() }
    val topPadPx = with(density) { 48.dp.toPx() }
    val bottomPadPx = with(density) { 48.dp.toPx() }

    val autoViewport = remember(originPt, destPt, canvasSize, focusTarget, currentPos) {
        val w = max(1, canvasSize.width).toFloat()
        val h = max(1, canvasSize.height).toFloat()
        val full = FlightGeoMath.computeOptimalViewport(
            origin = originPt,
            dest = destPt,
            widthPx = w,
            heightPx = h,
            horizontalPaddingPx = hPadPx,
            topPaddingPx = topPadPx,
            bottomPaddingPx = bottomPadPx
        )
        when (focusTarget) {
            FlightMapFocusTarget.ORIGIN -> full.copy(
                centerWorldX = FlightGeoMath.lonToWorldX(originPt.lon),
                centerWorldY = FlightGeoMath.latToWorldY(originPt.lat),
                zoom = max(full.zoom + 1.35f, 5.8f).coerceAtMost(8.0f)
            )
            FlightMapFocusTarget.DESTINATION -> full.copy(
                centerWorldX = FlightGeoMath.lonToWorldX(destPt.lon),
                centerWorldY = FlightGeoMath.latToWorldY(destPt.lat),
                zoom = max(full.zoom + 1.35f, 5.8f).coerceAtMost(8.0f)
            )
            FlightMapFocusTarget.AIRCRAFT -> full.copy(
                centerWorldX = FlightGeoMath.lonToWorldX(currentPos.lon),
                centerWorldY = FlightGeoMath.latToWorldY(currentPos.lat),
                zoom = max(full.zoom + 1.2f, 5.5f).coerceAtMost(7.8f)
            )
            FlightMapFocusTarget.ROUTE_OVERVIEW -> full
        }
    }

    var manualCenterWx by remember(flight.id) { mutableDoubleStateOf(autoViewport.centerWorldX) }
    var manualCenterWy by remember(flight.id) { mutableDoubleStateOf(autoViewport.centerWorldY) }
    var manualZoom by remember(flight.id) { mutableFloatStateOf(autoViewport.zoom) }

    LaunchedEffect(focusTarget, focusTrigger) {
        if (focusTrigger > 0) {
            hasUserPanned = false
        }
    }

    val targetWx = if (hasUserPanned) manualCenterWx else autoViewport.centerWorldX
    val targetWy = if (hasUserPanned) manualCenterWy else autoViewport.centerWorldY
    val targetZoom = if (hasUserPanned) manualZoom else autoViewport.zoom

    val smoothWx by animateFloatAsState(
        targetValue = targetWx.toFloat(),
        animationSpec = if (hasUserPanned) spring(stiffness = Spring.StiffnessHigh)
        else spring(dampingRatio = 0.84f, stiffness = Spring.StiffnessMediumLow),
        label = "camWx"
    )
    val smoothWy by animateFloatAsState(
        targetValue = targetWy.toFloat(),
        animationSpec = if (hasUserPanned) spring(stiffness = Spring.StiffnessHigh)
        else spring(dampingRatio = 0.84f, stiffness = Spring.StiffnessMediumLow),
        label = "camWy"
    )
    val smoothZoom by animateFloatAsState(
        targetValue = targetZoom,
        animationSpec = if (hasUserPanned) spring(stiffness = Spring.StiffnessHigh)
        else spring(dampingRatio = 0.84f, stiffness = Spring.StiffnessMediumLow),
        label = "camZoom"
    )

    val tileRevision = DarkMapTileManager.revision.intValue

    val cleanOriginCity = remember(flight.originCity) {
        flight.originCity.substringBefore(" (").trim().ifEmpty { flight.originShortCode }
    }
    val cleanDestCity = remember(flight.destCity) {
        flight.destCity.substringBefore(" (").trim().ifEmpty { flight.destShortCode }
    }

    Box(
        modifier = modifier
            .fillMaxSize()
            .background(Color(0xFF060C18))
            .onSizeChanged { canvasSize = it }
    ) {
        Canvas(
            modifier = Modifier
                .fillMaxSize()
                .pointerInput(flight.id, interactive) {
                    if (!interactive) return@pointerInput
                    awaitEachGesture {
                        awaitFirstDown(requireUnconsumed = false)
                        do {
                            val event = awaitPointerEvent()
                            val canceled = event.changes.any { it.isConsumed }
                            if (!canceled) {
                                val zoomChange = event.calculateZoom()
                                val panChange = event.calculatePan()
                                if (zoomChange != 1f || panChange != Offset.Zero) {
                                    if (!hasUserPanned) {
                                        manualCenterWx = smoothWx.toDouble()
                                        manualCenterWy = smoothWy.toDouble()
                                        manualZoom = smoothZoom
                                        hasUserPanned = true
                                    }

                                    val oldZoom = manualZoom
                                    val newZoom = (oldZoom + (ln(zoomChange.toDouble()) / ln(2.0)).toFloat())
                                        .coerceIn(1.6f, 11.5f)
                                    val worldSizeOld = 256.0 * 2.0.pow(oldZoom.toDouble())
                                    val worldSizeNew = 256.0 * 2.0.pow(newZoom.toDouble())

                                    val centroid = event.calculateCentroid(useCurrent = false)
                                    if (centroid != Offset.Unspecified && zoomChange != 1f) {
                                        val dxPx = centroid.x - size.width * 0.5f
                                        val dyPx = centroid.y - size.height * 0.5f
                                        val focusWx = manualCenterWx + dxPx / worldSizeOld
                                        val focusWy = manualCenterWy + dyPx / worldSizeOld
                                        manualCenterWx = focusWx - dxPx / worldSizeNew
                                        manualCenterWy = focusWy - dyPx / worldSizeNew
                                    }

                                    manualCenterWx = (((manualCenterWx - panChange.x / worldSizeNew) % 1.0) + 1.0) % 1.0
                                    manualCenterWy = (manualCenterWy - panChange.y / worldSizeNew).coerceIn(0.06, 0.94)
                                    manualZoom = newZoom

                                    event.changes.forEach { change ->
                                        if (change.positionChanged()) {
                                            change.consume()
                                        }
                                    }
                                }
                            }
                        } while (event.changes.any { it.pressed })
                    }
                }
        ) {
            val unusedRev = tileRevision
            if (unusedRev < 0) return@Canvas

            drawCleanDarkMapAndFlight(
                context = context,
                centerWx = smoothWx.toDouble(),
                centerWy = smoothWy.toDouble(),
                zoom = smoothZoom,
                originIata = flight.originShortCode,
                destIata = flight.destShortCode,
                originCity = cleanOriginCity,
                destCity = cleanDestCity,
                routeSamples = routeSamples,
                routeReveal = routeReveal.value,
                planeProgress = displayedPlaneProgress,
                trackState = liveEval.trackState,
                isPreviewSweep = previewSweepProgress.value >= 0f,
                radarPulse = radarPulse,
                routeFlowPhase = routeFlowPhase,
                routeScannerT = routeScannerT,
                textMeasurer = textMeasurer
            )
        }
    }
}

private fun DrawScope.drawCleanDarkMapAndFlight(
    context: android.content.Context?,
    centerWx: Double,
    centerWy: Double,
    zoom: Float,
    originIata: String,
    destIata: String,
    originCity: String,
    destCity: String,
    routeSamples: List<GeoPoint>,
    routeReveal: Float,
    planeProgress: Float,
    trackState: TrackState,
    isPreviewSweep: Boolean,
    radarPulse: Float,
    routeFlowPhase: Float,
    routeScannerT: Float,
    textMeasurer: TextMeasurer
) {
    // 1. Тёмная радарная подложка и координатная сетка
    drawRect(
        brush = Brush.radialGradient(
            colors = listOf(Color(0xFF0C1628), Color(0xFF050A14)),
            center = Offset(size.width * 0.5f, size.height * 0.5f),
            radius = max(size.width, size.height) * 0.85f
        )
    )

    val tileZ = zoom.roundToInt().coerceIn(1, 14)
    val numTiles = 1 shl tileZ
    val worldPx = 256.0 * 2.0.pow(zoom.toDouble())
    val tileScreenSpan = (worldPx / numTiles.toDouble()).toFloat()

    val halfW = size.width * 0.5
    val halfH = size.height * 0.5
    val leftWorldPx = centerWx * worldPx - halfW
    val topWorldPx = centerWy * worldPx - halfH

    val gridColor = Color(0x1238BDF8)
    for (lonDeg in -180..180 step 10) {
        val sx = ((FlightGeoMath.lonToWorldX(lonDeg.toDouble()) - centerWx) * worldPx + halfW).toFloat()
        if (sx in -2f..(size.width + 2f)) {
            drawLine(gridColor, Offset(sx, 0f), Offset(sx, size.height), strokeWidth = 1f)
        }
    }
    for (latDeg in -70..70 step 10) {
        val sy = ((FlightGeoMath.latToWorldY(latDeg.toDouble()) - centerWy) * worldPx + halfH).toFloat()
        if (sy in -2f..(size.height + 2f)) {
            drawLine(gridColor, Offset(0f, sy), Offset(size.width, sy), strokeWidth = 1f)
        }
    }

    // 2. Реальные тёмные тайлы карты через Esri Dark Gray Canvas API
    val minTileX = floor(leftWorldPx / tileScreenSpan).toInt()
    val maxTileX = floor((leftWorldPx + size.width) / tileScreenSpan).toInt()
    val minTileY = max(0, floor(topWorldPx / tileScreenSpan).toInt())
    val maxTileY = min(numTiles - 1, floor((topWorldPx + size.height) / tileScreenSpan).toInt())

    for (ty in minTileY..maxTileY) {
        val dstY = (ty * tileScreenSpan - topWorldPx).roundToInt()
        val nextY = ((ty + 1) * tileScreenSpan - topWorldPx).roundToInt()
        val dstH = max(1, nextY - dstY)

        for (tx in minTileX..maxTileX) {
            val patch = DarkMapTileManager.resolveTileOrAncestor(context, tileZ, tx, ty) ?: continue
            val dstX = (tx * tileScreenSpan - leftWorldPx).roundToInt()
            val nextX = ((tx + 1) * tileScreenSpan - leftWorldPx).roundToInt()
            val dstW = max(1, nextX - dstX)

            drawImage(
                image = patch.bitmap,
                srcOffset = patch.srcOffset,
                srcSize = patch.srcSize,
                dstOffset = IntOffset(dstX, dstY),
                dstSize = IntSize(dstW, dstH),
                filterQuality = FilterQuality.Medium
            )
        }
    }

    fun projectToScreen(pt: GeoPoint): Offset {
        var dWx = FlightGeoMath.lonToWorldX(pt.lon) - centerWx
        while (dWx > 0.5) dWx -= 1.0
        while (dWx < -0.5) dWx += 1.0
        val sx = (halfW + dWx * worldPx).toFloat()
        val sy = (halfH + (FlightGeoMath.latToWorldY(pt.lat) - centerWy) * worldPx).toFloat()
        return Offset(sx, sy)
    }

    val screenPoints = routeSamples.map(::projectToScreen)
    if (screenPoints.size < 2) return

    // 3. Ортодромия маршрута (Great Circle)
    val totalSegments = screenPoints.size - 1
    val revealedCount = max(1, (totalSegments * routeReveal.coerceIn(0f, 1f)).roundToInt())

    val fullRoutePath = Path().apply {
        moveTo(screenPoints[0].x, screenPoints[0].y)
        for (i in 1..revealedCount) {
            lineTo(screenPoints[i].x, screenPoints[i].y)
        }
    }

    drawPath(
        path = fullRoutePath,
        color = Color(0x2E38BDF8),
        style = Stroke(width = 7.dp.toPx(), cap = StrokeCap.Round, join = StrokeJoin.Round)
    )

    drawPath(
        path = fullRoutePath,
        color = Color(0xB894A3B8),
        style = Stroke(
            width = 2.1.dp.toPx(),
            cap = StrokeCap.Round,
            join = StrokeJoin.Round,
            pathEffect = PathEffect.dashPathEffect(
                intervals = floatArrayOf(7.dp.toPx(), 6.dp.toPx()),
                phase = routeFlowPhase
            )
        )
    )

    // Световой сканер направления для рейсов, ожидающих вылета
    if (trackState == TrackState.START && !isPreviewSweep && routeReveal > 0.85f) {
        val scanIdx = (routeScannerT * totalSegments).toInt().coerceIn(0, totalSegments)
        val scanStartIdx = max(0, scanIdx - 12)
        if (scanIdx > scanStartIdx) {
            val scanPath = Path().apply {
                moveTo(screenPoints[scanStartIdx].x, screenPoints[scanStartIdx].y)
                for (i in (scanStartIdx + 1)..scanIdx) {
                    lineTo(screenPoints[i].x, screenPoints[i].y)
                }
            }
            drawPath(
                path = scanPath,
                brush = Brush.linearGradient(
                    colors = listOf(Color.Transparent, Color(0xCC38BDF8), Color(0xFFE0F2FE)),
                    start = screenPoints[scanStartIdx],
                    end = screenPoints[scanIdx]
                ),
                style = Stroke(width = 3.5.dp.toPx(), cap = StrokeCap.Round)
            )
            drawCircle(
                color = Color(0xFF7DD3FC),
                radius = 3.5.dp.toPx(),
                center = screenPoints[scanIdx]
            )
        }
    }

    // 4. Светящийся след за самолётом
    val clampedP = planeProgress.coerceIn(0f, 1f)
    val exactFloatIdx = clampedP * totalSegments
    val baseIdx = floor(exactFloatIdx).toInt().coerceIn(0, totalSegments)
    val localFrac = (exactFloatIdx - baseIdx).toFloat().coerceIn(0f, 1f)

    val planeScreenPos = if (baseIdx < totalSegments) {
        val a = screenPoints[baseIdx]
        val b = screenPoints[baseIdx + 1]
        Offset(a.x + (b.x - a.x) * localFrac, a.y + (b.y - a.y) * localFrac)
    } else {
        screenPoints.last()
    }

    if (clampedP > 0.004f) {
        val traveledPath = Path().apply {
            moveTo(screenPoints[0].x, screenPoints[0].y)
            for (i in 1..baseIdx) {
                lineTo(screenPoints[i].x, screenPoints[i].y)
            }
            lineTo(planeScreenPos.x, planeScreenPos.y)
        }

        drawPath(
            path = traveledPath,
            color = Color(0x450EA5E9),
            style = Stroke(width = 9.dp.toPx(), cap = StrokeCap.Round, join = StrokeJoin.Round)
        )
        drawPath(
            path = traveledPath,
            brush = Brush.linearGradient(
                colors = listOf(Color(0xFF10B981), Color(0xFF38BDF8), Color(0xFFE0F2FE)),
                start = screenPoints.first(),
                end = if (hypot(
                        planeScreenPos.x - screenPoints.first().x,
                        planeScreenPos.y - screenPoints.first().y
                    ) > 2f
                ) planeScreenPos else screenPoints.first() + Offset(2f, 2f)
            ),
            style = Stroke(width = 3.2.dp.toPx(), cap = StrokeCap.Round, join = StrokeJoin.Round)
        )
    }

    // 5. Маяки аэропортов и компактные подписи Откуда / Куда
    val originScreen = screenPoints.first()
    val destScreen = screenPoints.last()

    drawAirportBeacon(
        center = originScreen,
        coreColor = Color(0xFF10B981),
        haloColor = Color(0xFF34D399),
        pulse = radarPulse
    )
    drawAirportBeacon(
        center = destScreen,
        coreColor = Color(0xFFF59E0B),
        haloColor = Color(0xFFFBBF24),
        pulse = (radarPulse + 0.45f) % 1f
    )

    val routeVecX = destScreen.x - originScreen.x
    val routeVecY = destScreen.y - originScreen.y
    val originPlaceAbove = routeVecY > 18f
    val destPlaceAbove = routeVecY < -18f

    drawAirportTagBadge(
        textMeasurer = textMeasurer,
        anchor = originScreen,
        iata = originIata,
        city = originCity,
        dotColor = Color(0xFF10B981),
        borderColor = Color(0xAA10B981),
        placeAbove = originPlaceAbove,
        horizontalNudge = if (routeVecX >= 0f) -8.dp.toPx() else 8.dp.toPx()
    )
    drawAirportTagBadge(
        textMeasurer = textMeasurer,
        anchor = destScreen,
        iata = destIata,
        city = destCity,
        dotColor = Color(0xFFF59E0B),
        borderColor = Color(0xAAF59E0B),
        placeAbove = destPlaceAbove,
        horizontalNudge = if (routeVecX >= 0f) 8.dp.toPx() else -8.dp.toPx()
    )

    // 6. Чистая анимация реактивного самолёта по касательной к маршруту
    val tangentAheadIdx = min(totalSegments, baseIdx + 1)
    val tangentBehindIdx = max(0, tangentAheadIdx - 1)
    val pBehind = screenPoints[tangentBehindIdx]
    val pAhead = screenPoints[tangentAheadIdx]
    val screenAngleDeg = Math.toDegrees(
        atan2((pAhead.y - pBehind.y).toDouble(), (pAhead.x - pBehind.x).toDouble())
    ).toFloat()

    drawLiveJetAircraft(
        position = planeScreenPos,
        angleDeg = screenAngleDeg,
        pulse = radarPulse,
        isAirborne = isPreviewSweep || (clampedP in 0.01f..0.99f)
    )
}

private fun DrawScope.drawAirportBeacon(
    center: Offset,
    coreColor: Color,
    haloColor: Color,
    pulse: Float
) {
    val maxRing = 18.dp.toPx()
    val ringR = 5.dp.toPx() + maxRing * pulse
    val ringAlpha = (1f - pulse) * 0.55f

    drawCircle(
        color = haloColor.copy(alpha = ringAlpha * 0.45f),
        radius = ringR,
        center = center
    )
    drawCircle(
        color = haloColor.copy(alpha = ringAlpha),
        radius = ringR,
        center = center,
        style = Stroke(width = 1.5.dp.toPx())
    )
    drawCircle(
        color = Color.White,
        radius = 5.8.dp.toPx(),
        center = center
    )
    drawCircle(
        color = coreColor,
        radius = 4.2.dp.toPx(),
        center = center
    )
}

private fun DrawScope.drawLiveJetAircraft(
    position: Offset,
    angleDeg: Float,
    pulse: Float,
    isAirborne: Boolean
) {
    val dp1 = 1.dp.toPx()
    withTransform({
        translate(position.x, position.y)
        rotate(degrees = angleDeg, pivot = Offset.Zero)
    }) {
        if (isAirborne) {
            drawCircle(
                color = Color(0xFF38BDF8).copy(alpha = (1f - pulse) * 0.42f),
                radius = (8f + pulse * 16f) * dp1,
                center = Offset.Zero,
                style = Stroke(width = 1.3f * dp1)
            )
            drawLine(
                brush = Brush.linearGradient(
                    colors = listOf(Color.Transparent, Color(0xAA38BDF8), Color(0xEEFFFFFF)),
                    start = Offset(-22f * dp1, 0f),
                    end = Offset(-8f * dp1, 0f)
                ),
                start = Offset(-22f * dp1, 0f),
                end = Offset(-8f * dp1, 0f),
                strokeWidth = 3.2f * dp1,
                cap = StrokeCap.Round
            )
        }

        val jetScale = 1.18f * dp1
        val jetPath = Path().apply {
            moveTo(11.5f * jetScale, 0f)
            quadraticTo(7.5f * jetScale, -1.8f * jetScale, 3.6f * jetScale, -1.9f * jetScale)
            lineTo(-2.2f * jetScale, -10.2f * jetScale)
            lineTo(-4.8f * jetScale, -10.2f * jetScale)
            lineTo(-1.8f * jetScale, -1.9f * jetScale)
            lineTo(-7.6f * jetScale, -1.3f * jetScale)
            lineTo(-10.2f * jetScale, -4.6f * jetScale)
            lineTo(-11.8f * jetScale, -4.6f * jetScale)
            lineTo(-10.2f * jetScale, 0f)
            lineTo(-11.8f * jetScale, 4.6f * jetScale)
            lineTo(-10.2f * jetScale, 4.6f * jetScale)
            lineTo(-7.6f * jetScale, 1.3f * jetScale)
            lineTo(-1.8f * jetScale, 1.9f * jetScale)
            lineTo(-4.8f * jetScale, 10.2f * jetScale)
            lineTo(-2.2f * jetScale, 10.2f * jetScale)
            lineTo(3.6f * jetScale, 1.9f * jetScale)
            quadraticTo(7.5f * jetScale, 1.8f * jetScale, 11.5f * jetScale, 0f)
            close()
        }

        drawCircle(
            color = Color(0x5538BDF8),
            radius = 12f * dp1,
            center = Offset.Zero
        )
        drawPath(path = jetPath, color = Color.White)
        drawPath(
            path = jetPath,
            color = Color(0xFF0284C7),
            style = Stroke(width = 1.1f * dp1, join = StrokeJoin.Round)
        )
    }
}

private fun DrawScope.drawAirportTagBadge(
    textMeasurer: TextMeasurer,
    anchor: Offset,
    iata: String,
    city: String,
    dotColor: Color,
    borderColor: Color,
    placeAbove: Boolean,
    horizontalNudge: Float
) {
    val shortCity = if (city.length > 12) city.take(11) + "…" else city
    val labelText = "$iata · $shortCity"
    val layout = textMeasurer.measure(
        text = labelText,
        style = TextStyle(
            fontFamily = GoogleSansFontFamily,
            fontSize = 10.5.sp,
            fontWeight = FontWeight.Bold,
            color = Color(0xFFF8FAFC)
        )
    )

    val padH = 7.dp.toPx()
    val padV = 3.5.dp.toPx()
    val dotSize = 5.5.dp.toPx()
    val gap = 5.dp.toPx()
    val boxW = padH * 2f + dotSize + gap + layout.size.width
    val boxH = max(layout.size.height.toFloat(), dotSize) + padV * 2f

    val offsetY = if (placeAbove) -boxH - 10.dp.toPx() else 10.dp.toPx()
    val minX = 12.dp.toPx()
    val maxXRightSafe = max(minX, size.width - boxW - 60.dp.toPx())
    val maxX = max(minX, size.width - boxW - 12.dp.toPx())
    val minY = 12.dp.toPx()
    val maxY = max(minY, size.height - boxH - 12.dp.toPx())

    val rawTop = anchor.y + offsetY
    val (rawLeft, clampedTop) = if (!placeAbove && rawTop > maxY) {
        val sideX = if (anchor.x < size.width * 0.55f) anchor.x + 12.dp.toPx() else anchor.x - boxW - 12.dp.toPx()
        sideX to (anchor.y - boxH * 0.5f).coerceIn(minY, maxY)
    } else if (placeAbove && rawTop < minY) {
        val sideX = if (anchor.x < size.width * 0.55f) anchor.x + 12.dp.toPx() else anchor.x - boxW - 12.dp.toPx()
        sideX to (anchor.y - boxH * 0.5f).coerceIn(minY, maxY)
    } else {
        (anchor.x - boxW * 0.5f + horizontalNudge) to rawTop.coerceIn(minY, maxY)
    }

    // Не даём бейджу заходить под правую верхнюю или правую нижнюю круглую кнопку (44dp)
    val inRightCornerBand = clampedTop < 58.dp.toPx() || clampedTop + boxH > size.height - 58.dp.toPx()
    val effectiveMaxX = if (inRightCornerBand) maxXRightSafe else maxX
    val left = rawLeft.coerceIn(minX, effectiveMaxX)

    drawRoundRect(
        color = Color(0xEB091120),
        topLeft = Offset(left, clampedTop),
        size = Size(boxW, boxH),
        cornerRadius = CornerRadius(7.dp.toPx())
    )
    drawRoundRect(
        color = borderColor,
        topLeft = Offset(left, clampedTop),
        size = Size(boxW, boxH),
        cornerRadius = CornerRadius(7.dp.toPx()),
        style = Stroke(width = 1.dp.toPx())
    )
    drawCircle(
        color = dotColor,
        radius = dotSize * 0.5f,
        center = Offset(left + padH + dotSize * 0.5f, clampedTop + boxH * 0.5f)
    )
    drawText(
        textLayoutResult = layout,
        topLeft = Offset(
            x = left + padH + dotSize + gap,
            y = clampedTop + (boxH - layout.size.height) * 0.5f
        )
    )
}
