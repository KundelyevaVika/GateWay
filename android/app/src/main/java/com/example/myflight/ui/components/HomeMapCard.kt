package com.example.myflight.ui.components

import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.animateColorAsState
import androidx.compose.animation.core.FastOutSlowInEasing
import androidx.compose.animation.core.LinearEasing
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.Spring
import androidx.compose.animation.core.animateDpAsState
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.spring
import androidx.compose.animation.core.tween
import androidx.compose.animation.expandHorizontally
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.scaleIn
import androidx.compose.animation.scaleOut
import androidx.compose.animation.shrinkHorizontally
import androidx.compose.animation.slideInVertically
import androidx.compose.animation.slideOutVertically
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Rect
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.PathEffect
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.drawscope.rotate
import androidx.compose.ui.graphics.drawscope.withTransform
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.text.TextMeasurer
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.drawText
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.rememberTextMeasurer
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.example.myflight.model.AirportZoneType
import com.example.myflight.model.Flight
import com.example.myflight.model.FlightRepository
import com.example.myflight.ui.theme.FlightColors
import com.example.myflight.ui.theme.GoogleSansFontFamily

@Composable
fun HomeMapCard(
    flight: Flight,
    allFlights: List<Flight>,
    isAirportMode: Boolean,
    activeZone: AirportZoneType,
    onToggleAirportMode: () -> Unit,
    onSelectZone: (AirportZoneType) -> Unit,
    onSwitchToRouteMode: () -> Unit,
    onSelectFlightFromBoard: (String) -> Unit,
    focusTarget: FlightMapFocusTarget = FlightMapFocusTarget.ROUTE_OVERVIEW,
    focusTrigger: Int = 0,
    modifier: Modifier = Modifier
) {
    val textMeasurer = rememberTextMeasurer()
    var recenterTrigger by remember { mutableIntStateOf(0) }

    var isBoardVisible by remember(activeZone, isAirportMode) {
        mutableStateOf(isAirportMode && activeZone == AirportZoneType.TABLE)
    }

    // 0f = Нативная тёмная карта полёта (всегда открывается по умолчанию),
    // 1f = Интерактивная карта аэропорта (открывается по нажатию нижней кнопки-бургера)
    val morphProgress by animateFloatAsState(
        targetValue = if (isAirportMode) 1f else 0f,
        animationSpec = spring(
            dampingRatio = 0.78f,
            stiffness = Spring.StiffnessLow
        ),
        label = "mapMorph"
    )

    val infiniteTransition = rememberInfiniteTransition(label = "mapInfinite")
    val beaconPulse by infiniteTransition.animateFloat(
        initialValue = 0f,
        targetValue = 1f,
        animationSpec = infiniteRepeatable(
            animation = tween(2100, easing = FastOutSlowInEasing),
            repeatMode = RepeatMode.Restart
        ),
        label = "beaconPulse"
    )
    val dashPhase by infiniteTransition.animateFloat(
        initialValue = 28f,
        targetValue = 0f,
        animationSpec = infiniteRepeatable(
            animation = tween(950, easing = LinearEasing),
            repeatMode = RepeatMode.Restart
        ),
        label = "dashPhase"
    )

    val zoneConfig = FlightRepository.airportZones[activeZone]
        ?: FlightRepository.airportZones.getValue(AirportZoneType.GATE)
    val camOffsetX by animateFloatAsState(
        targetValue = zoneConfig.cameraOffsetX,
        animationSpec = spring(dampingRatio = 0.78f, stiffness = Spring.StiffnessLow),
        label = "camOffsetX"
    )
    val camOffsetY by animateFloatAsState(
        targetValue = zoneConfig.cameraOffsetY,
        animationSpec = spring(dampingRatio = 0.78f, stiffness = Spring.StiffnessLow),
        label = "camOffsetY"
    )
    val camScale by animateFloatAsState(
        targetValue = zoneConfig.cameraScale,
        animationSpec = spring(dampingRatio = 0.78f, stiffness = Spring.StiffnessLow),
        label = "camScale"
    )
    val targetPinX by animateFloatAsState(
        targetValue = zoneConfig.pinCoords.x,
        animationSpec = spring(dampingRatio = 0.76f, stiffness = Spring.StiffnessMediumLow),
        label = "targetPinX"
    )
    val targetPinY by animateFloatAsState(
        targetValue = zoneConfig.pinCoords.y,
        animationSpec = spring(dampingRatio = 0.76f, stiffness = Spring.StiffnessMediumLow),
        label = "targetPinY"
    )

    Box(
        modifier = modifier
            .fillMaxWidth()
            .height(254.dp)
            .shadow(14.dp, RoundedCornerShape(18.dp), spotColor = Color.Black)
            .clip(RoundedCornerShape(18.dp))
            .background(Color(0xFF060C18))
    ) {
        // СЛОЙ 1: НАТИВНАЯ ТЁМНАЯ КАРТА ПОЛЁТА (всегда по умолчанию, только карта + маршрут + анимация самолёта)
        if (morphProgress < 0.99f) {
            NativeDarkFlightMap(
                flight = flight,
                interactive = !isAirportMode,
                focusTarget = focusTarget,
                focusTrigger = focusTrigger,
                recenterAndPreviewTrigger = recenterTrigger,
                modifier = Modifier
                    .fillMaxSize()
                    .graphicsLayer {
                        alpha = (1f - morphProgress * 1.12f).coerceIn(0f, 1f)
                    }
            )
        }

        // СЛОЙ 2: ИНТЕРАКТИВНАЯ КАРТА АЭРОПОРТА (при нажатии нижней кнопки-бургера)
        if (morphProgress > 0.01f) {
            Canvas(
                modifier = Modifier
                    .fillMaxSize()
                    .graphicsLayer {
                        val s = 0.84f + morphProgress * 0.16f
                        scaleX = s
                        scaleY = s
                        alpha = morphProgress.coerceIn(0f, 1f)
                    }
                    .pointerInput(isAirportMode, camOffsetX, camOffsetY, camScale) {
                        if (!isAirportMode) return@pointerInput
                        detectTapGestures { tapOffset ->
                            val scaleXFactor = size.width / 356f
                            val scaleYFactor = size.height / 257f
                            val sFactor = maxOf(scaleXFactor, scaleYFactor)
                            val dx = (size.width - 356f * sFactor) / 2f
                            val dy = (size.height - 257f * sFactor) / 2f
                            val vx = (tapOffset.x - dx) / sFactor
                            val vy = (tapOffset.y - dy) / sFactor

                            val cx = 178f
                            val cy = 128.5f
                            val worldX = (vx - cx - camOffsetX) / camScale + cx
                            val worldY = (vy - cy - camOffsetY) / camScale + cy

                            when {
                                Rect(192f, 48f, 286f, 92f).contains(Offset(worldX, worldY)) ->
                                    onSelectZone(AirportZoneType.GATE)
                                Rect(34f, 132f, 110f, 176f).contains(Offset(worldX, worldY)) ->
                                    onSelectZone(AirportZoneType.SECURITY)
                                Rect(122f, 132f, 194f, 176f).contains(Offset(worldX, worldY)) ->
                                    onSelectZone(AirportZoneType.HELP)
                                Rect(34f, 50f, 118f, 90f).contains(Offset(worldX, worldY)) ->
                                    onSelectZone(AirportZoneType.TABLE)
                            }
                        }
                    }
            ) {
                drawAirportTerminalMap(
                    flight = flight,
                    activeZone = activeZone,
                    camOffsetX = camOffsetX,
                    camOffsetY = camOffsetY,
                    camScale = camScale,
                    walkPoints = zoneConfig.walkPoints,
                    targetPin = Offset(targetPinX, targetPinY),
                    dashPhase = dashPhase,
                    beaconPulse = beaconPulse,
                    textMeasurer = textMeasurer
                )
            }
        }

        // Инфо-плашка выбранной зоны только внутри режима карты аэропорта
        AnimatedVisibility(
            visible = isAirportMode,
            enter = fadeIn(tween(220)) + slideInVertically { -it / 2 },
            exit = fadeOut(tween(160)) + slideOutVertically { -it / 2 },
            modifier = Modifier
                .align(Alignment.TopStart)
                .padding(start = 10.dp, top = 10.dp, end = 62.dp)
        ) {
            Row(
                modifier = Modifier
                    .clip(RoundedCornerShape(50))
                    .background(Color(0xCC0F1724))
                    .border(1.dp, Color(0x38FFFFFF), RoundedCornerShape(50))
                    .padding(horizontal = 11.dp, vertical = 5.dp),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(7.dp)
            ) {
                Box(
                    modifier = Modifier
                        .size(7.dp)
                        .clip(CircleShape)
                        .background(FlightColors.CyanRadar)
                )
                Text(
                    text = zoneConfig.hudText(flight),
                    color = Color(0xFFF8FAFC),
                    fontSize = 11.sp,
                    fontWeight = FontWeight.SemiBold,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis
                )
            }
        }

        // Всплывающее табло вылетов при выборе "Table" в карусели карты аэропорта
        AnimatedVisibility(
            visible = isAirportMode && isBoardVisible && activeZone == AirportZoneType.TABLE,
            enter = fadeIn(tween(220)) + scaleIn(initialScale = 0.94f),
            exit = fadeOut(tween(160)) + scaleOut(targetScale = 0.94f),
            modifier = Modifier
                .align(Alignment.TopStart)
                .padding(start = 10.dp, top = 42.dp, end = 58.dp)
        ) {
            Column(
                modifier = Modifier
                    .fillMaxWidth()
                    .clip(RoundedCornerShape(14.dp))
                    .background(Color(0xE00F1724))
                    .border(1.dp, Color(0x38FFFFFF), RoundedCornerShape(14.dp))
                    .padding(horizontal = 10.dp, vertical = 8.dp),
                verticalArrangement = Arrangement.spacedBy(4.dp)
            ) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Text(
                        text = "Airport Departures Board",
                        color = Color(0xFF94A3B8),
                        fontSize = 10.5.sp,
                        fontWeight = FontWeight.SemiBold
                    )
                    Text(
                        text = "✕",
                        color = Color(0xFFCBD5E1),
                        fontSize = 12.sp,
                        fontWeight = FontWeight.Bold,
                        modifier = Modifier
                            .pressableScale { isBoardVisible = false }
                            .padding(horizontal = 4.dp)
                    )
                }

                allFlights.take(5).forEach { rowFlight ->
                    val isCurrent = rowFlight.id == flight.id
                    Row(
                        modifier = Modifier
                            .fillMaxWidth()
                            .clip(RoundedCornerShape(8.dp))
                            .background(
                                if (isCurrent) FlightColors.BlueIos.copy(alpha = 0.28f)
                                else Color.White.copy(alpha = 0.07f)
                            )
                            .border(
                                width = 1.dp,
                                color = if (isCurrent) FlightColors.BlueIos.copy(alpha = 0.65f) else Color.Transparent,
                                shape = RoundedCornerShape(8.dp)
                            )
                            .pressableScale(pressedScale = 0.97f) {
                                onSelectFlightFromBoard(rowFlight.id)
                            }
                            .padding(horizontal = 8.dp, vertical = 4.dp),
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Text(
                            text = rowFlight.code,
                            color = Color.White,
                            fontSize = 11.sp,
                            fontWeight = FontWeight.Bold,
                            modifier = Modifier.weight(1.25f)
                        )
                        Text(
                            text = rowFlight.depTime,
                            color = Color(0xFFE2E8F0),
                            fontSize = 11.sp,
                            modifier = Modifier.weight(0.85f)
                        )
                        Text(
                            text = "G${rowFlight.gate}",
                            color = Color(0xFFCBD5E1),
                            fontSize = 11.sp,
                            modifier = Modifier.weight(0.65f)
                        )
                        Text(
                            text = rowFlight.statusText,
                            color = Color(0xFF4ADE80),
                            fontSize = 10.5.sp,
                            fontWeight = FontWeight.Medium,
                            textAlign = TextAlign.End,
                            maxLines = 1,
                            modifier = Modifier.weight(1.1f)
                        )
                    }
                }
            }
        }

        // ВЕРХНЯЯ ПРАВАЯ КРУГЛАЯ КНОПКА С ПИНОМ (возврат к тёмной карте маршрута / центрирование маршрута)
        Box(
            modifier = Modifier
                .align(Alignment.TopEnd)
                .padding(top = 10.dp, end = 8.dp)
                .size(44.dp)
                .shadow(6.dp, CircleShape)
                .clip(CircleShape)
                .background(FlightColors.GlassCircleBg)
                .border(1.dp, FlightColors.GlassBorder, CircleShape)
                .pressableScale(pressedScale = 0.9f) {
                    if (isAirportMode) {
                        onSwitchToRouteMode()
                    } else {
                        recenterTrigger++
                    }
                },
            contentAlignment = Alignment.Center
        ) {
            LocationPinIcon()
        }

        // НИЖНИЙ РЯД: РАСКРЫВАЮЩАЯСЯ КАРУСЕЛЬ (Gate / Security / Help / Table) + КРУГЛАЯ КНОПКА-БУРГЕР
        Row(
            modifier = Modifier
                .align(Alignment.BottomEnd)
                .fillMaxWidth()
                .padding(start = 10.dp, end = 8.dp, bottom = 10.dp),
            horizontalArrangement = Arrangement.End,
            verticalAlignment = Alignment.CenterVertically
        ) {
            AnimatedVisibility(
                visible = isAirportMode,
                enter = expandHorizontally(
                    expandFrom = Alignment.End,
                    animationSpec = spring(
                        dampingRatio = 0.76f,
                        stiffness = Spring.StiffnessMediumLow
                    )
                ) + fadeIn(tween(220)),
                exit = shrinkHorizontally(
                    shrinkTowards = Alignment.End,
                    animationSpec = spring(
                        dampingRatio = 0.82f,
                        stiffness = Spring.StiffnessMedium
                    )
                ) + fadeOut(tween(180)),
                modifier = Modifier
                    .weight(1f)
                    .padding(end = 8.dp)
            ) {
                AirportSegmentedPill(
                    activeZone = activeZone,
                    onSelectZone = { zone ->
                        if (zone == AirportZoneType.TABLE) {
                            isBoardVisible = true
                        }
                        onSelectZone(zone)
                    }
                )
            }

            val burgerTint by animateColorAsState(
                targetValue = if (isAirportMode) FlightColors.BlueTabActive else Color(0xFF18181B),
                animationSpec = tween(220),
                label = "burgerTint"
            )
            val burgerBg by animateColorAsState(
                targetValue = if (isAirportMode) Color(0xE6E1EEFF) else FlightColors.GlassCircleBg,
                animationSpec = tween(220),
                label = "burgerBg"
            )
            val burgerBorder by animateColorAsState(
                targetValue = if (isAirportMode) FlightColors.BlueIos.copy(alpha = 0.65f) else FlightColors.GlassBorder,
                animationSpec = tween(220),
                label = "burgerBorder"
            )

            Box(
                modifier = Modifier
                    .size(44.dp)
                    .shadow(6.dp, CircleShape)
                    .clip(CircleShape)
                    .background(burgerBg)
                    .border(1.dp, burgerBorder, CircleShape)
                    .pressableScale(pressedScale = 0.9f) {
                        onToggleAirportMode()
                    },
                contentAlignment = Alignment.Center
            ) {
                MorphingBurgerIcon(
                    isOpen = isAirportMode,
                    tint = burgerTint
                )
            }
        }
    }
}

@Composable
private fun AirportSegmentedPill(
    activeZone: AirportZoneType,
    onSelectZone: (AirportZoneType) -> Unit
) {
    val zones = AirportZoneType.entries
    val selectedIdx = zones.indexOf(activeZone).coerceAtLeast(0)

    BoxWithConstraints(
        modifier = Modifier
            .fillMaxWidth()
            .height(44.dp)
            .shadow(8.dp, RoundedCornerShape(50))
            .clip(RoundedCornerShape(50))
            .background(FlightColors.GlassMenuBg)
            .border(1.dp, FlightColors.GlassBorder, RoundedCornerShape(50))
            .padding(4.dp)
    ) {
        val tabWidth = maxWidth / zones.size
        val indicatorOffset by animateDpAsState(
            targetValue = tabWidth * selectedIdx,
            animationSpec = spring(
                dampingRatio = 0.74f,
                stiffness = Spring.StiffnessMediumLow
            ),
            label = "segIndicator"
        )

        Box(
            modifier = Modifier
                .offset(x = indicatorOffset)
                .width(tabWidth)
                .fillMaxHeight()
                .shadow(2.dp, RoundedCornerShape(50))
                .clip(RoundedCornerShape(50))
                .background(Color.White.copy(alpha = 0.86f))
        )

        Row(modifier = Modifier.fillMaxSize()) {
            zones.forEach { zone ->
                val isSelected = zone == activeZone
                val textColor by animateColorAsState(
                    targetValue = if (isSelected) FlightColors.BlueTabActive else Color(0xFF050505),
                    animationSpec = tween(180),
                    label = "zoneTab_${zone.name}"
                )
                Box(
                    modifier = Modifier
                        .weight(1f)
                        .fillMaxHeight()
                        .clip(RoundedCornerShape(50))
                        .pressableScale(pressedScale = 0.94f) {
                            onSelectZone(zone)
                        },
                    contentAlignment = Alignment.Center
                ) {
                    Text(
                        text = zone.label,
                        color = textColor,
                        fontSize = 13.sp,
                        fontWeight = if (isSelected) FontWeight.SemiBold else FontWeight.Medium,
                        maxLines = 1
                    )
                }
            }
        }
    }
}

private fun DrawScope.drawAirportTerminalMap(
    flight: Flight,
    activeZone: AirportZoneType,
    camOffsetX: Float,
    camOffsetY: Float,
    camScale: Float,
    walkPoints: List<Offset>,
    targetPin: Offset,
    dashPhase: Float,
    beaconPulse: Float,
    textMeasurer: TextMeasurer
) {
    val sx = size.width / 356f
    val sy = size.height / 257f
    val s = maxOf(sx, sy)
    val dx = (size.width - 356f * s) / 2f
    val dy = (size.height - 257f * s) / 2f

    withTransform({
        translate(dx, dy)
        scale(s, s, Offset.Zero)
        translate(178f + camOffsetX, 128.5f + camOffsetY)
        scale(camScale, camScale, Offset.Zero)
        translate(-178f, -128.5f)
    }) {
        drawRect(
            brush = Brush.linearGradient(
                colors = listOf(Color(0xFF182432), Color(0xFF0F1822)),
                start = Offset(-60f, -60f),
                end = Offset(420f, 320f)
            ),
            topLeft = Offset(-80f, -80f),
            size = Size(520f, 420f)
        )

        listOf(60f, 145f, 230f, 310f).forEach { gx ->
            drawLine(
                color = Color(0xFF26384D),
                start = Offset(gx, -50f),
                end = Offset(gx, 290f),
                strokeWidth = 1f
            )
        }
        drawLine(
            color = Color(0xFF3B5573),
            start = Offset(-40f, 36f),
            end = Offset(400f, 36f),
            strokeWidth = 1f,
            pathEffect = PathEffect.dashPathEffect(floatArrayOf(10f, 8f))
        )
        drawLine(
            color = Color(0xFFD9A528).copy(alpha = 0.85f),
            start = Offset(10f, 26f),
            end = Offset(345f, 26f),
            strokeWidth = 1.4f,
            pathEffect = PathEffect.dashPathEffect(floatArrayOf(6f, 4f))
        )

        drawJetwayAircraft(centerX = 248f, topY = 22f, active = true)
        drawJetwayAircraft(centerX = 152f, topY = 22f, active = false)

        drawRoundRect(
            brush = Brush.verticalGradient(
                colors = listOf(Color(0xFFE7EEF5), Color(0xFFD5E0EC)),
                startY = 42f,
                endY = 184f
            ),
            topLeft = Offset(22f, 42f),
            size = Size(274f, 142f),
            cornerRadius = CornerRadius(12f, 12f)
        )
        drawRoundRect(
            color = Color(0xFF8FA5BC),
            topLeft = Offset(22f, 42f),
            size = Size(274f, 142f),
            cornerRadius = CornerRadius(12f, 12f),
            style = Stroke(width = 2f)
        )

        drawRoundRect(
            color = Color(0xFFF4F7FB),
            topLeft = Offset(32f, 96f),
            size = Size(254f, 32f),
            cornerRadius = CornerRadius(6f, 6f)
        )

        drawZoneBox(
            rect = Rect(34f, 132f, 110f, 176f),
            title = "SECURITY",
            subtitle = "Zone ${flight.secZone} • ${flight.secWait}",
            subtitleColor = Color(0xFF0D8A47),
            isSelected = activeZone == AirportZoneType.SECURITY,
            textMeasurer = textMeasurer
        )

        drawZoneBox(
            rect = Rect(122f, 132f, 194f, 176f),
            title = "HELP DESK",
            subtitle = "Info • #4",
            subtitleColor = Color(0xFF2563EB),
            isSelected = activeZone == AirportZoneType.HELP,
            textMeasurer = textMeasurer
        )

        drawZoneBox(
            rect = Rect(34f, 50f, 118f, 90f),
            title = "FLIGHT TABLE",
            subtitle = "Main Screens",
            subtitleColor = Color(0xFF475569),
            isSelected = activeZone == AirportZoneType.TABLE,
            textMeasurer = textMeasurer
        )

        drawRoundRect(
            color = Color(0xFFE4ECF4),
            topLeft = Offset(128f, 50f),
            size = Size(52f, 40f),
            cornerRadius = CornerRadius(8f, 8f)
        )
        drawRoundRect(
            color = Color(0xFF94A3B8),
            topLeft = Offset(128f, 50f),
            size = Size(52f, 40f),
            cornerRadius = CornerRadius(8f, 8f),
            style = Stroke(width = 1f)
        )
        drawCenteredLabel(textMeasurer, "GATE 8", Offset(154f, 70f), 8.2f, Color(0xFF475569), FontWeight.SemiBold)

        drawZoneBox(
            rect = Rect(192f, 48f, 286f, 92f),
            title = "GATE ${flight.gate}",
            subtitle = flight.statusText,
            subtitleColor = FlightColors.BlueIos,
            isSelected = activeZone == AirportZoneType.GATE,
            textMeasurer = textMeasurer
        )

        drawRoundRect(
            color = Color(0xFFE6ECF2),
            topLeft = Offset(206f, 132f),
            size = Size(80f, 44f),
            cornerRadius = CornerRadius(9f, 9f)
        )
        drawRoundRect(
            color = Color(0xFF94A3B8),
            topLeft = Offset(206f, 132f),
            size = Size(80f, 44f),
            cornerRadius = CornerRadius(9f, 9f),
            style = Stroke(width = 1f)
        )
        drawCenteredLabel(textMeasurer, "LOUNGE", Offset(246f, 148f), 8.2f, Color(0xFF475569), FontWeight.SemiBold)
        drawCenteredLabel(textMeasurer, "Duty Free", Offset(246f, 160f), 7.8f, Color(0xFF64748B), FontWeight.Medium)

        if (walkPoints.size >= 2) {
            val walkPath = Path().apply {
                moveTo(walkPoints.first().x, walkPoints.first().y)
                walkPoints.drop(1).forEach { pt -> lineTo(pt.x, pt.y) }
            }
            drawPath(
                path = walkPath,
                color = Color.White.copy(alpha = 0.88f),
                style = Stroke(width = 5f, cap = StrokeCap.Round, join = StrokeJoin.Round)
            )
            drawPath(
                path = walkPath,
                color = FlightColors.BlueIos,
                style = Stroke(
                    width = 2.8f,
                    cap = StrokeCap.Round,
                    join = StrokeJoin.Round,
                    pathEffect = PathEffect.dashPathEffect(floatArrayOf(5f, 5f), dashPhase)
                )
            )
        }

        val userPos = Offset(52f, 178f)
        drawCircle(
            color = FlightColors.BlueIos.copy(alpha = (1f - beaconPulse) * 0.35f),
            radius = 5f + beaconPulse * 8f,
            center = userPos
        )
        drawCircle(color = FlightColors.BlueIos, radius = 4.4f, center = userPos)
        drawCircle(color = Color.White, radius = 4.4f, center = userPos, style = Stroke(width = 1.8f))

        drawCircle(
            color = FlightColors.BlueIos.copy(alpha = (1f - beaconPulse) * 0.8f),
            radius = 8f + beaconPulse * 9f,
            center = targetPin,
            style = Stroke(width = 2f)
        )
    }
}

private fun DrawScope.drawJetwayAircraft(centerX: Float, topY: Float, active: Boolean) {
    withTransform({
        translate(centerX, topY)
    }) {
        drawRect(
            color = if (active) Color(0xFF94A8BE) else Color(0xFF7D91A6).copy(alpha = 0.6f),
            topLeft = Offset(-3f, 14f),
            size = Size(6f, 22f)
        )
        rotate(degrees = -90f, pivot = Offset.Zero) {
            val p = Path().apply {
                moveTo(11f, 0f)
                lineTo(4f, -2f)
                lineTo(-2f, -11f)
                lineTo(-5f, -11f)
                lineTo(-2f, -2f)
                lineTo(-8f, -1.4f)
                lineTo(-10.5f, -5f)
                lineTo(-12f, -5f)
                lineTo(-10.6f, 0f)
                lineTo(-12f, 5f)
                lineTo(-10.5f, 5f)
                lineTo(-8f, 1.4f)
                lineTo(-2f, 2f)
                lineTo(-5f, 11f)
                lineTo(-2f, 11f)
                lineTo(4f, 2f)
                close()
            }
            drawPath(
                path = p,
                color = if (active) Color(0xFFF8FAFC) else Color(0xFFCBD5E1).copy(alpha = 0.55f)
            )
            if (active) {
                drawPath(p, color = FlightColors.BlueIos, style = Stroke(width = 0.9f))
            }
        }
    }
}

private fun DrawScope.drawZoneBox(
    rect: Rect,
    title: String,
    subtitle: String,
    subtitleColor: Color,
    isSelected: Boolean,
    textMeasurer: TextMeasurer
) {
    val fill = if (isSelected) Color(0xFFC7E0FF) else Color(0xFFDCE8F5)
    val border = if (isSelected) FlightColors.BlueIos else Color(0xFF6488AC)
    val strokeW = if (isSelected) 2.2f else 1.3f

    drawRoundRect(
        color = fill,
        topLeft = rect.topLeft,
        size = rect.size,
        cornerRadius = CornerRadius(9f, 9f)
    )
    drawRoundRect(
        color = border,
        topLeft = rect.topLeft,
        size = rect.size,
        cornerRadius = CornerRadius(9f, 9f),
        style = Stroke(width = strokeW)
    )
    val cx = rect.center.x
    val cy = rect.center.y
    drawCenteredLabel(
        textMeasurer = textMeasurer,
        text = title,
        center = Offset(cx, cy - 6f),
        fontSizePx = if (isSelected) 9.8f else 8.8f,
        color = if (isSelected) Color(0xFF063970) else Color(0xFF1E3A5F),
        weight = FontWeight.Bold
    )
    drawCenteredLabel(
        textMeasurer = textMeasurer,
        text = subtitle,
        center = Offset(cx, cy + 7f),
        fontSizePx = 8.2f,
        color = subtitleColor,
        weight = FontWeight.SemiBold
    )
}

private fun DrawScope.drawCenteredLabel(
    textMeasurer: TextMeasurer,
    text: String,
    center: Offset,
    fontSizePx: Float,
    color: Color,
    weight: FontWeight
) {
    val hiResFactor = 3f
    val layout = textMeasurer.measure(
        text = text,
        style = TextStyle(
            color = color,
            fontFamily = GoogleSansFontFamily,
            fontSize = (fontSizePx * hiResFactor).toSp(),
            fontWeight = weight
        )
    )
    val w = layout.size.width / hiResFactor
    val h = layout.size.height / hiResFactor
    withTransform({
        translate(center.x - w / 2f, center.y - h / 2f)
        scale(1f / hiResFactor, 1f / hiResFactor, Offset.Zero)
    }) {
        drawText(layout, topLeft = Offset.Zero)
    }
}
