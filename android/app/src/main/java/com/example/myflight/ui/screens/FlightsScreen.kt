package com.example.myflight.ui.screens

import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.animateColorAsState
import androidx.compose.animation.core.Spring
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
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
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
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.graphics.TransformOrigin
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.text.TextRange
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.TextFieldValue
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.example.myflight.data.AirportHubOption
import com.example.myflight.data.FeedSummaryDto
import com.example.myflight.data.GatewayApiClient
import com.example.myflight.data.MovementDirection
import com.example.myflight.model.Flight
import com.example.myflight.ui.components.BookmarkRibbonIcon
import com.example.myflight.ui.components.DashedFlightTrack
import com.example.myflight.ui.components.DoubleChevronIcon
import com.example.myflight.ui.components.pressableScale
import com.example.myflight.ui.i18n.LocalAppStrings
import com.example.myflight.ui.theme.FlightColors
import com.example.myflight.ui.theme.GoogleSansFontFamily
import kotlinx.coroutines.delay

private enum class DirectionFilter {
    ALL,
    DEPARTURES,
    ARRIVALS
}

@Composable
fun FlightsScreen(
    flights: List<Flight>,
    currentFlightId: String,
    savedFlightIds: Set<String>,
    feedSummary: FeedSummaryDto? = null,
    selectedAirportIcao: String = "LZIB",
    availableHubs: List<AirportHubOption> = GatewayApiClient.defaultHubs,
    isServerConnected: Boolean = false,
    initialSearchQuery: String = "",
    searchRedirectTrigger: Int = 0,
    onSelectAirportHub: (String) -> Unit = {},
    onRefreshFromServer: () -> Unit = {},
    onSelectFlightAndOpenHome: (String) -> Unit,
    onToggleSaveFlight: (String) -> Unit,
    modifier: Modifier = Modifier
) {
    val activeHub = remember(selectedAirportIcao, availableHubs) {
        availableHubs.firstOrNull { it.icao.equals(selectedAirportIcao, ignoreCase = true) }
            ?: GatewayApiClient.defaultHubs.first()
    }
    val focusRequester = remember { FocusRequester() }
    val focusManager = LocalFocusManager.current
    var searchField by remember {
        mutableStateOf(
            TextFieldValue(
                text = initialSearchQuery,
                selection = TextRange(initialSearchQuery.length)
            )
        )
    }
    val searchQuery = searchField.text
    var directionFilter by remember {
        mutableStateOf(
            if (initialSearchQuery.isNotBlank()) DirectionFilter.ALL else DirectionFilter.DEPARTURES
        )
    }
    var onlySaved by remember { mutableStateOf(false) }
    var isAirportMenuOpen by remember { mutableStateOf(false) }
    var hubNoticeToast by remember { mutableStateOf<String?>(null) }

    LaunchedEffect(searchRedirectTrigger) {
        if (searchRedirectTrigger > 0) {
            searchField = TextFieldValue(
                text = initialSearchQuery,
                selection = TextRange(initialSearchQuery.length)
            )
            onlySaved = false
            directionFilter = if (initialSearchQuery.isNotBlank()) {
                DirectionFilter.ALL
            } else {
                DirectionFilter.DEPARTURES
            }
            delay(120)
            if (initialSearchQuery.isNotBlank()) {
                runCatching { focusRequester.requestFocus() }
            }
        }
    }

    LaunchedEffect(hubNoticeToast) {
        if (hubNoticeToast != null) {
            delay(2400)
            hubNoticeToast = null
        }
    }

    val departuresCount = feedSummary?.departuresCount
        ?: flights.count { it.direction == MovementDirection.DEPARTURE }
    val arrivalsCount = feedSummary?.arrivalsCount
        ?: flights.count { it.direction == MovementDirection.ARRIVAL }

    val filteredFlights = remember(flights, searchQuery, directionFilter, onlySaved, savedFlightIds) {
        val q = searchQuery.trim().lowercase()
        flights.filter { f ->
            val savedMatch = !onlySaved || savedFlightIds.contains(f.id)
            val dirMatch = when (directionFilter) {
                DirectionFilter.ALL -> true
                DirectionFilter.DEPARTURES -> f.direction == MovementDirection.DEPARTURE
                DirectionFilter.ARRIVALS -> f.direction == MovementDirection.ARRIVAL
            }
            val queryMatch = q.isEmpty() ||
                f.code.lowercase().contains(q) ||
                f.flightNo.lowercase().contains(q) ||
                f.callsign.lowercase().contains(q) ||
                f.icao24.lowercase().contains(q) ||
                f.estDepartureIcao.lowercase().contains(q) ||
                f.estArrivalIcao.lowercase().contains(q) ||
                f.provider.lowercase().contains(q) ||
                f.originCity.lowercase().contains(q) ||
                f.destCity.lowercase().contains(q)
            savedMatch && dirMatch && queryMatch
        }
    }

    Box(modifier = modifier.fillMaxSize()) {
        Column(modifier = Modifier.fillMaxSize()) {
            // TOP SEARCH & HUB FILTER BAR (Matches Figma Top-Right Frame!)
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(horizontal = 16.dp, vertical = 4.dp),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                // Pill 1: Search Input ("Callsign, ICAO24 or destination")
                Row(
                    modifier = Modifier
                        .weight(1.45f)
                        .height(44.dp)
                        .clip(RoundedCornerShape(14.dp))
                        .background(FlightColors.PillBlush)
                        .padding(horizontal = 11.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(6.dp)
                ) {
                    Box(
                        modifier = Modifier.weight(1f),
                        contentAlignment = Alignment.CenterStart
                    ) {
                        if (searchQuery.isEmpty()) {
                            Text(
                                text = LocalAppStrings.current.searchFlightsPlaceholder,
                                color = FlightColors.PillPlaceholder,
                                fontSize = 11.5.sp,
                                fontWeight = FontWeight.Medium,
                                maxLines = 1,
                                overflow = TextOverflow.Ellipsis
                            )
                        }
                        BasicTextField(
                            value = searchField,
                            onValueChange = { searchField = it },
                            singleLine = true,
                            keyboardOptions = KeyboardOptions(imeAction = ImeAction.Search),
                            keyboardActions = KeyboardActions(onSearch = { focusManager.clearFocus() }),
                            textStyle = TextStyle(
                                fontFamily = GoogleSansFontFamily,
                                color = FlightColors.PillCode,
                                fontSize = 12.5.sp,
                                fontWeight = FontWeight.SemiBold
                            ),
                            cursorBrush = SolidColor(FlightColors.BlueIos),
                            modifier = Modifier
                                .fillMaxWidth()
                                .focusRequester(focusRequester)
                        )
                    }

                    if (searchQuery.isNotEmpty()) {
                        Box(
                            modifier = Modifier
                                .size(18.dp)
                                .clip(CircleShape)
                                .background(FlightColors.PillCode.copy(alpha = 0.16f))
                                .pressableScale { searchField = TextFieldValue("") },
                            contentAlignment = Alignment.Center
                        ) {
                            Text(
                                text = "✕",
                                color = FlightColors.PillCode,
                                fontSize = 10.sp,
                                fontWeight = FontWeight.Bold
                            )
                        }
                    }
                }

                // Pill 2: Active Airport Hub Selector (Multi-airport via Gateway server)
                Row(
                    modifier = Modifier
                        .weight(0.85f)
                        .height(44.dp)
                        .clip(RoundedCornerShape(14.dp))
                        .background(FlightColors.PillBlush)
                        .border(
                            width = 1.5.dp,
                            color = if (isAirportMenuOpen) FlightColors.BlueIos else Color.Transparent,
                            shape = RoundedCornerShape(14.dp)
                        )
                        .pressableScale(pressedScale = 0.96f) {
                            isAirportMenuOpen = !isAirportMenuOpen
                        }
                        .padding(horizontal = 10.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.SpaceBetween
                ) {
                    Text(
                        text = "${activeHub.icao} • ${activeHub.iata}",
                        color = FlightColors.PillCode,
                        fontSize = 12.sp,
                        fontWeight = FontWeight.Bold,
                        maxLines = 1
                    )
                    DoubleChevronIcon(expanded = isAirportMenuOpen)
                }

                // Circle 3: Blue / Gold Bookmark Filter Circle Button
                val filterBtnBg by animateColorAsState(
                    targetValue = if (onlySaved) FlightColors.BookmarkGold else FlightColors.BlueIos,
                    animationSpec = tween(220),
                    label = "savedFilterBg"
                )
                Box(
                    modifier = Modifier
                        .size(44.dp)
                        .clip(CircleShape)
                        .background(filterBtnBg)
                        .pressableScale(pressedScale = 0.9f) {
                            onlySaved = !onlySaved
                        },
                    contentAlignment = Alignment.Center
                ) {
                    BookmarkRibbonIcon(
                        filled = onlySaved,
                        tint = Color(0xFF0D192B),
                        modifier = Modifier.size(19.dp)
                    )
                }
            }

            val strings = LocalAppStrings.current
            // Direction Segmented Filter Chips (Departures / Arrivals / All — matching official airport board)
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(horizontal = 16.dp, vertical = 4.dp),
                horizontalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                DirectionFilterChip(
                    label = strings.departuresChip(departuresCount),
                    selected = directionFilter == DirectionFilter.DEPARTURES,
                    onClick = { directionFilter = DirectionFilter.DEPARTURES },
                    modifier = Modifier.weight(1.2f)
                )
                DirectionFilterChip(
                    label = strings.arrivalsChip(arrivalsCount),
                    selected = directionFilter == DirectionFilter.ARRIVALS,
                    onClick = { directionFilter = DirectionFilter.ARRIVALS },
                    modifier = Modifier.weight(1.05f)
                )
                DirectionFilterChip(
                    label = strings.allChip(flights.size),
                    selected = directionFilter == DirectionFilter.ALL,
                    onClick = { directionFilter = DirectionFilter.ALL },
                    modifier = Modifier.weight(0.9f)
                )
            }

            Spacer(modifier = Modifier.height(6.dp))

            // FLIGHTS LIST
            if (filteredFlights.isEmpty()) {
                Box(
                    modifier = Modifier
                        .fillMaxSize()
                        .padding(32.dp),
                    contentAlignment = Alignment.Center
                ) {
                    val emptyText = if (onlySaved && savedFlightIds.isEmpty()) {
                        strings.noSavedFlightsMsg
                    } else {
                        strings.noFlightsFoundMsg(activeHub.title)
                    }
                    Text(
                        text = emptyText,
                        color = Color(0xFF8E8E93),
                        fontSize = 14.sp,
                        textAlign = TextAlign.Center,
                        lineHeight = 20.sp
                    )
                }
            } else {
                LazyColumn(
                    modifier = Modifier.fillMaxSize(),
                    contentPadding = PaddingValues(start = 16.dp, end = 16.dp, top = 2.dp, bottom = 18.dp),
                    verticalArrangement = Arrangement.spacedBy(10.dp)
                ) {
                    items(filteredFlights, key = { it.id }) { item ->
                        val isSelected = item.id == currentFlightId
                        val isSaved = savedFlightIds.contains(item.id)

                        FlightSearchCard(
                            flight = item,
                            isSelected = isSelected,
                            isSaved = isSaved,
                            onCardClick = { onSelectFlightAndOpenHome(item.id) },
                            onToggleBookmark = { onToggleSaveFlight(item.id) },
                            modifier = Modifier.animateItem(
                                fadeInSpec = tween(240),
                                fadeOutSpec = tween(180),
                                placementSpec = spring(
                                    dampingRatio = 0.8f,
                                    stiffness = Spring.StiffnessMediumLow
                                )
                            )
                        )
                    }
                }
            }
        }

        // Backdrop to dismiss airport dropdown
        if (isAirportMenuOpen) {
            Box(
                modifier = Modifier
                    .fillMaxSize()
                    .clickable(
                        interactionSource = remember { MutableInteractionSource() },
                        indication = null
                    ) {
                        isAirportMenuOpen = false
                    }
            )
        }

        // SLIDE-OUT MULTI-AIRPORT HUB DROPDOWN (Live Gateway23 Server)
        AnimatedVisibility(
            visible = isAirportMenuOpen,
            enter = expandVertically(expandFrom = Alignment.Top) +
                scaleIn(initialScale = 0.95f, transformOrigin = TransformOrigin(0.75f, 0f)) +
                fadeIn(tween(180)),
            exit = shrinkVertically(shrinkTowards = Alignment.Top) +
                scaleOut(targetScale = 0.95f, transformOrigin = TransformOrigin(0.75f, 0f)) +
                fadeOut(tween(140)),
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
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(horizontal = 10.dp, vertical = 4.dp),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    val strings = LocalAppStrings.current
                    Text(
                        text = if (isServerConnected) strings.serverLive else strings.serverOffline,
                        color = if (isServerConnected) Color(0xFF4ADE80) else Color(0xFFF87171),
                        fontSize = 11.sp,
                        fontWeight = FontWeight.SemiBold
                    )
                    Text(
                        text = strings.refresh,
                        color = FlightColors.BlueIos,
                        fontSize = 11.5.sp,
                        fontWeight = FontWeight.SemiBold,
                        modifier = Modifier.pressableScale {
                            isAirportMenuOpen = false
                            onRefreshFromServer()
                            hubNoticeToast = "Refreshing ${activeHub.iata} board…"
                        }
                    )
                }

                availableHubs.forEach { hub ->
                    val isSelectedHub = hub.icao.equals(selectedAirportIcao, ignoreCase = true)
                    Row(
                        modifier = Modifier
                            .fillMaxWidth()
                            .clip(RoundedCornerShape(11.dp))
                            .background(
                                if (isSelectedHub) FlightColors.BlueIos.copy(alpha = 0.26f)
                                else Color.White.copy(alpha = 0.04f)
                            )
                            .pressableScale(pressedScale = 0.98f) {
                                isAirportMenuOpen = false
                                if (!isSelectedHub) {
                                    onSelectAirportHub(hub.icao)
                                    hubNoticeToast = "Switched airport: ${hub.title}"
                                }
                            }
                            .padding(horizontal = 12.dp, vertical = 9.dp),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Text(
                            text = hub.title,
                            color = if (isSelectedHub) Color(0xFF93C5FD) else Color(0xFFE4E4E7),
                            fontSize = 13.sp,
                            fontWeight = if (isSelectedHub) FontWeight.Bold else FontWeight.Medium
                        )
                        Text(
                            text = if (isSelectedHub) LocalAppStrings.current.selectedTag else LocalAppStrings.current.selectTag,
                            color = if (isSelectedHub) Color(0xFF4ADE80) else Color(0xFF60A5FA),
                            fontSize = 11.5.sp,
                            fontWeight = FontWeight.SemiBold
                        )
                    }
                }
            }
        }

        // Toast when user taps an unavailable airport
        AnimatedVisibility(
            visible = hubNoticeToast != null,
            enter = fadeIn(tween(180)) + slideInVertically { -it / 2 } + scaleIn(initialScale = 0.94f),
            exit = fadeOut(tween(150)) + slideOutVertically { -it / 2 },
            modifier = Modifier
                .align(Alignment.TopCenter)
                .padding(top = 60.dp, start = 20.dp, end = 20.dp)
        ) {
            Box(
                modifier = Modifier
                    .shadow(16.dp, RoundedCornerShape(50), spotColor = Color.Black)
                    .clip(RoundedCornerShape(50))
                    .background(Color(0xF21E2028))
                    .border(1.dp, FlightColors.BlueIos.copy(alpha = 0.45f), RoundedCornerShape(50))
                    .padding(horizontal = 16.dp, vertical = 9.dp)
            ) {
                Text(
                    text = hubNoticeToast.orEmpty(),
                    color = Color.White,
                    fontSize = 12.sp,
                    fontWeight = FontWeight.SemiBold,
                    textAlign = TextAlign.Center
                )
            }
        }
    }
}

@Composable
private fun DirectionFilterChip(
    label: String,
    selected: Boolean,
    onClick: () -> Unit,
    modifier: Modifier = Modifier
) {
    val bg by animateColorAsState(
        targetValue = if (selected) FlightColors.BlueIos.copy(alpha = 0.24f) else Color(0xFF16161B),
        animationSpec = tween(180),
        label = "dirChipBg"
    )
    val border by animateColorAsState(
        targetValue = if (selected) FlightColors.BlueIos else Color.White.copy(alpha = 0.10f),
        animationSpec = tween(180),
        label = "dirChipBorder"
    )

    Box(
        modifier = modifier
            .height(32.dp)
            .clip(RoundedCornerShape(50))
            .background(bg)
            .border(1.dp, border, RoundedCornerShape(50))
            .pressableScale(pressedScale = 0.96f, onClick = onClick),
        contentAlignment = Alignment.Center
    ) {
        Text(
            text = label,
            color = if (selected) Color(0xFF93C5FD) else Color(0xFFA1A1AA),
            fontSize = 11.5.sp,
            fontWeight = if (selected) FontWeight.SemiBold else FontWeight.Medium,
            maxLines = 1
        )
    }
}

@Composable
private fun FlightSearchCard(
    flight: Flight,
    isSelected: Boolean,
    isSaved: Boolean,
    onCardClick: () -> Unit,
    onToggleBookmark: () -> Unit,
    modifier: Modifier = Modifier
) {
    val cardBg by animateColorAsState(
        targetValue = if (isSelected) Color(0xFF17253B) else Color(0xFF16161B),
        animationSpec = tween(220),
        label = "flightCardBg"
    )
    val borderCol by animateColorAsState(
        targetValue = if (isSelected) FlightColors.BlueIos else Color.White.copy(alpha = 0.10f),
        animationSpec = tween(220),
        label = "flightCardBorder"
    )

    val dirTag = if (flight.direction == MovementDirection.DEPARTURE) "DEP" else "ARR"
    val dirColor = if (flight.direction == MovementDirection.DEPARTURE) Color(0xFF60A5FA) else Color(0xFF4ADE80)

    Column(
        modifier = modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(18.dp))
            .background(cardBg)
            .border(1.2.dp, borderCol, RoundedCornerShape(18.dp))
            .pressableScale(pressedScale = 0.975f, onClick = onCardClick)
            .padding(horizontal = 15.dp, vertical = 13.dp),
        verticalArrangement = Arrangement.spacedBy(9.dp)
    ) {
        // Top Row: Direction + Route Code + Airline & Callsign + Quick Save button
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
            Row(
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(7.dp),
                modifier = Modifier.weight(1f)
            ) {
                Text(
                    text = dirTag,
                    color = dirColor,
                    fontSize = 10.sp,
                    fontWeight = FontWeight.Bold,
                    modifier = Modifier
                        .clip(RoundedCornerShape(6.dp))
                        .background(dirColor.copy(alpha = 0.14f))
                        .padding(horizontal = 6.dp, vertical = 2.dp)
                )
                Text(
                    text = flight.code,
                    color = Color.White,
                    fontSize = 16.5.sp,
                    fontWeight = FontWeight.SemiBold,
                    maxLines = 1
                )
                Text(
                    text = "${flight.provider} • ${flight.callsign}",
                    color = Color(0xFFA1A1AA),
                    fontSize = 11.5.sp,
                    fontWeight = FontWeight.Medium,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis
                )
            }

            Row(
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                Text(
                    text = LocalAppStrings.current.statusMap(flight.statusText),
                    color = flight.statusStyle.color,
                    fontSize = 11.5.sp,
                    fontWeight = FontWeight.SemiBold,
                    modifier = Modifier
                        .clip(RoundedCornerShape(50))
                        .background(flight.statusStyle.color.copy(alpha = 0.15f))
                        .padding(horizontal = 8.dp, vertical = 3.dp)
                )
                Box(
                    modifier = Modifier
                        .size(28.dp)
                        .clip(CircleShape)
                        .background(
                            if (isSaved) FlightColors.BookmarkGold.copy(alpha = 0.22f)
                            else Color.White.copy(alpha = 0.07f)
                        )
                        .pressableScale(pressedScale = 0.86f, onClick = onToggleBookmark),
                    contentAlignment = Alignment.Center
                ) {
                    BookmarkRibbonIcon(
                        filled = isSaved,
                        tint = if (isSaved) FlightColors.BookmarkGold else Color(0xFFD4D4D8),
                        modifier = Modifier.size(15.dp)
                    )
                }
            }
        }

        // Middle Row: Visual Figma-style Track Pill
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .clip(RoundedCornerShape(11.dp))
                .background(Color(0xFFE6E8EB))
                .padding(horizontal = 11.dp, vertical = 5.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            Text(
                text = flight.depTime,
                color = Color(0xFF09090B),
                fontSize = 13.5.sp,
                fontWeight = FontWeight.SemiBold,
                modifier = Modifier.width(42.dp)
            )
            DashedFlightTrack(
                trackState = flight.trackState,
                progress = flight.trackProgress,
                pillBgColor = Color(0xFFE6E8EB),
                modifier = Modifier.weight(1f)
            )
            Text(
                text = flight.arrTime,
                color = Color(0xFF09090B),
                fontSize = 13.5.sp,
                fontWeight = FontWeight.SemiBold,
                textAlign = TextAlign.End,
                modifier = Modifier.width(42.dp)
            )
        }

        // Bottom Row: Origin -> Destination & OpenSky ICAO24 Telemetry
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
            Text(
                text = "${flight.originCity} → ${flight.destCity}",
                color = Color(0xFFA1A1AA),
                fontSize = 11.5.sp,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis,
                modifier = Modifier.weight(1f)
            )
            val telemetryLabel = if (flight.icao24.isNotEmpty()) {
                "ICAO24 ${flight.icao24} • ${flight.delayText}"
            } else {
                "Gate ${flight.gate} • ${flight.delayText}"
            }
            val delayColor = if (flight.isDelayed) Color(0xFFF87171) else Color(0xFF4ADE80)
            Text(
                text = telemetryLabel,
                color = delayColor,
                fontSize = 11.sp,
                fontWeight = FontWeight.Medium
            )
        }
    }
}
