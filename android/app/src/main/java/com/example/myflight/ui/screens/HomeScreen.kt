package com.example.myflight.ui.screens

import androidx.compose.animation.AnimatedContent
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.animateColorAsState
import androidx.compose.animation.core.FastOutSlowInEasing
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.Spring
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.spring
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
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.TransformOrigin
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.text.withStyle
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.example.myflight.model.AirportZoneType
import com.example.myflight.model.Flight
import com.example.myflight.ui.components.BackChevronIcon
import com.example.myflight.ui.components.BookmarkRibbonIcon
import com.example.myflight.ui.components.ChatBubbleDotIcon
import com.example.myflight.ui.components.DashedFlightTrack
import com.example.myflight.ui.components.DoubleChevronIcon
import com.example.myflight.ui.components.FlightMapFocusTarget
import com.example.myflight.ui.components.HomeMapCard
import com.example.myflight.ui.components.pressableScale
import com.example.myflight.ui.i18n.LocalAppStrings
import com.example.myflight.ui.theme.FlightColors
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch

@Composable
fun HomeScreen(
    flight: Flight,
    allFlights: List<Flight>,
    airportIcao: String = "LZIB",
    isBookmarked: Boolean,
    onToggleBookmark: () -> Unit,
    onSelectFlight: (String) -> Unit,
    onBackToMainMenu: () -> Unit,
    onOpenAllFlights: () -> Unit,
    onOpenAiAssistant: () -> Unit,
    initialAirportMode: Boolean = false,
    initialAirportZone: AirportZoneType = AirportZoneType.GATE,
    modifier: Modifier = Modifier
) {
    val scope = rememberCoroutineScope()
    var isFlightDrawerOpen by remember { mutableStateOf(false) }
    // Всегда открываем тёмную карту полёта по умолчанию; карусель и карта аэропорта открываются только по кнопке
    var isAirportMode by remember(flight.id) { mutableStateOf(false) }
    var activeAirportZone by remember(initialAirportZone) { mutableStateOf(initialAirportZone) }
    var mapFocusTarget by remember(flight.id) { mutableStateOf(FlightMapFocusTarget.ROUTE_OVERVIEW) }
    var mapFocusTrigger by remember(flight.id) { mutableIntStateOf(0) }

    // Initial entrance stagger (visible immediately in Compose Preview)
    val isPreview = androidx.compose.ui.platform.LocalInspectionMode.current
    var entered by remember { mutableStateOf(isPreview) }
    LaunchedEffect(Unit) {
        entered = true
    }
    val cardsAlpha by animateFloatAsState(
        targetValue = if (entered) 1f else 0f,
        animationSpec = tween(420, easing = FastOutSlowInEasing),
        label = "cardsAlpha"
    )
    val cardsOffsetY by animateFloatAsState(
        targetValue = if (entered) 0f else 26f,
        animationSpec = spring(dampingRatio = 0.78f, stiffness = Spring.StiffnessMediumLow),
        label = "cardsOffsetY"
    )

    Box(modifier = modifier.fillMaxSize()) {
        Column(
            modifier = Modifier
                .fillMaxSize()
                .verticalScroll(rememberScrollState())
                .padding(bottom = 12.dp)
        ) {
            // TOP 4-CONTROL HEADER ROW
            HomeTopHeaderRow(
                airportIcao = airportIcao,
                flightCode = flight.code,
                flightCallsign = flight.callsign,
                isDrawerOpen = isFlightDrawerOpen,
                isBookmarked = isBookmarked,
                onBackClick = {
                    isFlightDrawerOpen = false
                    onBackToMainMenu()
                },
                onSelectorClick = {
                    isFlightDrawerOpen = !isFlightDrawerOpen
                },
                onChatClick = {
                    isFlightDrawerOpen = false
                    onOpenAiAssistant()
                },
                onBookmarkClick = onToggleBookmark
            )

            Spacer(modifier = Modifier.height(12.dp))

            // NATIVE DARK FLIGHT ROUTE MAP CARD + AIRPORT CAROUSEL ON BURGER TAP
            HomeMapCard(
                flight = flight,
                allFlights = allFlights,
                isAirportMode = isAirportMode,
                activeZone = activeAirportZone,
                onToggleAirportMode = {
                    isAirportMode = !isAirportMode
                },
                onSelectZone = { zone ->
                    activeAirportZone = zone
                    isAirportMode = true
                },
                onSwitchToRouteMode = {
                    isAirportMode = false
                },
                onSelectFlightFromBoard = { selectedId ->
                    onSelectFlight(selectedId)
                    isAirportMode = false
                },
                focusTarget = mapFocusTarget,
                focusTrigger = mapFocusTrigger,
                modifier = Modifier.padding(horizontal = 16.dp)
            )

            Spacer(modifier = Modifier.height(12.dp))

            // 2x2 FLIGHT INFO CARDS GRID (Departure, Arrival, Provider, Status)
            FlightInfoCardsGrid(
                flight = flight,
                onDepartureClick = {
                    isAirportMode = false
                    mapFocusTarget = if (mapFocusTarget == FlightMapFocusTarget.ORIGIN) {
                        FlightMapFocusTarget.ROUTE_OVERVIEW
                    } else {
                        FlightMapFocusTarget.ORIGIN
                    }
                    mapFocusTrigger++
                },
                onArrivalClick = {
                    isAirportMode = false
                    mapFocusTarget = if (mapFocusTarget == FlightMapFocusTarget.DESTINATION) {
                        FlightMapFocusTarget.ROUTE_OVERVIEW
                    } else {
                        FlightMapFocusTarget.DESTINATION
                    }
                    mapFocusTrigger++
                },
                onProviderClick = {
                    isFlightDrawerOpen = true
                },
                onStatusClick = {
                    isAirportMode = false
                    mapFocusTarget = if (mapFocusTarget == FlightMapFocusTarget.AIRCRAFT) {
                        FlightMapFocusTarget.ROUTE_OVERVIEW
                    } else {
                        FlightMapFocusTarget.AIRCRAFT
                    }
                    mapFocusTrigger++
                },
                modifier = Modifier
                    .padding(horizontal = 16.dp)
                    .graphicsLayer {
                        alpha = cardsAlpha
                        translationY = cardsOffsetY
                    }
            )
        }

        // DIMMED SCRIM BACKDROP WHEN SLIDE-OUT FLIGHT SWITCHER IS OPEN
        AnimatedVisibility(
            visible = isFlightDrawerOpen,
            enter = fadeIn(tween(220)),
            exit = fadeOut(tween(180))
        ) {
            Box(
                modifier = Modifier
                    .fillMaxSize()
                    .background(Color.Black.copy(alpha = 0.52f))
                    .clickable(
                        interactionSource = remember { MutableInteractionSource() },
                        indication = null
                    ) {
                        isFlightDrawerOpen = false
                    }
            )
        }

        // Keep Header interactive above dimmed backdrop so user can toggle pill closed too
        if (isFlightDrawerOpen) {
            HomeTopHeaderRow(
                airportIcao = airportIcao,
                flightCode = flight.code,
                flightCallsign = flight.callsign,
                isDrawerOpen = true,
                isBookmarked = isBookmarked,
                onBackClick = {
                    isFlightDrawerOpen = false
                    onBackToMainMenu()
                },
                onSelectorClick = { isFlightDrawerOpen = false },
                onChatClick = {
                    isFlightDrawerOpen = false
                    onOpenAiAssistant()
                },
                onBookmarkClick = onToggleBookmark
            )
        }

        // SLIDE-OUT FLIGHT LIST POPOVER DRAWER (Matches Figma Screenshot 2!)
        AnimatedVisibility(
            visible = isFlightDrawerOpen,
            enter = expandVertically(
                expandFrom = Alignment.Top,
                animationSpec = spring(
                    dampingRatio = 0.78f,
                    stiffness = Spring.StiffnessMediumLow
                )
            ) + scaleIn(
                initialScale = 0.96f,
                transformOrigin = TransformOrigin(0.5f, 0f),
                animationSpec = spring(dampingRatio = 0.78f, stiffness = Spring.StiffnessMediumLow)
            ) + fadeIn(tween(200)),
            exit = shrinkVertically(
                shrinkTowards = Alignment.Top,
                animationSpec = tween(200, easing = FastOutSlowInEasing)
            ) + scaleOut(
                targetScale = 0.96f,
                transformOrigin = TransformOrigin(0.5f, 0f),
                animationSpec = tween(180)
            ) + fadeOut(tween(160)),
            modifier = Modifier
                .padding(top = 58.dp, start = 12.dp, end = 12.dp)
        ) {
            FlightSwitcherDrawer(
                flights = allFlights,
                currentFlightId = flight.id,
                onPickFlight = { pickedId ->
                    onSelectFlight(pickedId)
                    mapFocusTarget = FlightMapFocusTarget.ROUTE_OVERVIEW
                    mapFocusTrigger++
                    scope.launch {
                        delay(150)
                        isFlightDrawerOpen = false
                    }
                },
                onOpenAllFlights = {
                    isFlightDrawerOpen = false
                    onOpenAllFlights()
                }
            )
        }
    }
}

@Composable
private fun HomeTopHeaderRow(
    airportIcao: String,
    flightCode: String,
    flightCallsign: String,
    isDrawerOpen: Boolean,
    isBookmarked: Boolean,
    onBackClick: () -> Unit,
    onSelectorClick: () -> Unit,
    onChatClick: () -> Unit,
    onBookmarkClick: () -> Unit
) {
    val pillBorder by animateColorAsState(
        targetValue = if (isDrawerOpen) Color.White.copy(alpha = 0.65f) else Color.Transparent,
        animationSpec = tween(200),
        label = "pillBorder"
    )
    val bookmarkBg by animateColorAsState(
        targetValue = if (isBookmarked) FlightColors.BookmarkGold else FlightColors.CircleGreyBg,
        animationSpec = tween(220),
        label = "bookmarkBg"
    )
    val bookmarkBorder by animateColorAsState(
        targetValue = if (isBookmarked) FlightColors.BookmarkGoldBorder else FlightColors.CircleGreyBorder,
        animationSpec = tween(220),
        label = "bookmarkBorder"
    )

    Row(
        modifier = Modifier
            .fillMaxWidth()
            .padding(horizontal = 16.dp, vertical = 4.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(8.dp)
    ) {
        // 1. Blue Back Circle Button
        Box(
            modifier = Modifier
                .size(45.dp)
                .clip(CircleShape)
                .background(FlightColors.BlueIos)
                .pressableScale(pressedScale = 0.91f, onClick = onBackClick),
            contentAlignment = Alignment.Center
        ) {
            BackChevronIcon()
        }

        // 2. Flight Selector Pill ("LZIB • WZZ633" + "BTS-ATH ⌃⌄")
        Column(
            modifier = Modifier
                .weight(1f)
                .height(45.dp)
                .clip(RoundedCornerShape(14.dp))
                .background(FlightColors.PillBlush)
                .border(1.5.dp, pillBorder, RoundedCornerShape(14.dp))
                .pressableScale(pressedScale = 0.97f, onClick = onSelectorClick)
                .padding(horizontal = 13.dp),
            verticalArrangement = Arrangement.Center
        ) {
            Text(
                text = "$airportIcao • $flightCallsign",
                color = FlightColors.PillLabel,
                fontSize = 10.5.sp,
                fontWeight = FontWeight.Medium,
                lineHeight = 11.sp,
                maxLines = 1
            )
            Row(
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(5.dp)
            ) {
                AnimatedContent(
                    targetState = flightCode,
                    transitionSpec = {
                        (slideInVertically { it / 2 } + fadeIn(tween(200))) togetherWith
                            (slideOutVertically { -it / 2 } + fadeOut(tween(150)))
                    },
                    label = "headerFlightCode"
                ) { code ->
                    Text(
                        text = code,
                        color = FlightColors.PillCode,
                        fontSize = 18.sp,
                        fontWeight = FontWeight.Medium,
                        letterSpacing = 0.15.sp,
                        lineHeight = 20.sp
                    )
                }
                DoubleChevronIcon(expanded = isDrawerOpen)
            }
        }

        // 3. Speech-Bubble / Flight Assistant Circle Button
        Box(
            modifier = Modifier
                .size(45.dp)
                .clip(CircleShape)
                .background(FlightColors.CircleGreyBg)
                .border(1.5.dp, FlightColors.CircleGreyBorder, CircleShape)
                .pressableScale(pressedScale = 0.91f, onClick = onChatClick),
            contentAlignment = Alignment.Center
        ) {
            ChatBubbleDotIcon()
        }

        // 4. Bookmark Circle Button
        Box(
            modifier = Modifier
                .size(45.dp)
                .clip(CircleShape)
                .background(bookmarkBg)
                .border(1.5.dp, bookmarkBorder, CircleShape)
                .pressableScale(pressedScale = 0.91f, onClick = onBookmarkClick),
            contentAlignment = Alignment.Center
        ) {
            BookmarkRibbonIcon(filled = isBookmarked)
        }
    }
}

@Composable
private fun FlightSwitcherDrawer(
    flights: List<Flight>,
    currentFlightId: String,
    onPickFlight: (String) -> Unit,
    onOpenAllFlights: () -> Unit
) {
    LazyColumn(
        modifier = Modifier
            .fillMaxWidth()
            .heightIn(max = 418.dp)
            .shadow(26.dp, RoundedCornerShape(26.dp), spotColor = Color.Black)
            .clip(RoundedCornerShape(26.dp))
            .background(FlightColors.DrawerGlassBg)
            .border(1.dp, Color.White.copy(alpha = 0.68f), RoundedCornerShape(26.dp)),
        contentPadding = PaddingValues(horizontal = 10.dp, vertical = 9.dp),
        verticalArrangement = Arrangement.spacedBy(6.dp)
    ) {
        itemsIndexed(flights, key = { _, item -> item.id }) { index, item ->
            var rowVisible by remember { mutableStateOf(false) }
            LaunchedEffect(Unit) {
                delay(index * 24L)
                rowVisible = true
            }
            val rowAlpha by animateFloatAsState(
                targetValue = if (rowVisible) 1f else 0f,
                animationSpec = tween(220),
                label = "drawerRowAlpha_$index"
            )
            val rowSlide by animateFloatAsState(
                targetValue = if (rowVisible) 0f else -14f,
                animationSpec = spring(dampingRatio = 0.76f, stiffness = Spring.StiffnessMedium),
                label = "drawerRowSlide_$index"
            )

            val isSelected = item.id == currentFlightId
            val rowBg = if (isSelected) FlightColors.DrawerRowSelectedBg else FlightColors.DrawerRowBg
            val borderCol = if (isSelected) Color(0xFF1A88F8) else Color.Transparent

            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .height(38.dp)
                    .graphicsLayer {
                        alpha = rowAlpha
                        translationY = rowSlide
                    }
                    .clip(RoundedCornerShape(14.dp))
                    .background(rowBg)
                    .border(2.dp, borderCol, RoundedCornerShape(14.dp))
                    .pressableScale(pressedScale = 0.98f) {
                        onPickFlight(item.id)
                    }
                    .padding(horizontal = 13.dp),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(10.dp)
            ) {
                Column(modifier = Modifier.width(76.dp)) {
                    Text(
                        text = item.code,
                        color = Color(0xFF09090B),
                        fontSize = 13.5.sp,
                        fontWeight = FontWeight.SemiBold,
                        lineHeight = 14.sp,
                        maxLines = 1
                    )
                    Text(
                        text = item.callsign,
                        color = Color(0xFF52525B),
                        fontSize = 9.5.sp,
                        fontWeight = FontWeight.Medium,
                        lineHeight = 10.sp,
                        maxLines = 1
                    )
                }

                DashedFlightTrack(
                    trackState = item.trackState,
                    progress = item.trackProgress,
                    pillBgColor = rowBg,
                    modifier = Modifier.weight(1f)
                )

                Text(
                    text = item.depTime,
                    color = Color(0xFF09090B),
                    fontSize = 15.sp,
                    fontWeight = FontWeight.Medium,
                    textAlign = TextAlign.End,
                    modifier = Modifier.width(44.dp)
                )
            }
        }

        item {
            Box(
                modifier = Modifier
                    .fillMaxWidth()
                    .height(36.dp)
                    .clip(RoundedCornerShape(12.dp))
                    .background(FlightColors.BlueIos.copy(alpha = 0.14f))
                    .pressableScale(pressedScale = 0.98f, onClick = onOpenAllFlights),
                contentAlignment = Alignment.Center
            ) {
                Text(
                    text = "Search & filter all flights →",
                    color = FlightColors.BlueTabActive,
                    fontSize = 12.5.sp,
                    fontWeight = FontWeight.SemiBold
                )
            }
        }
    }
}

@Composable
private fun FlightInfoCardsGrid(
    flight: Flight,
    onDepartureClick: () -> Unit,
    onArrivalClick: () -> Unit,
    onProviderClick: () -> Unit,
    onStatusClick: () -> Unit,
    modifier: Modifier = Modifier
) {
    val infiniteTransition = rememberInfiniteTransition(label = "statusPulse")
    val statusGlowAlpha by infiniteTransition.animateFloat(
        initialValue = 0.82f,
        targetValue = 1f,
        animationSpec = infiniteRepeatable(
            animation = tween(1100, easing = FastOutSlowInEasing),
            repeatMode = RepeatMode.Reverse
        ),
        label = "statusGlow"
    )

    Column(
        modifier = modifier.fillMaxWidth(),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        // Row 1: Departure + Arrival
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            // Card 1: Departure + Gate + Delay
            Column(
                modifier = Modifier
                    .weight(1f)
                    .height(122.dp)
                    .clip(RoundedCornerShape(18.dp))
                    .background(FlightColors.CardLightBg)
                    .pressableScale(pressedScale = 0.965f, onClick = onDepartureClick)
                    .padding(horizontal = 14.dp, vertical = 10.dp),
                verticalArrangement = Arrangement.SpaceBetween
            ) {
                Column {
                    Text(
                        text = LocalAppStrings.current.departureCard,
                        color = Color(0xFF161616),
                        fontSize = 12.sp,
                        fontWeight = FontWeight.Medium
                    )
                    AnimatedRollText(
                        targetText = flight.depTime,
                        fontSize = 32.sp,
                        fontWeight = FontWeight.Normal,
                        color = Color.Black
                    )
                }

                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.Bottom
                ) {
                    Column(
                        modifier = Modifier
                            .weight(1f)
                            .padding(end = 4.dp),
                        verticalArrangement = Arrangement.spacedBy(2.dp)
                    ) {
                        Text(
                            text = "Gate:",
                            color = Color(0xFF050505),
                            fontSize = 18.sp,
                            fontWeight = FontWeight.Normal,
                            lineHeight = 19.sp
                        )
                        val delayColor = if (flight.isDelayed) FlightColors.RedDelay else FlightColors.GreenStatus
                        val bottomLabelPrefix = when {
                            flight.isDelayed -> "Delay: "
                            flight.icao24.isNotEmpty() -> "ICAO24: "
                            else -> "Info: "
                        }
                        val bottomLabelValue = when {
                            flight.isDelayed -> flight.delayText
                            flight.icao24.isNotEmpty() -> flight.icao24
                            else -> flight.delayText
                        }
                        Text(
                            text = buildAnnotatedString {
                                append(bottomLabelPrefix)
                                withStyle(SpanStyle(color = delayColor, fontWeight = FontWeight.SemiBold)) {
                                    append(bottomLabelValue)
                                }
                            },
                            color = FlightColors.TextSubtleDark,
                            fontSize = 11.sp,
                            fontWeight = FontWeight.Medium
                        )
                    }

                    val gateFontSize = when {
                        flight.gate.length <= 2 -> 38.sp
                        flight.gate.length == 3 -> 26.sp
                        else -> 21.sp
                    }
                    AnimatedRollText(
                        targetText = flight.gate,
                        fontSize = gateFontSize,
                        fontWeight = FontWeight.Normal,
                        color = Color.Black
                    )
                }
            }

            // Card 2: Arrival + Timezone + Local time
            Column(
                modifier = Modifier
                    .weight(1f)
                    .height(122.dp)
                    .clip(RoundedCornerShape(18.dp))
                    .background(FlightColors.CardMidBg)
                    .pressableScale(pressedScale = 0.965f, onClick = onArrivalClick)
                    .padding(horizontal = 14.dp, vertical = 10.dp),
                verticalArrangement = Arrangement.SpaceBetween
            ) {
                Column {
                    Text(
                        text = "Arrival",
                        color = Color(0xFF161616),
                        fontSize = 12.sp,
                        fontWeight = FontWeight.Medium
                    )
                    Row(
                        verticalAlignment = Alignment.Bottom,
                        horizontalArrangement = Arrangement.spacedBy(4.dp)
                    ) {
                        AnimatedRollText(
                            targetText = flight.arrTime,
                            fontSize = 32.sp,
                            fontWeight = FontWeight.Normal,
                            color = Color.Black
                        )
                        Text(
                            text = flight.tzLabel,
                            color = Color(0xFF141414),
                            fontSize = 11.5.sp,
                            fontWeight = FontWeight.Medium,
                            maxLines = 1,
                            modifier = Modifier.padding(bottom = 4.dp)
                        )
                    }
                }

                Text(
                    text = LocalAppStrings.current.localTime,
                    color = Color(0xFF050505),
                    fontSize = 19.sp,
                    fontWeight = FontWeight.Normal,
                    modifier = Modifier.padding(bottom = 3.dp)
                )
            }
        }

        // Row 2: Provider + Status
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            // Card 3: Provider
            Column(
                modifier = Modifier
                    .weight(1f)
                    .height(106.dp)
                    .clip(RoundedCornerShape(18.dp))
                    .background(FlightColors.CardLightBg)
                    .pressableScale(pressedScale = 0.965f, onClick = onProviderClick)
                    .padding(horizontal = 14.dp, vertical = 10.dp)
            ) {
                Text(
                    text = LocalAppStrings.current.providerCard,
                    color = Color(0xFF161616),
                    fontSize = 12.sp,
                    fontWeight = FontWeight.Medium
                )
                Spacer(modifier = Modifier.height(14.dp))
                val providerFontSize = when {
                    flight.provider.length <= 10 -> 27.sp
                    flight.provider.length <= 15 -> 20.sp
                    else -> 16.5.sp
                }
                AnimatedRollText(
                    targetText = flight.provider,
                    fontSize = providerFontSize,
                    fontWeight = FontWeight.Normal,
                    color = Color.Black
                )
            }

            // Card 4: Status
            val animatedStatusColor by animateColorAsState(
                targetValue = flight.statusStyle.color,
                animationSpec = tween(280),
                label = "statusColor"
            )
            Column(
                modifier = Modifier
                    .weight(1f)
                    .height(106.dp)
                    .clip(RoundedCornerShape(18.dp))
                    .background(FlightColors.CardMidBg)
                    .pressableScale(pressedScale = 0.965f, onClick = onStatusClick)
                    .padding(horizontal = 14.dp, vertical = 10.dp)
            ) {
                Text(
                    text = LocalAppStrings.current.statusCard,
                    color = Color(0xFF161616),
                    fontSize = 12.sp,
                    fontWeight = FontWeight.Medium
                )
                Spacer(modifier = Modifier.height(14.dp))
                AnimatedContent(
                    targetState = LocalAppStrings.current.statusMap(flight.statusText),
                    transitionSpec = {
                        (slideInVertically { it / 2 } + fadeIn(tween(220))) togetherWith
                            (slideOutVertically { -it / 2 } + fadeOut(tween(160)))
                    },
                    label = "statusRoll"
                ) { status ->
                    Text(
                        text = status,
                        color = animatedStatusColor.copy(alpha = statusGlowAlpha),
                        fontSize = 26.sp,
                        fontWeight = FontWeight.Medium,
                        letterSpacing = (-0.4).sp,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis
                    )
                }
            }
        }
    }
}

@Composable
private fun AnimatedRollText(
    targetText: String,
    fontSize: androidx.compose.ui.unit.TextUnit,
    fontWeight: FontWeight,
    color: Color
) {
    AnimatedContent(
        targetState = targetText,
        transitionSpec = {
            (slideInVertically { it / 2 } + fadeIn(tween(220))) togetherWith
                (slideOutVertically { -it / 2 } + fadeOut(tween(160)))
        },
        label = "rollText"
    ) { value ->
        Text(
            text = value,
            color = color,
            fontSize = fontSize,
            fontWeight = fontWeight,
            letterSpacing = (-0.5).sp,
            lineHeight = fontSize * 1.04f,
            maxLines = 1,
            overflow = TextOverflow.Ellipsis
        )
    }
}
