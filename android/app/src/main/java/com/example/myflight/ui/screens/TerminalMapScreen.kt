package com.example.myflight.ui.screens

import androidx.compose.animation.AnimatedContent
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.animateColorAsState
import androidx.compose.animation.core.FastOutSlowInEasing
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.tween
import androidx.compose.animation.expandVertically
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.scaleIn
import androidx.compose.animation.scaleOut
import androidx.compose.animation.shrinkVertically
import androidx.compose.animation.slideInVertically
import androidx.compose.animation.slideOutVertically
import androidx.compose.animation.togetherWith
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Rect
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.TransformOrigin
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.drawscope.withTransform
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.text.TextMeasurer
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.drawText
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.rememberTextMeasurer
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.example.myflight.model.FlightRepository
import com.example.myflight.model.PoiCategory
import com.example.myflight.model.PoiIconKind
import com.example.myflight.model.TerminalInfo
import com.example.myflight.model.TerminalPoi
import com.example.myflight.ui.components.DoubleChevronIcon
import com.example.myflight.ui.components.pressableScale
import com.example.myflight.ui.theme.FlightColors
import com.example.myflight.ui.theme.GoogleSansFontFamily
import kotlinx.coroutines.delay

@Composable
fun TerminalMapScreen(
    defaultGate: String,
    initialCategory: PoiCategory = PoiCategory.ALL,
    modifier: Modifier = Modifier
) {
    var selectedTerminal by remember { mutableStateOf(FlightRepository.terminals.first()) }
    var searchQuery by remember { mutableStateOf("") }
    var isTermMenuOpen by remember { mutableStateOf(false) }
    var activeCategory by remember(initialCategory) { mutableStateOf(initialCategory) }
    var isTypeDropdownOpen by remember { mutableStateOf(false) }
    var selectedGate by remember(selectedTerminal) {
        mutableStateOf(
            if (selectedTerminal.gates.contains(defaultGate)) defaultGate
            else selectedTerminal.gates.getOrElse(3) { selectedTerminal.gates.first() }
        )
    }
    var poiToastMessage by remember { mutableStateOf<String?>(null) }

    LaunchedEffect(poiToastMessage) {
        if (poiToastMessage != null) {
            delay(2600)
            poiToastMessage = null
        }
    }

    Box(modifier = modifier.fillMaxSize()) {
        Column(
            modifier = Modifier
                .fillMaxSize()
                .verticalScroll(rememberScrollState())
                .padding(bottom = 16.dp)
        ) {
            // TOP BLUSH TERMINAL CHOOSER / SEARCH BAR (Matches Figma Screenshot 3)
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(horizontal = 16.dp, vertical = 4.dp)
                    .height(45.dp)
                    .clip(RoundedCornerShape(14.dp))
                    .background(FlightColors.PillBlush)
                    .padding(start = 14.dp, end = 10.dp),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                Box(
                    modifier = Modifier.weight(1f),
                    contentAlignment = Alignment.CenterStart
                ) {
                    if (searchQuery.isEmpty()) {
                        Text(
                            text = "Bratislava (LZIB / BTS) — search terminal POI",
                            color = FlightColors.PillPlaceholder,
                            fontSize = 12.5.sp,
                            fontWeight = FontWeight.Medium,
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis
                        )
                    }
                    BasicTextField(
                        value = searchQuery,
                        onValueChange = { searchQuery = it },
                        singleLine = true,
                        textStyle = TextStyle(
                            fontFamily = GoogleSansFontFamily,
                            color = FlightColors.PillCode,
                            fontSize = 13.sp,
                            fontWeight = FontWeight.SemiBold
                        ),
                        cursorBrush = SolidColor(FlightColors.BlueIos),
                        modifier = Modifier.fillMaxWidth()
                    )
                }

                Box(
                    modifier = Modifier
                        .size(32.dp)
                        .pressableScale { isTermMenuOpen = !isTermMenuOpen },
                    contentAlignment = Alignment.Center
                ) {
                    DoubleChevronIcon(expanded = isTermMenuOpen)
                }
            }

            Spacer(modifier = Modifier.height(12.dp))

            // INTERACTIVE TERMINAL CONCOURSE MAP CARD (Matches Figma Screenshot 3!)
            TerminalConcourseCard(
                terminal = selectedTerminal,
                pois = FlightRepository.terminalPois,
                activeCategory = activeCategory,
                searchQuery = searchQuery,
                selectedGate = selectedGate,
                poiToast = poiToastMessage,
                onPoiTap = { poi ->
                    poiToastMessage = poi.title
                },
                onGateTap = { gate ->
                    selectedGate = gate
                    poiToastMessage = "Gate $gate • Посадка открыта (${selectedTerminal.terminalName})"
                },
                modifier = Modifier.padding(horizontal = 16.dp)
            )

            Spacer(modifier = Modifier.height(12.dp))

            // BOTTOM CONTROLS SECTION: SEARCH / TYPE DROPDOWN + LEGEND
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(horizontal = 16.dp),
                horizontalArrangement = Arrangement.spacedBy(14.dp),
                verticalAlignment = Alignment.Top
            ) {
                // Left Column: Search + "Type:" Selector + Gridded Popover
                Column(
                    modifier = Modifier.weight(0.94f),
                    verticalArrangement = Arrangement.spacedBy(7.dp)
                ) {
                    Text(
                        text = "Search",
                        color = Color(0xFF8E8E93),
                        fontSize = 11.5.sp,
                        fontWeight = FontWeight.Medium
                    )

                    val hasSelection = activeCategory != PoiCategory.ALL
                    val typeBtnBg by animateColorAsState(
                        targetValue = if (hasSelection) FlightColors.PillBlush else Color(0x26EAD3D3),
                        animationSpec = tween(200),
                        label = "typeBtnBg"
                    )
                    val typeBtnTextCol by animateColorAsState(
                        targetValue = if (hasSelection) FlightColors.PillCode else Color(0xFFD4D4D8),
                        animationSpec = tween(200),
                        label = "typeBtnTextCol"
                    )

                    Row(
                        modifier = Modifier
                            .fillMaxWidth()
                            .height(40.dp)
                            .clip(RoundedCornerShape(12.dp))
                            .background(typeBtnBg)
                            .border(
                                width = 1.dp,
                                color = if (hasSelection) Color.White.copy(alpha = 0.55f) else Color.White.copy(alpha = 0.16f),
                                shape = RoundedCornerShape(12.dp)
                            )
                            .pressableScale(pressedScale = 0.96f) {
                                isTypeDropdownOpen = !isTypeDropdownOpen
                            }
                            .padding(horizontal = 12.dp),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.SpaceBetween
                    ) {
                        AnimatedContent(
                            targetState = activeCategory.displayLabel,
                            transitionSpec = {
                                fadeIn(tween(180)) togetherWith fadeOut(tween(120))
                            },
                            label = "typeLabelAnim"
                        ) { label ->
                            Text(
                                text = label,
                                color = typeBtnTextCol,
                                fontSize = 14.sp,
                                fontWeight = if (hasSelection) FontWeight.SemiBold else FontWeight.Medium
                            )
                        }
                        DoubleChevronIcon(expanded = isTypeDropdownOpen)
                    }

                    // Gridded Blush Category Popover (Matches Figma Screenshot 3!)
                    AnimatedVisibility(
                        visible = isTypeDropdownOpen,
                        enter = expandVertically(expandFrom = Alignment.Top) +
                            scaleIn(initialScale = 0.94f, transformOrigin = TransformOrigin(0f, 0f)) +
                            fadeIn(tween(180)),
                        exit = shrinkVertically(shrinkTowards = Alignment.Top) +
                            scaleOut(targetScale = 0.94f, transformOrigin = TransformOrigin(0f, 0f)) +
                            fadeOut(tween(140))
                    ) {
                        GriddedCategoryMenu(
                            activeCategory = activeCategory,
                            onSelectCategory = { picked ->
                                activeCategory = if (picked == activeCategory) PoiCategory.ALL else picked
                                isTypeDropdownOpen = false
                            }
                        )
                    }
                }

                // Right Column: Interactive Legend
                Column(
                    modifier = Modifier.weight(1.06f),
                    verticalArrangement = Arrangement.spacedBy(7.dp)
                ) {
                    Text(
                        text = "Legend:",
                        color = Color(0xFF8E8E93),
                        fontSize = 11.5.sp,
                        fontWeight = FontWeight.Medium
                    )

                    Column(
                        modifier = Modifier
                            .fillMaxWidth()
                            .clip(RoundedCornerShape(14.dp))
                            .background(Color.White.copy(alpha = 0.05f))
                            .border(1.dp, Color.White.copy(alpha = 0.10f), RoundedCornerShape(14.dp))
                            .padding(horizontal = 8.dp, vertical = 7.dp),
                        verticalArrangement = Arrangement.spacedBy(5.dp)
                    ) {
                        LegendRowItem(
                            badgeColor = FlightColors.PoiFoodGreen,
                            badgeSymbol = "☕",
                            label = "Food & Cafés",
                            isActive = activeCategory == PoiCategory.FOOD,
                            onClick = {
                                activeCategory = if (activeCategory == PoiCategory.FOOD) PoiCategory.ALL else PoiCategory.FOOD
                            }
                        )
                        LegendRowItem(
                            badgeColor = FlightColors.PoiGrey,
                            badgeSymbol = "🛋",
                            label = "Lounge & Shops",
                            isActive = activeCategory == PoiCategory.ENTERTAINMENT,
                            onClick = {
                                activeCategory = if (activeCategory == PoiCategory.ENTERTAINMENT) PoiCategory.ALL else PoiCategory.ENTERTAINMENT
                            }
                        )
                        LegendRowItem(
                            badgeColor = FlightColors.PoiGrey,
                            badgeSymbol = "🛂",
                            label = "Control & Taxi",
                            isActive = activeCategory == PoiCategory.NEEDS,
                            onClick = {
                                activeCategory = if (activeCategory == PoiCategory.NEEDS) PoiCategory.ALL else PoiCategory.NEEDS
                            }
                        )
                        val gatesRange = "${selectedTerminal.gates.first()}–${selectedTerminal.gates.last()}"
                        LegendRowItem(
                            badgeColor = FlightColors.GateYellow,
                            badgeSymbol = selectedGate,
                            badgeTextColor = Color(0xFF27272A),
                            label = "Gates $gatesRange",
                            isActive = false,
                            onClick = {
                                poiToastMessage = "Выходы на посадку: Gates $gatesRange"
                            }
                        )
                    }
                }
            }
        }

        // Backdrop for Terminal Chooser Dropdown
        if (isTermMenuOpen) {
            Box(
                modifier = Modifier
                    .fillMaxSize()
                    .clickable(
                        interactionSource = remember { MutableInteractionSource() },
                        indication = null
                    ) {
                        isTermMenuOpen = false
                    }
            )
        }

        // SLIDE-OUT TERMINAL SELECTOR DROPDOWN
        AnimatedVisibility(
            visible = isTermMenuOpen,
            enter = expandVertically(expandFrom = Alignment.Top) + fadeIn(tween(180)),
            exit = shrinkVertically(shrinkTowards = Alignment.Top) + fadeOut(tween(140)),
            modifier = Modifier.padding(top = 56.dp, start = 16.dp, end = 16.dp)
        ) {
            Column(
                modifier = Modifier
                    .fillMaxWidth()
                    .shadow(22.dp, RoundedCornerShape(18.dp), spotColor = Color.Black)
                    .clip(RoundedCornerShape(18.dp))
                    .background(Color(0xF51C1E24))
                    .border(1.dp, Color.White.copy(alpha = 0.16f), RoundedCornerShape(18.dp))
                    .padding(8.dp),
                verticalArrangement = Arrangement.spacedBy(4.dp)
            ) {
                FlightRepository.terminals.forEach { term ->
                    val isCurrent = term.code == selectedTerminal.code
                    Row(
                        modifier = Modifier
                            .fillMaxWidth()
                            .clip(RoundedCornerShape(11.dp))
                            .background(
                                if (isCurrent) FlightColors.BlueIos.copy(alpha = 0.24f)
                                else Color.Transparent
                            )
                            .pressableScale(pressedScale = 0.98f) {
                                isTermMenuOpen = false
                                if (term.isAvailable) {
                                    selectedTerminal = term
                                    searchQuery = ""
                                    poiToastMessage = "Карта: ${term.terminalName}"
                                } else {
                                    poiToastMessage = "Пока доступен только аэропорт Братислава (LZIB / BTS)"
                                }
                            }
                            .padding(horizontal = 12.dp, vertical = 9.dp),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Text(
                            text = term.fullTitle,
                            color = when {
                                isCurrent -> Color(0xFF60A5FA)
                                term.isAvailable -> Color(0xFFE4E4E7)
                                else -> Color(0xFF71717A)
                            },
                            fontSize = 12.5.sp,
                            fontWeight = if (isCurrent) FontWeight.SemiBold else FontWeight.Medium,
                            modifier = Modifier.weight(1f)
                        )
                        Text(
                            text = when {
                                isCurrent -> "✓ Активен"
                                term.isAvailable -> ""
                                else -> "Недоступен"
                            },
                            color = if (isCurrent) Color(0xFF4ADE80) else Color(0xFF71717A),
                            fontSize = 11.sp,
                            fontWeight = FontWeight.SemiBold
                        )
                    }
                }
            }
        }
    }
}

@Composable
private fun GriddedCategoryMenu(
    activeCategory: PoiCategory,
    onSelectCategory: (PoiCategory) -> Unit
) {
    val options = listOf(
        Triple(PoiCategory.FOOD, "Food", FlightColors.PoiFoodGreen),
        Triple(PoiCategory.ENTERTAINMENT, "Intertament", FlightColors.PoiGrey),
        Triple(PoiCategory.NEEDS, "Needs", FlightColors.PoiSlate),
        Triple(PoiCategory.ALL, "All types", FlightColors.BlueIos)
    )

    Column(
        modifier = Modifier
            .fillMaxWidth()
            .shadow(18.dp, RoundedCornerShape(14.dp), spotColor = Color.Black)
            .clip(RoundedCornerShape(14.dp))
            .background(Color(0xF2CCBEC1))
            .drawBehind {
                // Subtle rose graph-paper grid matching Figma Screenshot 3!
                val step = 7.dp.toPx()
                val gridCol = Color(0x28B91C1C)
                var x = step
                while (x < size.width) {
                    drawLine(gridCol, Offset(x, 0f), Offset(x, size.height), strokeWidth = 0.7f)
                    x += step
                }
                var y = step
                while (y < size.height) {
                    drawLine(gridCol, Offset(0f, y), Offset(size.width, y), strokeWidth = 0.7f)
                    y += step
                }
            }
            .border(1.dp, Color.White.copy(alpha = 0.48f), RoundedCornerShape(14.dp))
    ) {
        options.forEachIndexed { idx, (cat, title, dotCol) ->
            val isSelected = activeCategory == cat && cat != PoiCategory.ALL
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .background(
                        if (isSelected) FlightColors.BlueIos.copy(alpha = 0.22f)
                        else Color.Transparent
                    )
                    .pressableScale(pressedScale = 0.98f) {
                        onSelectCategory(cat)
                    }
                    .padding(horizontal = 13.dp, vertical = 9.dp),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Text(
                    text = title,
                    color = if (isSelected) Color(0xFF053B7A) else Color(0xFF18181B),
                    fontSize = 13.sp,
                    fontWeight = if (cat == PoiCategory.ALL) FontWeight.Medium else FontWeight.SemiBold
                )
                Box(
                    modifier = Modifier
                        .size(9.dp)
                        .clip(RoundedCornerShape(3.dp))
                        .background(dotCol)
                )
            }
            if (idx < options.lastIndex) {
                HorizontalDivider(color = Color(0x243C2D30), thickness = 1.dp)
            }
        }
    }
}

@Composable
private fun LegendRowItem(
    badgeColor: Color,
    badgeSymbol: String,
    badgeTextColor: Color = Color.White,
    label: String,
    isActive: Boolean,
    onClick: () -> Unit
) {
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(9.dp))
            .background(
                if (isActive) FlightColors.BlueIos.copy(alpha = 0.20f)
                else Color.Transparent
            )
            .border(
                width = 1.dp,
                color = if (isActive) FlightColors.BlueIos.copy(alpha = 0.50f) else Color.Transparent,
                shape = RoundedCornerShape(9.dp)
            )
            .pressableScale(pressedScale = 0.97f, onClick = onClick)
            .padding(horizontal = 6.dp, vertical = 4.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(8.dp)
    ) {
        Box(
            modifier = Modifier
                .size(22.dp)
                .clip(RoundedCornerShape(6.dp))
                .background(badgeColor),
            contentAlignment = Alignment.Center
        ) {
            Text(
                text = badgeSymbol,
                color = badgeTextColor,
                fontSize = 11.sp,
                fontWeight = FontWeight.Bold
            )
        }
        Text(
            text = label,
            color = if (isActive) Color.White else Color(0xFFD4D4D8),
            fontSize = 11.5.sp,
            fontWeight = FontWeight.Medium,
            maxLines = 1,
            overflow = TextOverflow.Ellipsis
        )
    }
}

@Composable
private fun TerminalConcourseCard(
    terminal: TerminalInfo,
    pois: List<TerminalPoi>,
    activeCategory: PoiCategory,
    searchQuery: String,
    selectedGate: String,
    poiToast: String?,
    onPoiTap: (TerminalPoi) -> Unit,
    onGateTap: (String) -> Unit,
    modifier: Modifier = Modifier
) {
    val textMeasurer = rememberTextMeasurer()
    val queryLower = searchQuery.trim().lowercase()

    // Gate positions along bottom concourse (matching 356x365 viewBox in index.html)
    val gatePositions = remember {
        listOf(
            Offset(18f, 308f),
            Offset(92f, 308f),
            Offset(156f, 308f),
            Offset(218f, 300f),
            Offset(308f, 300f)
        )
    }

    // Slice 5 concourse gates centered around selectedGate so 12-gate terminals fit cleanly
    val displayedGates = remember(terminal.gates, selectedGate) {
        if (terminal.gates.size <= 5) {
            terminal.gates
        } else {
            val idx = terminal.gates.indexOf(selectedGate).coerceAtLeast(0)
            val start = (idx - 2).coerceIn(0, terminal.gates.size - 5)
            terminal.gates.subList(start, start + 5)
        }
    }

    // Subtle pulse on highlighted POIs & active Gate
    val infiniteTransition = rememberInfiniteTransition(label = "termPulse")
    val highlightPulse by infiniteTransition.animateFloat(
        initialValue = 1f,
        targetValue = 1.07f,
        animationSpec = infiniteRepeatable(
            animation = tween(850, easing = FastOutSlowInEasing),
            repeatMode = RepeatMode.Reverse
        ),
        label = "highlightPulse"
    )

    // Animated visibility factor per POI
    val poiAlphas = pois.map { poi ->
        val catMatch = activeCategory == PoiCategory.ALL || poi.category == activeCategory
        val textMatch = queryLower.isEmpty() || poi.title.lowercase().contains(queryLower)
        val visible = catMatch && textMatch
        animateFloatAsState(
            targetValue = if (visible) 1f else 0.18f,
            animationSpec = tween(260),
            label = "poiAlpha_${poi.id}"
        ).value
    }

    Box(
        modifier = modifier
            .fillMaxWidth()
            .height(346.dp)
            .shadow(14.dp, RoundedCornerShape(18.dp), spotColor = Color.Black)
            .clip(RoundedCornerShape(18.dp))
            .background(Color.White)
    ) {
        Canvas(
            modifier = Modifier
                .fillMaxSize()
                .pointerInput(terminal, activeCategory, queryLower) {
                    detectTapGestures { tap ->
                        val sx = size.width / 356f
                        val sy = size.height / 365f
                        val s = maxOf(sx, sy)
                        val dx = (size.width - 356f * s) / 2f
                        val dy = (size.height - 365f * s) / 2f
                        val vx = (tap.x - dx) / s
                        val vy = (tap.y - dy) / s

                        // Check gate pins first
                        displayedGates.forEachIndexed { idx, gateNum ->
                            val pos = gatePositions.getOrElse(idx) { Offset(18f + idx * 68f, 305f) }
                            if (Rect(pos.x - 4f, pos.y - 4f, pos.x + 36f, pos.y + 36f).contains(Offset(vx, vy))) {
                                onGateTap(gateNum)
                                return@detectTapGestures
                            }
                        }

                        // Check POI pins
                        pois.forEach { poi ->
                            val catMatch = activeCategory == PoiCategory.ALL || poi.category == activeCategory
                            val textMatch = queryLower.isEmpty() || poi.title.lowercase().contains(queryLower)
                            if (catMatch && textMatch) {
                                val hitRect = Rect(
                                    poi.x - 4f,
                                    poi.y - 4f,
                                    poi.x + poi.width + 4f,
                                    poi.y + poi.height + 4f
                                )
                                if (hitRect.contains(Offset(vx, vy))) {
                                    onPoiTap(poi)
                                    return@detectTapGestures
                                }
                            }
                        }
                    }
                }
        ) {
            val sx = size.width / 356f
            val sy = size.height / 365f
            val s = maxOf(sx, sy)
            val dx = (size.width - 356f * s) / 2f
            val dy = (size.height - 365f * s) / 2f

            withTransform({
                translate(dx, dy)
                scale(s, s, Offset.Zero)
            }) {
                // White outer shell
                drawRect(color = Color.White, size = Size(356f, 365f))

                // Sky-Blue Indoor Concourse Floor with architectural gate cutouts
                val floorPath = Path().apply {
                    moveTo(0f, 16f)
                    lineTo(356f, 16f)
                    lineTo(356f, 288f)
                    lineTo(322f, 288f)
                    lineTo(314f, 262f)
                    lineTo(286f, 262f)
                    lineTo(278f, 296f)
                    lineTo(0f, 296f)
                    close()
                }
                drawPath(floorPath, color = FlightColors.ConcourseSkyBlue)

                // Subtle Indoor Concourse Walkways
                drawLine(
                    color = Color.White.copy(alpha = 0.22f),
                    start = Offset(24f, 155f),
                    end = Offset(328f, 155f),
                    strokeWidth = 14f,
                    cap = StrokeCap.Round
                )
                drawLine(
                    color = Color.White.copy(alpha = 0.22f),
                    start = Offset(178f, 36f),
                    end = Offset(178f, 275f),
                    strokeWidth = 14f,
                    cap = StrokeCap.Round
                )

                // Draw POI Pins
                pois.forEachIndexed { idx, poi ->
                    val alphaVal = poiAlphas[idx]
                    val isHighlighted = activeCategory != PoiCategory.ALL && poi.category == activeCategory && alphaVal > 0.5f
                    val pinScale = if (isHighlighted) highlightPulse else 1f

                    withTransform({
                        val cx = poi.x + poi.width / 2f
                        val cy = poi.y + poi.height / 2f
                        scale(pinScale, pinScale, Offset(cx, cy))
                    }) {
                        drawTerminalPoi(
                            poi = poi,
                            alpha = alphaVal,
                            highlighted = isHighlighted,
                            textMeasurer = textMeasurer
                        )
                    }
                }

                // Terminal Name Pill Badge on Left Edge ("Terminal A2")
                drawRoundRect(
                    color = FlightColors.TerminalPillGrey,
                    topLeft = Offset(-8f, 232f),
                    size = Size(178f, 46f),
                    cornerRadius = CornerRadius(12f, 12f)
                )
                drawHiResText(
                    textMeasurer = textMeasurer,
                    text = terminal.terminalName,
                    topLeft = Offset(22f, 243f),
                    fontSizeViewBox = 17.5f,
                    color = Color.White,
                    weight = FontWeight.SemiBold
                )

                // Yellow Gate Squares along Bottom Concourse
                displayedGates.forEachIndexed { idx, gateNum ->
                    val pos = gatePositions.getOrElse(idx) { Offset(18f + idx * 68f, 305f) }
                    val isSelectedGate = gateNum == selectedGate
                    val gScale = if (isSelectedGate) highlightPulse else 1f

                    withTransform({
                        scale(gScale, gScale, Offset(pos.x + 16f, pos.y + 16f))
                    }) {
                        drawRoundRect(
                            color = FlightColors.GateYellow,
                            topLeft = pos,
                            size = Size(32f, 32f),
                            cornerRadius = CornerRadius(6f, 6f)
                        )
                        if (isSelectedGate) {
                            drawRoundRect(
                                color = FlightColors.BlueIos,
                                topLeft = pos,
                                size = Size(32f, 32f),
                                cornerRadius = CornerRadius(6f, 6f),
                                style = Stroke(width = 2.6f)
                            )
                        }
                        drawHiResCenteredText(
                            textMeasurer = textMeasurer,
                            text = gateNum,
                            center = Offset(pos.x + 16f, pos.y + 16f),
                            fontSizeViewBox = 16.5f,
                            color = Color(0xFF27272A),
                            weight = FontWeight.Bold
                        )
                    }
                }
            }
        }

        // FLOATING POI / GATE INFO TOAST ON TERMINAL MAP
        AnimatedVisibility(
            visible = poiToast != null,
            enter = fadeIn(tween(180)) + slideInVertically { -it / 2 } + scaleIn(initialScale = 0.92f),
            exit = fadeOut(tween(150)) + slideOutVertically { -it / 2 },
            modifier = Modifier
                .align(Alignment.TopStart)
                .padding(12.dp)
        ) {
            Box(
                modifier = Modifier
                    .width(225.dp)
                    .shadow(12.dp, RoundedCornerShape(12.dp))
                    .clip(RoundedCornerShape(12.dp))
                    .background(Color(0xE314161C))
                    .border(1.dp, Color.White.copy(alpha = 0.22f), RoundedCornerShape(12.dp))
                    .padding(horizontal = 12.dp, vertical = 8.dp)
            ) {
                Text(
                    text = poiToast.orEmpty(),
                    color = Color.White,
                    fontSize = 11.5.sp,
                    fontWeight = FontWeight.Medium,
                    lineHeight = 15.sp
                )
            }
        }
    }
}

private fun DrawScope.drawTerminalPoi(
    poi: TerminalPoi,
    alpha: Float,
    highlighted: Boolean,
    textMeasurer: TextMeasurer
) {
    withTransform({
        translate(poi.x, poi.y)
    }) {
        when (poi.iconKind) {
            PoiIconKind.CAR_TOP -> {
                drawRoundRect(
                    color = Color(0xFF4B4D52).copy(alpha = alpha),
                    size = Size(poi.width, poi.height),
                    cornerRadius = CornerRadius(5f, 5f)
                )
                val roof = Path().apply {
                    moveTo(6f, 12f)
                    lineTo(8f, 7f)
                    lineTo(20f, 7f)
                    lineTo(22f, 12f)
                    close()
                }
                drawPath(roof, color = Color.White.copy(alpha = alpha))
                drawCircle(Color.White.copy(alpha = alpha), 2f, Offset(9f, 14f))
                drawCircle(Color.White.copy(alpha = alpha), 2f, Offset(19f, 14f))
            }

            PoiIconKind.PICKUP_BANNER -> {
                drawRoundRect(
                    color = Color(0xFF5D5E62).copy(alpha = alpha),
                    size = Size(poi.width, poi.height),
                    cornerRadius = CornerRadius(6f, 6f)
                )
                if (highlighted) {
                    drawRoundRect(
                        color = Color.White.copy(alpha = alpha),
                        size = Size(poi.width, poi.height),
                        cornerRadius = CornerRadius(6f, 6f),
                        style = Stroke(width = 2.2f)
                    )
                }
                // Person + suitcase + taxi
                drawCircle(Color.White.copy(alpha = alpha), 4f, Offset(20f, 18f))
                val body = Path().apply {
                    moveTo(15f, 24f)
                    lineTo(25f, 24f)
                    lineTo(24f, 42f)
                    lineTo(16f, 42f)
                    close()
                }
                drawPath(body, Color.White.copy(alpha = alpha))
                drawRoundRect(
                    color = Color.White.copy(alpha = alpha),
                    topLeft = Offset(10f, 30f),
                    size = Size(5f, 8f),
                    cornerRadius = CornerRadius(1f, 1f)
                )
                val car = Path().apply {
                    moveTo(34f, 34f)
                    lineTo(38f, 24f)
                    lineTo(56f, 24f)
                    lineTo(60f, 34f)
                    lineTo(62f, 34f)
                    lineTo(62f, 42f)
                    lineTo(32f, 42f)
                    lineTo(32f, 34f)
                    close()
                }
                drawPath(car, Color.White.copy(alpha = alpha))
                drawCircle(Color(0xFF5D5E62).copy(alpha = alpha), 3f, Offset(38f, 42f))
                drawCircle(Color.White.copy(alpha = alpha), 3f, Offset(38f, 42f), style = Stroke(1.5f))
                drawCircle(Color(0xFF5D5E62).copy(alpha = alpha), 3f, Offset(56f, 42f))
                drawCircle(Color.White.copy(alpha = alpha), 3f, Offset(56f, 42f), style = Stroke(1.5f))

                drawLine(
                    color = Color.White.copy(alpha = 0.3f * alpha),
                    start = Offset(72f, 8f),
                    end = Offset(72f, 48f),
                    strokeWidth = 1f
                )
                drawHiResText(
                    textMeasurer = textMeasurer,
                    text = "Pick-up",
                    topLeft = Offset(78f, 12f),
                    fontSizeViewBox = 12f,
                    color = FlightColors.PickupYellow.copy(alpha = alpha),
                    weight = FontWeight.SemiBold
                )
                drawHiResText(
                    textMeasurer = textMeasurer,
                    text = "Drop-off",
                    topLeft = Offset(78f, 29f),
                    fontSizeViewBox = 12f,
                    color = FlightColors.PickupYellow.copy(alpha = alpha),
                    weight = FontWeight.SemiBold
                )
            }

            else -> {
                val bgCol = if (poi.category == PoiCategory.FOOD) FlightColors.PoiFoodGreen else FlightColors.PoiGrey
                drawRoundRect(
                    color = bgCol.copy(alpha = alpha),
                    size = Size(poi.width, poi.height),
                    cornerRadius = CornerRadius(8f, 8f)
                )
                if (highlighted) {
                    drawRoundRect(
                        color = Color.White.copy(alpha = alpha),
                        size = Size(poi.width, poi.height),
                        cornerRadius = CornerRadius(8f, 8f),
                        style = Stroke(width = 2.4f)
                    )
                }
                val white = Color.White.copy(alpha = alpha)
                val stroke2 = Stroke(width = 2f, cap = StrokeCap.Round, join = StrokeJoin.Round)

                when (poi.iconKind) {
                    PoiIconKind.COFFEE -> {
                        val cup = Path().apply {
                            moveTo(11f, 12f)
                            lineTo(25f, 12f)
                            lineTo(23f, 22f)
                            lineTo(13f, 22f)
                            close()
                        }
                        drawPath(cup, white, style = stroke2)
                        drawLine(white, Offset(11f, 26f), Offset(25f, 26f), strokeWidth = 2f, cap = StrokeCap.Round)
                    }

                    PoiIconKind.CUTLERY -> {
                        drawLine(white, Offset(13f, 10f), Offset(13f, 18f), strokeWidth = 2f, cap = StrokeCap.Round)
                        drawLine(white, Offset(16.5f, 10f), Offset(16.5f, 18f), strokeWidth = 2f, cap = StrokeCap.Round)
                        drawLine(white, Offset(14.8f, 18f), Offset(14.8f, 27f), strokeWidth = 2f, cap = StrokeCap.Round)
                        drawLine(white, Offset(22.5f, 10f), Offset(22.5f, 27f), strokeWidth = 2.2f, cap = StrokeCap.Round)
                    }

                    PoiIconKind.COCKTAIL -> {
                        val glass = Path().apply {
                            moveTo(11f, 11f)
                            lineTo(25f, 11f)
                            lineTo(18f, 19f)
                            close()
                        }
                        drawPath(glass, white, style = stroke2)
                        drawLine(white, Offset(18f, 19f), Offset(18f, 26f), strokeWidth = 2f)
                        drawLine(white, Offset(13f, 26f), Offset(23f, 26f), strokeWidth = 2f, cap = StrokeCap.Round)
                    }

                    PoiIconKind.LOUNGE_SOFA -> {
                        drawRoundRect(white, Offset(9f, 12f), Size(18f, 10f), CornerRadius(3f, 3f))
                        drawRoundRect(white, Offset(6f, 16f), Size(24f, 9f), CornerRadius(2.5f, 2.5f))
                        drawLine(white, Offset(9f, 25f), Offset(9f, 28f), strokeWidth = 2f)
                        drawLine(white, Offset(27f, 25f), Offset(27f, 28f), strokeWidth = 2f)
                    }

                    PoiIconKind.DUTY_FREE -> {
                        drawRoundRect(white, Offset(7f, 14f), Size(16f, 15f), CornerRadius(2f, 2f))
                        val handle = Path().apply {
                            moveTo(11f, 14f)
                            cubicTo(11f, 9f, 19f, 9f, 19f, 14f)
                        }
                        drawPath(handle, white, style = Stroke(width = 1.8f, cap = StrokeCap.Round))
                    }

                    PoiIconKind.PASSPORT -> {
                        drawCircle(white, 4f, Offset(20f, 13f))
                        val shoulders = Path().apply {
                            moveTo(12f, 28f)
                            cubicTo(12f, 21f, 28f, 21f, 28f, 28f)
                            close()
                        }
                        drawPath(shoulders, white)
                        drawRoundRect(white, Offset(8.5f, 16.5f), Size(5f, 7f), CornerRadius(1f, 1f))
                    }

                    else -> Unit
                }
            }
        }
    }
}

private fun DrawScope.drawHiResText(
    textMeasurer: TextMeasurer,
    text: String,
    topLeft: Offset,
    fontSizeViewBox: Float,
    color: Color,
    weight: FontWeight
) {
    val hiRes = 3f
    val layout = textMeasurer.measure(
        text = text,
        style = TextStyle(
            color = color,
            fontFamily = GoogleSansFontFamily,
            fontSize = (fontSizeViewBox * hiRes).toSp(),
            fontWeight = weight
        )
    )
    withTransform({
        translate(topLeft.x, topLeft.y)
        scale(1f / hiRes, 1f / hiRes, Offset.Zero)
    }) {
        drawText(layout, topLeft = Offset.Zero)
    }
}

private fun DrawScope.drawHiResCenteredText(
    textMeasurer: TextMeasurer,
    text: String,
    center: Offset,
    fontSizeViewBox: Float,
    color: Color,
    weight: FontWeight
) {
    val hiRes = 3f
    val layout = textMeasurer.measure(
        text = text,
        style = TextStyle(
            color = color,
            fontFamily = GoogleSansFontFamily,
            fontSize = (fontSizeViewBox * hiRes).toSp(),
            fontWeight = weight
        )
    )
    val w = layout.size.width / hiRes
    val h = layout.size.height / hiRes
    withTransform({
        translate(center.x - w / 2f, center.y - h / 2f)
        scale(1f / hiRes, 1f / hiRes, Offset.Zero)
    }) {
        drawText(layout, topLeft = Offset.Zero)
    }
}
