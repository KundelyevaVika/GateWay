package com.example.myflight.ui.components

import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.animateColorAsState
import androidx.compose.animation.core.FastOutSlowInEasing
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
import androidx.compose.animation.shrinkHorizontally
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.interaction.collectIsPressedAsState
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.composed
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.PathEffect
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.drawscope.rotate
import androidx.compose.ui.graphics.drawscope.scale
import androidx.compose.ui.graphics.drawscope.translate
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.example.myflight.model.BottomTab
import com.example.myflight.model.TrackState
import com.example.myflight.ui.i18n.LocalAppStrings
import com.example.myflight.ui.theme.FlightColors

fun Modifier.pressableScale(
    pressedScale: Float = 0.93f,
    enabled: Boolean = true,
    onClick: () -> Unit
): Modifier = composed {
    val interactionSource = remember { MutableInteractionSource() }
    val isPressed by interactionSource.collectIsPressedAsState()
    val scale by animateFloatAsState(
        targetValue = if (isPressed && enabled) pressedScale else 1f,
        animationSpec = spring(
            dampingRatio = Spring.DampingRatioMediumBouncy,
            stiffness = Spring.StiffnessMediumLow
        ),
        label = "pressScale"
    )
    this
        .graphicsLayer {
            scaleX = scale
            scaleY = scale
        }
        .clickable(
            interactionSource = interactionSource,
            indication = null,
            enabled = enabled,
            onClick = onClick
        )
}

@Composable
fun BottomFlightNavBar(
    currentTab: BottomTab,
    onSelectTab: (BottomTab) -> Unit,
    modifier: Modifier = Modifier
) {
    val tabs = BottomTab.entries
    val selectedIndex = tabs.indexOf(currentTab).coerceAtLeast(0)
    val activeWeight = 1.78f
    val inactiveWeight = 1f
    val totalWeight = activeWeight + inactiveWeight * (tabs.size - 1)

    BoxWithConstraints(
        modifier = modifier
            .fillMaxWidth()
            .padding(horizontal = 20.dp)
            .height(56.dp)
            .shadow(20.dp, RoundedCornerShape(50), spotColor = Color.Black)
            .clip(RoundedCornerShape(50))
            .background(
                Brush.verticalGradient(
                    colors = listOf(
                        FlightColors.BottomBarBgTop,
                        FlightColors.BottomBarBgBottom
                    )
                )
            )
            .border(
                width = 1.dp,
                brush = Brush.verticalGradient(
                    colors = listOf(
                        FlightColors.BottomBarBorderTop,
                        FlightColors.BottomBarBorderBottom
                    )
                ),
                shape = RoundedCornerShape(50)
            )
            .padding(5.dp)
    ) {
        val activePillWidth = maxWidth * (activeWeight / totalWeight)
        val targetOffset = maxWidth * ((selectedIndex * inactiveWeight) / totalWeight)

        val indicatorOffset by animateDpAsState(
            targetValue = targetOffset,
            animationSpec = spring(
                dampingRatio = 0.78f,
                stiffness = Spring.StiffnessMediumLow
            ),
            label = "bottomNavSlide"
        )

        // Sleek Sliding Cobalt-Glass Capsule Indicator
        Box(
            modifier = Modifier
                .offset(x = indicatorOffset)
                .width(activePillWidth)
                .fillMaxHeight()
                .clip(RoundedCornerShape(50))
                .background(FlightColors.BottomBarPillBase)
                .background(
                    Brush.verticalGradient(
                        colors = listOf(
                            FlightColors.BottomBarPillTop,
                            FlightColors.BottomBarPillBottom
                        )
                    )
                )
                .border(
                    width = 1.dp,
                    brush = Brush.verticalGradient(
                        colors = listOf(
                            FlightColors.BottomBarPillBorder,
                            FlightColors.BottomBarPillBottom
                        )
                    ),
                    shape = RoundedCornerShape(50)
                )
        )

        Row(
            modifier = Modifier.fillMaxSize(),
            verticalAlignment = Alignment.CenterVertically
        ) {
            tabs.forEach { tab ->
                val isSelected = tab == currentTab
                val itemWeight by animateFloatAsState(
                    targetValue = if (isSelected) activeWeight else inactiveWeight,
                    animationSpec = spring(
                        dampingRatio = 0.78f,
                        stiffness = Spring.StiffnessMediumLow
                    ),
                    label = "tabWeight_${tab.name}"
                )
                val iconColor by animateColorAsState(
                    targetValue = if (isSelected) FlightColors.BottomBarActiveIcon else FlightColors.BottomBarInactive,
                    animationSpec = tween(220),
                    label = "tabIconColor_${tab.name}"
                )
                val activeProgress by animateFloatAsState(
                    targetValue = if (isSelected) 1f else 0f,
                    animationSpec = tween(240, easing = FastOutSlowInEasing),
                    label = "tabActiveProgress_${tab.name}"
                )
                val iconScale by animateFloatAsState(
                    targetValue = if (isSelected) 1.06f else 1f,
                    animationSpec = spring(
                        dampingRatio = Spring.DampingRatioMediumBouncy,
                        stiffness = Spring.StiffnessMedium
                    ),
                    label = "tabIconScale_${tab.name}"
                )

                Row(
                    modifier = Modifier
                        .weight(itemWeight)
                        .fillMaxHeight()
                        .clip(RoundedCornerShape(50))
                        .pressableScale(pressedScale = 0.92f) {
                            onSelectTab(tab)
                        },
                    horizontalArrangement = Arrangement.Center,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    NavAviationIcon(
                        tab = tab,
                        color = iconColor,
                        activeProgress = activeProgress,
                        modifier = Modifier
                            .size(19.dp)
                            .graphicsLayer {
                                scaleX = iconScale
                                scaleY = iconScale
                            }
                    )

                    AnimatedVisibility(
                        visible = isSelected,
                        enter = expandHorizontally(
                            animationSpec = spring(
                                dampingRatio = 0.82f,
                                stiffness = Spring.StiffnessMediumLow
                            ),
                            expandFrom = Alignment.Start
                        ) + fadeIn(tween(180)),
                        exit = shrinkHorizontally(
                            animationSpec = tween(160, easing = FastOutSlowInEasing),
                            shrinkTowards = Alignment.Start
                        ) + fadeOut(tween(120))
                    ) {
                        val strings = LocalAppStrings.current
                        val tabText = when (tab) {
                            BottomTab.HOME -> strings.navHome
                            BottomTab.FLIGHTS -> strings.navFlights
                            BottomTab.MAP -> strings.navMap
                            BottomTab.AI -> strings.navAi
                        }
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            Spacer(modifier = Modifier.width(7.dp))
                            Text(
                                text = tabText,
                                color = FlightColors.BottomBarActiveText,
                                fontSize = 13.sp,
                                fontWeight = FontWeight.SemiBold,
                                letterSpacing = (-0.1).sp,
                                maxLines = 1,
                                softWrap = false
                            )
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun NavAviationIcon(
    tab: BottomTab,
    color: Color,
    activeProgress: Float,
    modifier: Modifier = Modifier
) {
    Canvas(modifier = modifier) {
        val w = size.width
        val h = size.height
        val cx = w / 2f
        val cy = h / 2f
        val strokeWidth = w * 0.095f

        when (tab) {
            BottomTab.HOME -> {
                val house = Path().apply {
                    moveTo(w * 0.5f, h * 0.14f)
                    lineTo(w * 0.85f, h * 0.44f)
                    lineTo(w * 0.85f, h * 0.80f)
                    quadraticTo(w * 0.85f, h * 0.86f, w * 0.78f, h * 0.86f)
                    lineTo(w * 0.22f, h * 0.86f)
                    quadraticTo(w * 0.15f, h * 0.86f, w * 0.15f, h * 0.80f)
                    lineTo(w * 0.15f, h * 0.44f)
                    close()
                }
                if (activeProgress > 0.01f) {
                    drawPath(
                        path = house,
                        color = color.copy(alpha = 0.20f * activeProgress)
                    )
                }
                drawPath(
                    path = house,
                    color = color,
                    style = Stroke(
                        width = strokeWidth,
                        cap = StrokeCap.Round,
                        join = StrokeJoin.Round
                    )
                )
                drawLine(
                    color = color,
                    start = Offset(w * 0.39f, h * 0.66f),
                    end = Offset(w * 0.61f, h * 0.66f),
                    strokeWidth = strokeWidth,
                    cap = StrokeCap.Round
                )
            }

            BottomTab.FLIGHTS -> {
                rotate(degrees = -45f, pivot = Offset(cx, cy)) {
                    val plane = Path().apply {
                        // Sleek jet pointing right (rotated -45 deg -> upper-right)
                        moveTo(w * 0.88f, cy)
                        quadraticTo(w * 0.88f, cy - h * 0.07f, w * 0.74f, cy - h * 0.07f)
                        lineTo(w * 0.55f, cy - h * 0.07f)
                        lineTo(w * 0.36f, cy - h * 0.40f)
                        lineTo(w * 0.25f, cy - h * 0.40f)
                        lineTo(w * 0.36f, cy - h * 0.07f)
                        lineTo(w * 0.20f, cy - h * 0.06f)
                        lineTo(w * 0.12f, cy - h * 0.21f)
                        lineTo(w * 0.06f, cy - h * 0.21f)
                        lineTo(w * 0.11f, cy)
                        lineTo(w * 0.06f, cy + h * 0.21f)
                        lineTo(w * 0.12f, cy + h * 0.21f)
                        lineTo(w * 0.20f, cy + h * 0.06f)
                        lineTo(w * 0.36f, cy + h * 0.07f)
                        lineTo(w * 0.25f, cy + h * 0.40f)
                        lineTo(w * 0.36f, cy + h * 0.40f)
                        lineTo(w * 0.55f, cy + h * 0.07f)
                        lineTo(w * 0.74f, cy + h * 0.07f)
                        quadraticTo(w * 0.88f, cy + h * 0.07f, w * 0.88f, cy)
                        close()
                    }
                    drawPath(
                        path = plane,
                        color = color.copy(alpha = 0.85f + 0.15f * activeProgress)
                    )
                }
            }

            BottomTab.MAP -> {
                val navArrow = Path().apply {
                    moveTo(w * 0.84f, h * 0.16f)
                    lineTo(w * 0.54f, h * 0.86f)
                    lineTo(w * 0.44f, h * 0.56f)
                    lineTo(w * 0.14f, h * 0.46f)
                    close()
                }
                if (activeProgress > 0.01f) {
                    drawPath(
                        path = navArrow,
                        color = color.copy(alpha = 0.22f * activeProgress)
                    )
                }
                drawPath(
                    path = navArrow,
                    color = color,
                    style = Stroke(
                        width = strokeWidth,
                        cap = StrokeCap.Round,
                        join = StrokeJoin.Round
                    )
                )
            }

            BottomTab.AI -> {
                val sparkle = Path().apply {
                    moveTo(cx, h * 0.11f)
                    quadraticTo(cx, cy, w * 0.89f, cy)
                    quadraticTo(cx, cy, cx, h * 0.89f)
                    quadraticTo(cx, cy, w * 0.11f, cy)
                    quadraticTo(cx, cy, cx, h * 0.11f)
                    close()
                }
                if (activeProgress > 0.01f) {
                    drawPath(
                        path = sparkle,
                        color = color.copy(alpha = 0.26f * activeProgress)
                    )
                }
                drawPath(
                    path = sparkle,
                    color = color,
                    style = Stroke(
                        width = strokeWidth * 0.92f,
                        cap = StrokeCap.Round,
                        join = StrokeJoin.Round
                    )
                )
                // Subtle accent star dot in top-right quadrant
                drawCircle(
                    color = color.copy(alpha = 0.65f + 0.35f * activeProgress),
                    radius = w * (0.065f + 0.02f * activeProgress),
                    center = Offset(w * 0.79f, h * 0.21f)
                )
            }
        }
    }
}

@Composable
fun BackChevronIcon(
    tint: Color = Color(0xFF0B0B0B),
    modifier: Modifier = Modifier.size(21.dp)
) {
    Canvas(modifier = modifier) {
        val w = size.width
        val h = size.height
        val path = Path().apply {
            moveTo(w * 0.62f, h * 0.25f)
            lineTo(w * 0.36f, h * 0.5f)
            lineTo(w * 0.62f, h * 0.75f)
        }
        drawPath(
            path = path,
            color = tint,
            style = Stroke(width = w * 0.11f, cap = StrokeCap.Round, join = StrokeJoin.Round)
        )
    }
}

@Composable
fun DoubleChevronIcon(
    expanded: Boolean,
    tint: Color = FlightColors.BlueIos,
    modifier: Modifier = Modifier.size(width = 14.dp, height = 17.dp)
) {
    val scaleAnim by animateFloatAsState(
        targetValue = if (expanded) 1.15f else 1f,
        animationSpec = spring(dampingRatio = Spring.DampingRatioMediumBouncy),
        label = "chevronScale"
    )
    val spread by animateFloatAsState(
        targetValue = if (expanded) 0.05f else 0f,
        animationSpec = spring(stiffness = Spring.StiffnessMedium),
        label = "chevronSpread"
    )

    Canvas(
        modifier = modifier.graphicsLayer {
            scaleX = scaleAnim
            scaleY = scaleAnim
        }
    ) {
        val w = size.width
        val h = size.height
        val stroke = Stroke(width = w * 0.14f, cap = StrokeCap.Round, join = StrokeJoin.Round)

        val topPath = Path().apply {
            moveTo(w * 0.26f, h * (0.38f - spread))
            lineTo(w * 0.5f, h * (0.18f - spread))
            lineTo(w * 0.74f, h * (0.38f - spread))
        }
        val bottomPath = Path().apply {
            moveTo(w * 0.26f, h * (0.62f + spread))
            lineTo(w * 0.5f, h * (0.82f + spread))
            lineTo(w * 0.74f, h * (0.62f + spread))
        }
        drawPath(topPath, color = tint, style = stroke)
        drawPath(bottomPath, color = tint, style = stroke)
    }
}

@Composable
fun ChatBubbleDotIcon(
    tint: Color = Color(0xFF18181B),
    modifier: Modifier = Modifier.size(20.dp)
) {
    Canvas(modifier = modifier) {
        val w = size.width
        val h = size.height
        // Outer speech bubble circle + tail
        drawCircle(
            color = tint,
            radius = w * 0.34f,
            center = Offset(w * 0.52f, h * 0.48f),
            style = Stroke(width = w * 0.085f)
        )
        val tail = Path().apply {
            moveTo(w * 0.25f, h * 0.66f)
            lineTo(w * 0.16f, h * 0.84f)
            lineTo(w * 0.37f, h * 0.77f)
        }
        drawPath(
            path = tail,
            color = tint,
            style = Stroke(width = w * 0.085f, cap = StrokeCap.Round, join = StrokeJoin.Round)
        )
        drawCircle(
            color = tint,
            radius = w * 0.095f,
            center = Offset(w * 0.52f, h * 0.48f)
        )
    }
}

@Composable
fun BookmarkRibbonIcon(
    filled: Boolean,
    tint: Color = Color(0xFF1C1C1E),
    modifier: Modifier = Modifier.size(20.dp)
) {
    val bounce by animateFloatAsState(
        targetValue = if (filled) 1.14f else 1f,
        animationSpec = spring(dampingRatio = Spring.DampingRatioHighBouncy),
        label = "bookmarkBounce"
    )
    Canvas(
        modifier = modifier.graphicsLayer {
            scaleX = bounce
            scaleY = bounce
        }
    ) {
        val w = size.width
        val h = size.height
        val path = Path().apply {
            moveTo(w * 0.25f, h * 0.15f)
            lineTo(w * 0.75f, h * 0.15f)
            lineTo(w * 0.75f, h * 0.85f)
            lineTo(w * 0.5f, h * 0.66f)
            lineTo(w * 0.25f, h * 0.85f)
            close()
        }
        if (filled) {
            drawPath(path = path, color = tint)
        }
        drawPath(
            path = path,
            color = tint,
            style = Stroke(width = w * 0.085f, cap = StrokeCap.Round, join = StrokeJoin.Round)
        )
    }
}

@Composable
fun LocationPinIcon(
    tint: Color = Color(0xFF141416),
    modifier: Modifier = Modifier.size(20.dp)
) {
    Canvas(modifier = modifier) {
        val w = size.width
        val h = size.height
        val pinPath = Path().apply {
            moveTo(w * 0.5f, h * 0.88f)
            cubicTo(w * 0.22f, h * 0.62f, w * 0.22f, h * 0.42f, w * 0.22f, h * 0.40f)
            cubicTo(w * 0.22f, h * 0.22f, w * 0.35f, h * 0.12f, w * 0.5f, h * 0.12f)
            cubicTo(w * 0.65f, h * 0.12f, w * 0.78f, h * 0.22f, w * 0.78f, h * 0.40f)
            cubicTo(w * 0.78f, h * 0.42f, w * 0.78f, h * 0.62f, w * 0.5f, h * 0.88f)
            close()
        }
        drawPath(
            path = pinPath,
            color = tint,
            style = Stroke(width = w * 0.085f, cap = StrokeCap.Round, join = StrokeJoin.Round)
        )
        drawCircle(
            color = tint,
            radius = w * 0.095f,
            center = Offset(w * 0.5f, h * 0.40f),
            style = Stroke(width = w * 0.08f)
        )
    }
}

@Composable
fun MorphingBurgerIcon(
    isOpen: Boolean,
    tint: Color,
    modifier: Modifier = Modifier.size(20.dp)
) {
    val progress by animateFloatAsState(
        targetValue = if (isOpen) 1f else 0f,
        animationSpec = spring(
            dampingRatio = 0.72f,
            stiffness = Spring.StiffnessMedium
        ),
        label = "burgerMorph"
    )
    Canvas(modifier = modifier) {
        val w = size.width
        val h = size.height
        val strokeWidth = w * 0.105f
        val cy = h * 0.5f
        val topY = h * 0.29f + (cy - h * 0.29f) * progress
        val botY = h * 0.71f - (h * 0.71f - cy) * progress

        rotate(degrees = 45f * progress, pivot = Offset(w * 0.5f, topY)) {
            drawLine(
                color = tint,
                start = Offset(w * 0.2f, topY),
                end = Offset(w * 0.8f, topY),
                strokeWidth = strokeWidth,
                cap = StrokeCap.Round
            )
        }
        if (progress < 0.85f) {
            drawLine(
                color = tint.copy(alpha = 1f - progress),
                start = Offset(w * (0.2f + 0.3f * progress), cy),
                end = Offset(w * (0.8f - 0.3f * progress), cy),
                strokeWidth = strokeWidth,
                cap = StrokeCap.Round
            )
        }
        rotate(degrees = -45f * progress, pivot = Offset(w * 0.5f, botY)) {
            drawLine(
                color = tint,
                start = Offset(w * 0.2f, botY),
                end = Offset(w * 0.8f, botY),
                strokeWidth = strokeWidth,
                cap = StrokeCap.Round
            )
        }
    }
}

@Composable
fun DashedFlightTrack(
    trackState: TrackState,
    progress: Float,
    pillBgColor: Color,
    modifier: Modifier = Modifier
) {
    val animatedProgress by animateFloatAsState(
        targetValue = progress.coerceIn(0.06f, 0.94f),
        animationSpec = spring(
            dampingRatio = 0.78f,
            stiffness = Spring.StiffnessLow
        ),
        label = "trackProgress"
    )

    val infiniteTransition = rememberInfiniteTransition(label = "planeFloat")
    val planeDrift by infiniteTransition.animateFloat(
        initialValue = -1.5f,
        targetValue = 1.5f,
        animationSpec = infiniteRepeatable(
            animation = tween(1300, easing = FastOutSlowInEasing),
            repeatMode = RepeatMode.Reverse
        ),
        label = "planeDrift"
    )

    Canvas(modifier = modifier.height(20.dp)) {
        val w = size.width
        val cy = size.height / 2f

        // Dashed horizontal track
        drawLine(
            color = Color(0xFF3F3F46),
            start = Offset(4.dp.toPx(), cy),
            end = Offset(w - 4.dp.toPx(), cy),
            strokeWidth = 1.6.dp.toPx(),
            pathEffect = PathEffect.dashPathEffect(
                floatArrayOf(3.5.dp.toPx(), 3.2.dp.toPx()),
                0f
            )
        )

        when (trackState) {
            TrackState.START -> {
                drawCircle(
                    color = Color(0xFF09090B),
                    radius = 4.dp.toPx(),
                    center = Offset(5.dp.toPx(), cy)
                )
            }

            TrackState.END -> {
                drawCircle(
                    color = Color(0xFF09090B),
                    radius = 4.dp.toPx(),
                    center = Offset(w - 5.dp.toPx(), cy)
                )
            }

            TrackState.PLANE -> {
                val px = (w * animatedProgress + planeDrift.dp.toPx()).coerceIn(14.dp.toPx(), w - 14.dp.toPx())
                // Mask dashed line behind plane icon
                drawRoundRect(
                    color = pillBgColor,
                    topLeft = Offset(px - 10.dp.toPx(), cy - 8.dp.toPx()),
                    size = Size(20.dp.toPx(), 16.dp.toPx()),
                    cornerRadius = CornerRadius(4.dp.toPx())
                )
                // Draw rightward airplane silhouette
                translate(left = px, top = cy) {
                    scale(scale = 0.85f.dp.toPx() / 1f, pivot = Offset.Zero) {
                        val plane = Path().apply {
                            moveTo(8.5f, 0f)
                            lineTo(2.8f, -1.5f)
                            lineTo(-1.8f, -7.6f)
                            lineTo(-3.6f, -7.6f)
                            lineTo(-1.4f, -1.5f)
                            lineTo(-6.2f, -1.1f)
                            lineTo(-8.0f, -3.6f)
                            lineTo(-9.3f, -3.6f)
                            lineTo(-8.2f, 0f)
                            lineTo(-9.3f, 3.6f)
                            lineTo(-8.0f, 3.6f)
                            lineTo(-6.2f, 1.1f)
                            lineTo(-1.4f, 1.5f)
                            lineTo(-3.6f, 7.6f)
                            lineTo(-1.8f, 7.6f)
                            lineTo(2.8f, 1.5f)
                            close()
                        }
                        drawPath(path = plane, color = Color(0xFF09090B))
                    }
                }
            }
        }
    }
}
