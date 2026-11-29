package com.example.myflight.ui.screens

import androidx.compose.animation.AnimatedContent
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.animateColorAsState
import androidx.compose.animation.animateContentSize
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
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.horizontalScroll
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
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.PathEffect
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.drawscope.rotate
import androidx.compose.ui.graphics.drawscope.scale
import androidx.compose.ui.graphics.drawscope.translate
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.platform.LocalInspectionMode
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.example.myflight.data.AirportHubOption
import com.example.myflight.data.AirportMetaDto
import com.example.myflight.data.FeedSummaryDto
import com.example.myflight.data.FlightGeoMath
import com.example.myflight.data.GatewayApiClient
import com.example.myflight.data.GeoPoint
import com.example.myflight.model.Flight
import com.example.myflight.model.TrackState
import com.example.myflight.ui.components.BookmarkRibbonIcon
import com.example.myflight.ui.components.ChatBubbleDotIcon
import com.example.myflight.ui.components.pressableScale
import com.example.myflight.ui.i18n.AppLang
import com.example.myflight.ui.i18n.LocalAppStrings
import com.example.myflight.ui.theme.FlightColors
import com.example.myflight.ui.theme.GoogleSansFontFamily
import kotlinx.coroutines.delay

private enum class HeaderOverlayPanel {
    NONE,
    SETTINGS,
    ACCOUNT
}

@Composable
fun MainMenuScreen(
    upcomingFlight: Flight,
    allFlights: List<Flight>,
    savedFlightIds: Set<String>,
    airportMeta: AirportMetaDto? = null,
    feedSummary: FeedSummaryDto? = null,
    selectedAirportIcao: String = "LZIB",
    availableHubs: List<AirportHubOption> = GatewayApiClient.defaultHubs,
    isServerConnected: Boolean = false,
    serverUrlLabel: String = "",
    currentLang: AppLang = AppLang.EN,
    onSelectLanguage: (AppLang) -> Unit = {},
    onUpdateServerUrl: (String) -> Unit = {},
    onSelectAirportHub: (String) -> Unit = {},
    onOpenFlightTracker: (String) -> Unit,
    onOpenSecurityFastTrack: () -> Unit,
    onOpenAirportMap: () -> Unit,
    onOpenFoodAndLounge: () -> Unit,
    onOpenAiAssistant: () -> Unit,
    onOpenFlightChat: (String) -> Unit = {},
    onSearchAllFlights: (String) -> Unit = {},
    onToggleSaveFlight: (String) -> Unit,
    modifier: Modifier = Modifier
) {
    var searchQuery by rememberSaveable { mutableStateOf("") }
    var isFavouritesExpanded by rememberSaveable { mutableStateOf(false) }
    var activeOverlay by remember { mutableStateOf(HeaderOverlayPanel.NONE) }
    var liveAlertsEnabled by rememberSaveable { mutableStateOf(true) }
    var metricUnitsEnabled by rememberSaveable { mutableStateOf(true) }
    var toastText by remember { mutableStateOf<String?>(null) }

    LaunchedEffect(toastText) {
        if (toastText != null) {
            delay(2200)
            toastText = null
        }
    }

    // Staggered entrance animation (immediately visible in Compose Preview)
    val isPreview = LocalInspectionMode.current
    var step1Visible by remember { mutableStateOf(isPreview) }
    var step2Visible by remember { mutableStateOf(isPreview) }
    var step3Visible by remember { mutableStateOf(isPreview) }

    LaunchedEffect(Unit) {
        step1Visible = true
        delay(65)
        step2Visible = true
        delay(65)
        step3Visible = true
    }

    val heroAlpha by animateFloatAsState(
        targetValue = if (step1Visible) 1f else 0f,
        animationSpec = tween(320, easing = FastOutSlowInEasing),
        label = "heroAlpha"
    )
    val heroOffsetY by animateFloatAsState(
        targetValue = if (step1Visible) 0f else 20f,
        animationSpec = spring(dampingRatio = 0.78f, stiffness = Spring.StiffnessMediumLow),
        label = "heroOffsetY"
    )
    val favAlpha by animateFloatAsState(
        targetValue = if (step2Visible) 1f else 0f,
        animationSpec = tween(340, easing = FastOutSlowInEasing),
        label = "favAlpha"
    )
    val favOffsetY by animateFloatAsState(
        targetValue = if (step2Visible) 0f else 24f,
        animationSpec = spring(dampingRatio = 0.78f, stiffness = Spring.StiffnessMediumLow),
        label = "favOffsetY"
    )
    val bentoAlpha by animateFloatAsState(
        targetValue = if (step3Visible) 1f else 0f,
        animationSpec = tween(360, easing = FastOutSlowInEasing),
        label = "bentoAlpha"
    )
    val bentoOffsetY by animateFloatAsState(
        targetValue = if (step3Visible) 0f else 28f,
        animationSpec = spring(dampingRatio = 0.78f, stiffness = Spring.StiffnessMediumLow),
        label = "bentoOffsetY"
    )

    val savedFlights = remember(allFlights, savedFlightIds) {
        val byId = allFlights.associateBy { it.id }
        savedFlightIds.mapNotNull { byId[it] }
    }

    // Поиск на главном экране фильтрует только избранные (saved) рейсы
    val displayedFlights = remember(savedFlights, searchQuery) {
        val q = searchQuery.trim().lowercase()
        if (q.isEmpty()) {
            savedFlights
        } else {
            savedFlights.filter { f ->
                f.code.lowercase().contains(q) ||
                    f.flightNo.lowercase().contains(q) ||
                    f.callsign.lowercase().contains(q) ||
                    f.icao24.lowercase().contains(q) ||
                    f.estDepartureIcao.lowercase().contains(q) ||
                    f.estArrivalIcao.lowercase().contains(q) ||
                    f.originCity.lowercase().contains(q) ||
                    f.destCity.lowercase().contains(q) ||
                    f.provider.lowercase().contains(q)
            }
        }
    }

    Box(modifier = modifier.fillMaxSize()) {
        Column(modifier = Modifier.fillMaxSize()) {
            // TOP HEADER: Clean GatewayHub title | Settings + Account
            GatewayHubHeader(
                activeOverlay = activeOverlay,
                onSettingsClick = {
                    activeOverlay = if (activeOverlay == HeaderOverlayPanel.SETTINGS) {
                        HeaderOverlayPanel.NONE
                    } else {
                        HeaderOverlayPanel.SETTINGS
                    }
                },
                onAccountClick = {
                    activeOverlay = if (activeOverlay == HeaderOverlayPanel.ACCOUNT) {
                        HeaderOverlayPanel.NONE
                    } else {
                        HeaderOverlayPanel.ACCOUNT
                    }
                }
            )

            // Expandable Settings / Account Quick Panel
            AnimatedVisibility(
                visible = activeOverlay != HeaderOverlayPanel.NONE,
                enter = expandVertically(
                    animationSpec = spring(dampingRatio = 0.8f, stiffness = Spring.StiffnessMediumLow)
                ) + fadeIn(tween(180)),
                exit = shrinkVertically(tween(170)) + fadeOut(tween(130))
            ) {
                HeaderQuickPanelCard(
                    panel = activeOverlay,
                    savedCount = savedFlights.size,
                    selectedAirportIcao = selectedAirportIcao,
                    availableHubs = availableHubs,
                    isServerConnected = isServerConnected,
                    serverUrlLabel = serverUrlLabel,
                    currentLang = currentLang,
                    liveAlertsEnabled = liveAlertsEnabled,
                    metricUnitsEnabled = metricUnitsEnabled,
                    onSelectLanguage = { lang ->
                        onSelectLanguage(lang)
                        toastText = if (lang == AppLang.JA) "日本語に切り替えました" else "Switched to English"
                    },
                    onUpdateServerUrl = { nextUrl ->
                        onUpdateServerUrl(nextUrl)
                        activeOverlay = HeaderOverlayPanel.NONE
                        toastText = "Remote server updated"
                    },
                    onSelectAirportHub = { code ->
                        onSelectAirportHub(code)
                        activeOverlay = HeaderOverlayPanel.NONE
                        toastText = "Switched airport to $code"
                    },
                    onToggleAlerts = { liveAlertsEnabled = !liveAlertsEnabled },
                    onToggleUnits = { metricUnitsEnabled = !metricUnitsEnabled },
                    onClose = { activeOverlay = HeaderOverlayPanel.NONE },
                    modifier = Modifier.padding(horizontal = 14.dp, vertical = 4.dp)
                )
            }

            // MAIN SCROLLABLE CONTENT
            Column(
                modifier = Modifier
                    .fillMaxSize()
                    .verticalScroll(rememberScrollState())
                    .padding(horizontal = 14.dp)
                    .padding(top = 4.dp, bottom = 14.dp),
                verticalArrangement = Arrangement.spacedBy(12.dp)
            ) {
                // 1. Search Input Pill (filters favourites here; pressing Search redirects to Flights page)
                MainMenuSearchRow(
                    query = searchQuery,
                    onQueryChange = { searchQuery = it },
                    onSearchClick = {
                        onSearchAllFlights(searchQuery.trim())
                    }
                )

                // 2. Upcoming Flight Hero Card (#9E9E9E outer + #D6D6D6 inner route pill)
                UpcomingFlightHeroCard(
                    flight = upcomingFlight,
                    onClick = { onOpenFlightTracker(upcomingFlight.id) },
                    onChatClick = { onOpenFlightChat(upcomingFlight.id) },
                    modifier = Modifier.graphicsLayer {
                        alpha = heroAlpha
                        translationY = heroOffsetY
                    }
                )

                // 3. "Your favourite flights:" Expandable Card
                FavouriteFlightsSectionCard(
                    flights = displayedFlights,
                    totalSavedCount = savedFlights.size,
                    isSearching = searchQuery.isNotBlank(),
                    searchQuery = searchQuery,
                    isExpanded = isFavouritesExpanded,
                    onToggleExpand = { isFavouritesExpanded = !isFavouritesExpanded },
                    onFlightClick = { picked ->
                        onOpenFlightTracker(picked.id)
                    },
                    onSearchAllFlightsClick = {
                        onSearchAllFlights(searchQuery.trim())
                    },
                    modifier = Modifier.graphicsLayer {
                        alpha = favAlpha
                        translationY = favOffsetY
                    }
                )

                // 4. Bento 2x2 Quick Navigation Grid
                BentoQuickNavGrid(
                    flight = upcomingFlight,
                    totalMovements = (feedSummary?.arrivalsCount ?: 53) + (feedSummary?.departuresCount ?: 45),
                    onAirportMapClick = onOpenAirportMap,
                    onFastTrackClick = onOpenSecurityFastTrack,
                    onFoodLoungeClick = onOpenFoodAndLounge,
                    onAskAiClick = onOpenAiAssistant,
                    modifier = Modifier.graphicsLayer {
                        alpha = bentoAlpha
                        translationY = bentoOffsetY
                    }
                )
            }
        }

        // Sleek Pill Toast Notification
        AnimatedVisibility(
            visible = toastText != null,
            enter = fadeIn(tween(180)) + scaleIn(initialScale = 0.92f) + slideInVertically { -it / 2 },
            exit = fadeOut(tween(150)) + scaleOut(targetScale = 0.94f),
            modifier = Modifier
                .align(Alignment.TopCenter)
                .padding(top = 54.dp)
        ) {
            Box(
                modifier = Modifier
                    .shadow(16.dp, RoundedCornerShape(50), spotColor = Color.Black)
                    .clip(RoundedCornerShape(50))
                    .background(Color(0xFFE5E5E5))
                    .padding(horizontal = 16.dp, vertical = 8.dp)
            ) {
                Text(
                    text = toastText.orEmpty(),
                    color = FlightColors.MenuTextPrimary,
                    fontSize = 12.sp,
                    fontWeight = FontWeight.SemiBold,
                    maxLines = 1
                )
            }
        }
    }
}

@Composable
private fun GatewayHubHeader(
    activeOverlay: HeaderOverlayPanel,
    onSettingsClick: () -> Unit,
    onAccountClick: () -> Unit
) {
    val gearRotation by animateFloatAsState(
        targetValue = if (activeOverlay == HeaderOverlayPanel.SETTINGS) 60f else 0f,
        animationSpec = spring(dampingRatio = 0.68f, stiffness = Spring.StiffnessMediumLow),
        label = "gearRotation"
    )
    val settingsBg by animateColorAsState(
        targetValue = if (activeOverlay == HeaderOverlayPanel.SETTINGS) FlightColors.MenuInnerPill else FlightColors.MenuSurface,
        animationSpec = tween(180),
        label = "settingsBg"
    )
    val accountBg by animateColorAsState(
        targetValue = if (activeOverlay == HeaderOverlayPanel.ACCOUNT) FlightColors.MenuInnerPill else FlightColors.MenuSurface,
        animationSpec = tween(180),
        label = "accountBg"
    )

    Row(
        modifier = Modifier
            .fillMaxWidth()
            .padding(horizontal = 16.dp, vertical = 6.dp),
        horizontalArrangement = Arrangement.SpaceBetween,
        verticalAlignment = Alignment.CenterVertically
    ) {
        // Left: Clean GatewayHub title (no green dot or LZIB pill)
        Text(
            text = "GatewayHub",
            color = Color(0xFFDADADA),
            fontSize = 17.sp,
            fontWeight = FontWeight.SemiBold,
            letterSpacing = (-0.25).sp,
            modifier = Modifier.padding(start = 2.dp)
        )

        // Right: Settings Circle + Account Pill
        Row(
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            Box(
                modifier = Modifier
                    .size(40.dp)
                    .clip(CircleShape)
                    .background(settingsBg)
                    .pressableScale(pressedScale = 0.92f, onClick = onSettingsClick),
                contentAlignment = Alignment.Center
            ) {
                SettingsGearCanvasIcon(
                    tint = FlightColors.MenuTextPrimary,
                    modifier = Modifier
                        .size(19.dp)
                        .graphicsLayer { rotationZ = gearRotation }
                )
            }

            Row(
                modifier = Modifier
                    .height(40.dp)
                    .clip(RoundedCornerShape(50))
                    .background(accountBg)
                    .pressableScale(pressedScale = 0.94f, onClick = onAccountClick)
                    .padding(horizontal = 15.dp),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(7.dp)
            ) {
                AccountUserCanvasIcon(
                    tint = FlightColors.MenuTextPrimary,
                    modifier = Modifier.size(15.dp)
                )
                Text(
                    text = LocalAppStrings.current.account,
                    color = FlightColors.MenuTextPrimary,
                    fontSize = 13.sp,
                    fontWeight = FontWeight.Medium
                )
            }
        }
    }
}

@Composable
private fun HeaderQuickPanelCard(
    panel: HeaderOverlayPanel,
    savedCount: Int,
    selectedAirportIcao: String,
    availableHubs: List<AirportHubOption>,
    isServerConnected: Boolean,
    serverUrlLabel: String,
    currentLang: AppLang,
    liveAlertsEnabled: Boolean,
    metricUnitsEnabled: Boolean,
    onSelectLanguage: (AppLang) -> Unit,
    onUpdateServerUrl: (String) -> Unit,
    onSelectAirportHub: (String) -> Unit,
    onToggleAlerts: () -> Unit,
    onToggleUnits: () -> Unit,
    onClose: () -> Unit,
    modifier: Modifier = Modifier
) {
    val strings = LocalAppStrings.current
    var serverUrlDraft by remember(serverUrlLabel) { mutableStateOf(serverUrlLabel) }

    Column(
        modifier = modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(22.dp))
            .background(Color(0xFF1A1C22))
            .border(1.dp, Color.White.copy(alpha = 0.14f), RoundedCornerShape(22.dp))
            .padding(horizontal = 15.dp, vertical = 12.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp)
    ) {
        if (panel == HeaderOverlayPanel.SETTINGS) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Column {
                    Text(
                        text = strings.settingsTitle,
                        color = Color.White,
                        fontSize = 13.sp,
                        fontWeight = FontWeight.SemiBold
                    )
                    Text(
                        text = if (isServerConnected) "${strings.connectedPrefix}${serverUrlLabel.ifEmpty { "Remote" }}" else strings.disconnectedLabel,
                        color = if (isServerConnected) Color(0xFF4ADE80) else Color(0xFFF87171),
                        fontSize = 10.5.sp
                    )
                }
                Text(
                    text = strings.done,
                    color = FlightColors.BlueIos,
                    fontSize = 12.sp,
                    fontWeight = FontWeight.SemiBold,
                    modifier = Modifier.pressableScale(onClick = onClose)
                )
            }

            // Language switcher (English / 日本語)
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Text(
                    text = strings.languageLabel,
                    color = Color(0xFFD1D5DB),
                    fontSize = 12.sp,
                    fontWeight = FontWeight.Medium
                )
                Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    AppLang.entries.forEach { lang ->
                        val active = lang == currentLang
                        Box(
                            modifier = Modifier
                                .clip(RoundedCornerShape(50))
                                .background(if (active) FlightColors.BlueIos else Color.White.copy(alpha = 0.08f))
                                .pressableScale(pressedScale = 0.94f) { onSelectLanguage(lang) }
                                .padding(horizontal = 11.dp, vertical = 4.dp)
                        ) {
                            Text(
                                text = lang.displayLabel,
                                color = Color.White,
                                fontSize = 11.sp,
                                fontWeight = if (active) FontWeight.Bold else FontWeight.Medium
                            )
                        }
                    }
                }
            }

            // Поле адреса удалённого сервера gateway23 (LAN IP / HTTPS туннель / 10.0.2.2:8000)
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(6.dp),
                verticalAlignment = Alignment.CenterVertically
            ) {
                Box(
                    modifier = Modifier
                        .weight(1f)
                        .clip(RoundedCornerShape(10.dp))
                        .background(Color.White.copy(alpha = 0.08f))
                        .padding(horizontal = 10.dp, vertical = 7.dp)
                ) {
                    if (serverUrlDraft.isEmpty()) {
                        Text(
                            text = "http://10.0.2.2:8000 or https://...",
                            color = Color(0xFF6B7280),
                            fontSize = 11.5.sp
                        )
                    }
                    BasicTextField(
                        value = serverUrlDraft,
                        onValueChange = { serverUrlDraft = it },
                        singleLine = true,
                        textStyle = TextStyle(
                            fontFamily = GoogleSansFontFamily,
                            color = Color.White,
                            fontSize = 11.5.sp,
                            fontWeight = FontWeight.Medium
                        ),
                        cursorBrush = SolidColor(FlightColors.BlueIos),
                        modifier = Modifier.fillMaxWidth()
                    )
                }
                Box(
                    modifier = Modifier
                        .clip(RoundedCornerShape(10.dp))
                        .background(FlightColors.BlueIos)
                        .pressableScale(pressedScale = 0.94f) {
                            onUpdateServerUrl(serverUrlDraft.trim())
                        }
                        .padding(horizontal = 11.dp, vertical = 7.dp)
                ) {
                    Text(
                        text = strings.syncBtn,
                        color = Color.White,
                        fontSize = 11.5.sp,
                        fontWeight = FontWeight.Bold
                    )
                }
            }

            // Быстрый выбор активного аэропорта сервера
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .horizontalScroll(rememberScrollState()),
                horizontalArrangement = Arrangement.spacedBy(6.dp)
            ) {
                availableHubs.forEach { hub ->
                    val selected = hub.icao.equals(selectedAirportIcao, ignoreCase = true)
                    Box(
                        modifier = Modifier
                            .clip(RoundedCornerShape(50))
                            .background(
                                if (selected) FlightColors.BlueIos else Color.White.copy(alpha = 0.08f)
                            )
                            .pressableScale(pressedScale = 0.94f) {
                                onSelectAirportHub(hub.icao)
                            }
                            .padding(horizontal = 10.dp, vertical = 5.dp)
                    ) {
                        Text(
                            text = "${hub.iata} (${hub.icao})",
                            color = Color.White,
                            fontSize = 11.sp,
                            fontWeight = if (selected) FontWeight.Bold else FontWeight.Medium
                        )
                    }
                }
            }

            QuickToggleRow(
                label = strings.gateDelayAlerts,
                enabled = liveAlertsEnabled,
                onToggle = onToggleAlerts
            )
            QuickToggleRow(
                label = strings.metricUnits24h,
                enabled = metricUnitsEnabled,
                onToggle = onToggleUnits
            )
        } else if (panel == HeaderOverlayPanel.ACCOUNT) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Column {
                    Text(
                        text = strings.travelerProfile,
                        color = Color.White,
                        fontSize = 13.5.sp,
                        fontWeight = FontWeight.SemiBold
                    )
                    Text(
                        text = strings.savedFlightsSynced(savedCount),
                        color = Color(0xFF9CA3AF),
                        fontSize = 11.5.sp
                    )
                }
                Text(
                    text = strings.close,
                    color = FlightColors.BlueIos,
                    fontSize = 12.sp,
                    fontWeight = FontWeight.SemiBold,
                    modifier = Modifier.pressableScale(onClick = onClose)
                )
            }
        }
    }
}

@Composable
private fun QuickToggleRow(
    label: String,
    enabled: Boolean,
    onToggle: () -> Unit
) {
    val pillBg by animateColorAsState(
        targetValue = if (enabled) FlightColors.MenuGreenLive else Color(0xFF3A3D46),
        animationSpec = tween(180),
        label = "toggleBg"
    )
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .pressableScale(pressedScale = 0.98f, onClick = onToggle),
        horizontalArrangement = Arrangement.SpaceBetween,
        verticalAlignment = Alignment.CenterVertically
    ) {
        Text(
            text = label,
            color = Color(0xFFD1D5DB),
            fontSize = 12.sp,
            fontWeight = FontWeight.Medium
        )
        Box(
            modifier = Modifier
                .clip(RoundedCornerShape(50))
                .background(pillBg)
                .padding(horizontal = 10.dp, vertical = 3.dp)
        ) {
            Text(
                text = if (enabled) "ON" else "OFF",
                color = Color.White,
                fontSize = 10.sp,
                fontWeight = FontWeight.Bold
            )
        }
    }
}

@Composable
private fun MainMenuSearchRow(
    query: String,
    onQueryChange: (String) -> Unit,
    onSearchClick: () -> Unit
) {
    Row(
        modifier = Modifier.fillMaxWidth(),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(8.dp)
    ) {
        Row(
            modifier = Modifier
                .weight(1f)
                .height(44.dp)
                .clip(RoundedCornerShape(50))
                .background(FlightColors.MenuSurface)
                .padding(horizontal = 16.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            Box(
                modifier = Modifier.weight(1f),
                contentAlignment = Alignment.CenterStart
            ) {
                if (query.isEmpty()) {
                    Text(
                        text = "Search favourite flights",
                        color = Color(0xFF484848),
                        fontSize = 13.sp,
                        fontWeight = FontWeight.Medium,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis
                    )
                }
                BasicTextField(
                    value = query,
                    onValueChange = onQueryChange,
                    singleLine = true,
                    keyboardOptions = KeyboardOptions(imeAction = ImeAction.Search),
                    keyboardActions = KeyboardActions(onSearch = { onSearchClick() }),
                    textStyle = TextStyle(
                        fontFamily = GoogleSansFontFamily,
                        color = FlightColors.MenuTextPrimary,
                        fontSize = 13.5.sp,
                        fontWeight = FontWeight.SemiBold
                    ),
                    cursorBrush = SolidColor(FlightColors.BlueIos),
                    modifier = Modifier.fillMaxWidth()
                )
            }

            if (query.isNotEmpty()) {
                Box(
                    modifier = Modifier
                        .size(20.dp)
                        .clip(CircleShape)
                        .background(Color.Black.copy(alpha = 0.14f))
                        .pressableScale { onQueryChange("") },
                    contentAlignment = Alignment.Center
                ) {
                    Text(
                        text = "✕",
                        color = FlightColors.MenuTextPrimary,
                        fontSize = 10.sp,
                        fontWeight = FontWeight.Bold
                    )
                }
            }
        }

        // Синяя кнопка поиска: перенаправляет на страницу всех рейсов (FlightsScreen) с текущим запросом
        Box(
            modifier = Modifier
                .size(44.dp)
                .shadow(8.dp, CircleShape, spotColor = FlightColors.BlueIos.copy(alpha = 0.5f))
                .clip(CircleShape)
                .background(FlightColors.BlueIos)
                .pressableScale(pressedScale = 0.91f, onClick = onSearchClick),
            contentAlignment = Alignment.Center
        ) {
            SearchMagnifierCanvasIcon(
                tint = Color.White,
                modifier = Modifier.size(18.dp)
            )
        }
    }
}

@Composable
private fun SearchMagnifierCanvasIcon(
    tint: Color,
    modifier: Modifier = Modifier
) {
    Canvas(modifier = modifier) {
        val w = size.width
        val h = size.height
        val strokeW = w * 0.12f
        drawCircle(
            color = tint,
            radius = w * 0.31f,
            center = Offset(w * 0.43f, h * 0.43f),
            style = Stroke(width = strokeW)
        )
        drawLine(
            color = tint,
            start = Offset(w * 0.66f, h * 0.66f),
            end = Offset(w * 0.88f, h * 0.88f),
            strokeWidth = strokeW,
            cap = StrokeCap.Round
        )
    }
}

@Composable
private fun UpcomingFlightHeroCard(
    flight: Flight,
    onClick: () -> Unit,
    onChatClick: () -> Unit,
    modifier: Modifier = Modifier
) {
    val statusColor = when {
        flight.statusText.equals("Onboarding", ignoreCase = true) -> FlightColors.MenuGreenLive
        flight.isDelayed && flight.statusText.equals("Delayed", ignoreCase = true) -> FlightColors.MenuDelayRed
        else -> flight.statusStyle.color
    }

    Column(
        modifier = modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(26.dp))
            .background(FlightColors.MenuSurface)
            .padding(14.dp)
    ) {
        // Card Header: "Upcoming flight • FR 4092" | Status + Flight Chat Button
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = 4.dp)
                .padding(bottom = 10.dp),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
            Row(
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(6.dp)
            ) {
                Text(
                    text = LocalAppStrings.current.upcomingFlight,
                    color = FlightColors.MenuTextPrimary,
                    fontSize = 13.5.sp,
                    fontWeight = FontWeight.SemiBold
                )
                Text(
                    text = "• ${flight.flightNo}",
                    color = Color(0xFF4A4A4A),
                    fontSize = 11.5.sp,
                    fontWeight = FontWeight.Medium
                )
            }

            Row(
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                Text(
                    text = LocalAppStrings.current.statusMap(flight.statusText),
                    color = statusColor,
                    fontSize = 13.5.sp,
                    fontWeight = FontWeight.Bold,
                    letterSpacing = (-0.15).sp
                )
                Box(
                    modifier = Modifier
                        .size(28.dp)
                        .clip(CircleShape)
                        .background(FlightColors.MenuInnerPill)
                        .pressableScale(pressedScale = 0.9f, onClick = onChatClick),
                    contentAlignment = Alignment.Center
                ) {
                    ChatBubbleDotIcon(
                        tint = FlightColors.MenuTextPrimary,
                        modifier = Modifier.size(16.dp)
                    )
                }
            }
        }

        // Inner Silver Route Pill (#D6D6D6)
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .clip(RoundedCornerShape(18.dp))
                .background(FlightColors.MenuInnerPill)
                .pressableScale(pressedScale = 0.98f, onClick = onClick)
                .padding(horizontal = 15.dp, vertical = 13.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.SpaceBetween
        ) {
            // Left: Departure Time + Origin Code + City
            val originCityClean = flight.originCity.substringBefore(" (").trim().ifEmpty { "Gate ${flight.gate}" }
            val destCityClean = flight.destCity.substringBefore(" (").trim().ifEmpty { "Local time" }

            Column(horizontalAlignment = Alignment.Start) {
                AnimatedHeroValue(
                    value = flight.depTime,
                    fontSize = 23.sp,
                    fontWeight = FontWeight.Bold,
                    color = FlightColors.MenuTextPrimary
                )
                Spacer(modifier = Modifier.height(3.dp))
                Text(
                    text = flight.originShortCode,
                    color = FlightColors.MenuTextPrimary,
                    fontSize = 13.5.sp,
                    fontWeight = FontWeight.SemiBold
                )
                Text(
                    text = originCityClean,
                    color = Color(0xFF4A4A4A),
                    fontSize = 11.5.sp,
                    fontWeight = FontWeight.Normal,
                    maxLines = 1
                )
            }

            // Center: Live Calculated Flight Line + Plane + Provider + Delay
            Column(
                modifier = Modifier
                    .weight(1f)
                    .padding(horizontal = 12.dp),
                horizontalAlignment = Alignment.CenterHorizontally
            ) {
                HeroDashedPlaneTrack(
                    progress = flight.trackProgress,
                    pillBgColor = FlightColors.MenuInnerPill,
                    modifier = Modifier.fillMaxWidth()
                )
                Spacer(modifier = Modifier.height(3.dp))
                Text(
                    text = flight.provider,
                    color = FlightColors.MenuTextPrimary,
                    fontSize = 11.5.sp,
                    fontWeight = FontWeight.SemiBold
                )
                val delayLabel = if (flight.isDelayed) "Delay: ${flight.delayText}" else flight.delayText
                val delayColor = if (flight.isDelayed) FlightColors.MenuDelayRed else FlightColors.MenuGreenLive
                Text(
                    text = delayLabel,
                    color = delayColor,
                    fontSize = 10.5.sp,
                    fontWeight = FontWeight.Medium
                )
            }

            // Right: Arrival Time + Dest Code + City
            Column(horizontalAlignment = Alignment.End) {
                AnimatedHeroValue(
                    value = flight.arrTime,
                    fontSize = 23.sp,
                    fontWeight = FontWeight.Bold,
                    color = FlightColors.MenuTextPrimary
                )
                Spacer(modifier = Modifier.height(3.dp))
                Text(
                    text = flight.destShortCode,
                    color = FlightColors.MenuTextPrimary,
                    fontSize = 13.5.sp,
                    fontWeight = FontWeight.SemiBold
                )
                Text(
                    text = destCityClean,
                    color = Color(0xFF4A4A4A),
                    fontSize = 11.5.sp,
                    fontWeight = FontWeight.Normal,
                    maxLines = 1
                )
            }
        }

        // Интересные факты о рейсе (лайнер, дальность, терминал/гейт, живая телеметрия или посадка)
        val telemetry = remember(flight.id, flight.trackProgress) {
            FlightGeoMath.computeTelemetry(
                origin = GeoPoint(flight.originLat, flight.originLon),
                dest = GeoPoint(flight.destLat, flight.destLon),
                progress = flight.trackProgress,
                callsign = flight.callsign
            )
        }
        val liveFactLabel = when (flight.trackState) {
            TrackState.PLANE -> "${telemetry.speedKmh} km/h • ${telemetry.altitudeM} m"
            TrackState.START -> "Boarding ${flight.boardingTime}"
            TrackState.END -> "Landed • Gate ${flight.gate}"
        }

        Spacer(modifier = Modifier.height(8.dp))

        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = 2.dp),
            horizontalArrangement = Arrangement.spacedBy(6.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            FlightFactChip(
                text = telemetry.aircraftModel,
                modifier = Modifier.weight(1.25f)
            )
            FlightFactChip(
                text = "${telemetry.distanceKm} km • T${flight.terminal}/G${flight.gate}",
                modifier = Modifier.weight(1f)
            )
            FlightFactChip(
                text = liveFactLabel,
                modifier = Modifier.weight(1.1f)
            )
        }
    }
}

@Composable
private fun FlightFactChip(
    text: String,
    modifier: Modifier = Modifier
) {
    Box(
        modifier = modifier
            .clip(RoundedCornerShape(10.dp))
            .background(FlightColors.MenuInnerPill.copy(alpha = 0.72f))
            .padding(horizontal = 8.dp, vertical = 5.dp),
        contentAlignment = Alignment.Center
    ) {
        Text(
            text = text,
            color = Color(0xFF222222),
            fontSize = 10.5.sp,
            fontWeight = FontWeight.SemiBold,
            maxLines = 1,
            overflow = TextOverflow.Ellipsis
        )
    }
}

@Composable
private fun AnimatedHeroValue(
    value: String,
    fontSize: androidx.compose.ui.unit.TextUnit,
    fontWeight: FontWeight,
    color: Color
) {
    AnimatedContent(
        targetState = value,
        transitionSpec = {
            (slideInVertically { it / 2 } + fadeIn(tween(200))) togetherWith
                (slideOutVertically { -it / 2 } + fadeOut(tween(140)))
        },
        label = "heroRollValue"
    ) { target ->
        Text(
            text = target,
            color = color,
            fontSize = fontSize,
            fontWeight = fontWeight,
            letterSpacing = (-0.5).sp,
            lineHeight = fontSize
        )
    }
}

@Composable
private fun HeroDashedPlaneTrack(
    progress: Float,
    pillBgColor: Color,
    modifier: Modifier = Modifier
) {
    val animatedProgress by animateFloatAsState(
        targetValue = progress.coerceIn(0.08f, 0.92f),
        animationSpec = spring(dampingRatio = 0.8f, stiffness = Spring.StiffnessLow),
        label = "heroCalculatedProgress"
    )
    val infiniteTransition = rememberInfiniteTransition(label = "heroPlaneGlide")
    val driftDp by infiniteTransition.animateFloat(
        initialValue = -1.8f,
        targetValue = 1.8f,
        animationSpec = infiniteRepeatable(
            animation = tween(1600, easing = FastOutSlowInEasing),
            repeatMode = RepeatMode.Reverse
        ),
        label = "heroPlaneDrift"
    )

    Canvas(modifier = modifier.height(20.dp)) {
        val w = size.width
        val cy = size.height / 2f
        val padPx = 10.dp.toPx()
        val usableW = (w - padPx * 2f).coerceAtLeast(10f)
        val px = (padPx + usableW * animatedProgress + driftDp.dp.toPx()).coerceIn(padPx, w - padPx)

        drawLine(
            color = Color(0xFF6B7280),
            start = Offset(2.dp.toPx(), cy),
            end = Offset(w - 2.dp.toPx(), cy),
            strokeWidth = 1.5.dp.toPx(),
            pathEffect = PathEffect.dashPathEffect(
                floatArrayOf(3.8.dp.toPx(), 3.2.dp.toPx()),
                0f
            )
        )

        if (px > 4.dp.toPx()) {
            drawLine(
                color = Color(0xFF0284C7),
                start = Offset(2.dp.toPx(), cy),
                end = Offset(px, cy),
                strokeWidth = 2.dp.toPx()
            )
        }
        drawRoundRect(
            color = pillBgColor,
            topLeft = Offset(px - 11.dp.toPx(), cy - 8.dp.toPx()),
            size = Size(22.dp.toPx(), 16.dp.toPx()),
            cornerRadius = CornerRadius(4.dp.toPx())
        )

        translate(left = px, top = cy) {
            scale(scale = 0.88f.dp.toPx(), pivot = Offset.Zero) {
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
                drawPath(path = plane, color = FlightColors.MenuTextPrimary)
            }
        }
    }
}

@Composable
private fun FavouriteFlightsSectionCard(
    flights: List<Flight>,
    totalSavedCount: Int,
    isSearching: Boolean,
    searchQuery: String,
    isExpanded: Boolean,
    onToggleExpand: () -> Unit,
    onFlightClick: (Flight) -> Unit,
    onSearchAllFlightsClick: () -> Unit = {},
    modifier: Modifier = Modifier
) {
    val visibleItems = if (isExpanded || isSearching) flights else flights.take(3)

    Column(
        modifier = modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(26.dp))
            .background(FlightColors.MenuSurface)
            .animateContentSize(
                animationSpec = spring(
                    dampingRatio = 0.82f,
                    stiffness = Spring.StiffnessMediumLow
                )
            )
            .padding(14.dp)
    ) {
        val strings = LocalAppStrings.current
        // Section Header: "Your favourite flights:" | "5 saved"
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = 4.dp)
                .padding(bottom = 10.dp),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
            Text(
                text = if (isSearching) strings.favMatching(searchQuery) else strings.yourFavouriteFlights,
                color = FlightColors.MenuTextPrimary,
                fontSize = 13.5.sp,
                fontWeight = FontWeight.SemiBold
            )
            Text(
                text = if (isSearching) "${flights.size} / $totalSavedCount" else strings.savedCount(totalSavedCount),
                color = FlightColors.MenuTextSecondary,
                fontSize = 11.5.sp,
                fontWeight = FontWeight.Medium
            )
        }

        if (visibleItems.isEmpty()) {
            Box(
                modifier = Modifier
                    .fillMaxWidth()
                    .clip(RoundedCornerShape(18.dp))
                    .background(FlightColors.MenuInnerPill)
                    .padding(vertical = 16.dp, horizontal = 14.dp),
                contentAlignment = Alignment.Center
            ) {
                Text(
                    text = if (isSearching) strings.noFavMatch else strings.noFavYet,
                    color = FlightColors.MenuTextSecondary,
                    fontSize = 12.sp,
                    fontWeight = FontWeight.Medium,
                    textAlign = TextAlign.Center
                )
            }
        } else {
            Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                visibleItems.forEach { item ->
                    FavouriteFlightPillRow(
                        flight = item,
                        onClick = { onFlightClick(item) }
                    )
                }
            }
        }

        if (isSearching) {
            Box(
                modifier = Modifier
                    .padding(top = 10.dp)
                    .fillMaxWidth()
                    .clip(RoundedCornerShape(14.dp))
                    .background(FlightColors.BlueIos.copy(alpha = 0.16f))
                    .pressableScale(pressedScale = 0.97f, onClick = onSearchAllFlightsClick)
                    .padding(vertical = 9.dp, horizontal = 12.dp),
                contentAlignment = Alignment.Center
            ) {
                Text(
                    text = strings.searchAllFlights,
                    color = FlightColors.BlueTabActive,
                    fontSize = 12.sp,
                    fontWeight = FontWeight.Bold,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis
                )
            }
        } else if (flights.size > 3) {
            val remaining = flights.size - 3
            Box(
                modifier = Modifier
                    .padding(top = 10.dp, start = 4.dp)
                    .pressableScale(pressedScale = 0.95f, onClick = onToggleExpand)
            ) {
                Text(
                    text = if (isExpanded) strings.showLess else strings.andMore(remaining),
                    color = Color(0xFF222222),
                    fontSize = 11.5.sp,
                    fontWeight = FontWeight.Medium
                )
            }
        }
    }
}

@Composable
private fun FavouriteFlightPillRow(
    flight: Flight,
    onClick: () -> Unit
) {
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(18.dp))
            .background(FlightColors.MenuInnerPill)
            .pressableScale(pressedScale = 0.98f, onClick = onClick)
            .padding(horizontal = 16.dp, vertical = 10.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.SpaceBetween
    ) {
        // Left: Departure Time + Origin Airport
        Column(
            modifier = Modifier.widthIn(min = 46.dp),
            horizontalAlignment = Alignment.Start
        ) {
            Text(
                text = flight.depTime,
                color = FlightColors.MenuTextPrimary,
                fontSize = 13.5.sp,
                fontWeight = FontWeight.SemiBold,
                lineHeight = 15.sp
            )
            Text(
                text = flight.originShortCode,
                color = FlightColors.MenuTextPrimary,
                fontSize = 12.sp,
                fontWeight = FontWeight.Medium,
                lineHeight = 14.sp
            )
        }

        // Center: Dashed Route Line + Status
        Column(
            modifier = Modifier
                .weight(1f)
                .padding(horizontal = 12.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.Center
        ) {
            Canvas(
                modifier = Modifier
                    .fillMaxWidth()
                    .height(6.dp)
            ) {
                val cy = size.height / 2f
                drawLine(
                    color = Color(0xFF333333),
                    start = Offset(0f, cy),
                    end = Offset(size.width, cy),
                    strokeWidth = 1.5.dp.toPx(),
                    pathEffect = PathEffect.dashPathEffect(
                        floatArrayOf(3.6.dp.toPx(), 3.0.dp.toPx()),
                        0f
                    )
                )
            }
            Spacer(modifier = Modifier.height(3.dp))
            Text(
                text = LocalAppStrings.current.statusMap(flight.favStatusText),
                color = flight.favStatusColor,
                fontSize = 10.5.sp,
                fontWeight = FontWeight.SemiBold,
                letterSpacing = (-0.1).sp
            )
        }

        // Right: Arrival Time + Destination Airport
        Column(
            modifier = Modifier.widthIn(min = 46.dp),
            horizontalAlignment = Alignment.End
        ) {
            Text(
                text = flight.arrTime,
                color = FlightColors.MenuTextPrimary,
                fontSize = 13.5.sp,
                fontWeight = FontWeight.SemiBold,
                lineHeight = 15.sp
            )
            Text(
                text = flight.destShortCode,
                color = FlightColors.MenuTextPrimary,
                fontSize = 12.sp,
                fontWeight = FontWeight.Medium,
                lineHeight = 14.sp
            )
        }
    }
}

@Composable
private fun BentoQuickNavGrid(
    flight: Flight,
    totalMovements: Int,
    onAirportMapClick: () -> Unit,
    onFastTrackClick: () -> Unit,
    onFoodLoungeClick: () -> Unit,
    onAskAiClick: () -> Unit,
    modifier: Modifier = Modifier
) {
    val secBadgeText = remember(flight.secWait) {
        if (flight.secWait.endsWith("m") && !flight.secWait.endsWith("min")) {
            flight.secWait.removeSuffix("m") + " min"
        } else {
            flight.secWait
        }
    }

    Column(
        modifier = modifier.fillMaxWidth(),
        verticalArrangement = Arrangement.spacedBy(10.dp)
    ) {
        // Row 1: Airport Map + Fast Track
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(10.dp)
        ) {
            val strings = LocalAppStrings.current
            // Tile 1: Airport Map
            BentoTileCard(
                topLabel = "Terminal ${flight.terminal}",
                title = strings.airportMap,
                subtitle = "Gate ${flight.gate} • Zone ${flight.secZone}",
                onClick = onAirportMapClick,
                badge = {
                    Box(
                        modifier = Modifier
                            .size(24.dp)
                            .clip(CircleShape)
                            .background(FlightColors.MenuInnerPill),
                        contentAlignment = Alignment.Center
                    ) {
                        BentoTriangleIcon(
                            tint = FlightColors.MenuTextPrimary,
                            modifier = Modifier.size(12.dp)
                        )
                    }
                },
                modifier = Modifier.weight(1f)
            )

            // Tile 2: Security / Fast Track
            BentoTileCard(
                topLabel = strings.security,
                title = strings.fastTrack,
                subtitle = "Boarding ${flight.boardingTime} • Zone ${flight.secZone}",
                onClick = onFastTrackClick,
                badge = {
                    Box(
                        modifier = Modifier
                            .clip(RoundedCornerShape(50))
                            .background(FlightColors.MenuInnerPill)
                            .padding(horizontal = 8.dp, vertical = 2.5.dp),
                        contentAlignment = Alignment.Center
                    ) {
                        Text(
                            text = secBadgeText,
                            color = FlightColors.MenuGreenLive,
                            fontSize = 10.sp,
                            fontWeight = FontWeight.Bold
                        )
                    }
                },
                modifier = Modifier.weight(1f)
            )
        }

        // Row 2: Food & Lounge + ASK AI
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(10.dp)
        ) {
            // Tile 3: Amenities / Food & Lounge
            BentoTileCard(
                topLabel = "Amenities",
                title = "Food & Lounge",
                subtitle = "Near Gate ${flight.gate} • Wi-Fi & Cafés",
                onClick = onFoodLoungeClick,
                badge = {
                    Box(
                        modifier = Modifier
                            .size(24.dp)
                            .clip(CircleShape)
                            .background(FlightColors.MenuInnerPill),
                        contentAlignment = Alignment.Center
                    ) {
                        BentoPinSolidIcon(
                            tint = FlightColors.BlueIos,
                            modifier = Modifier.size(13.dp)
                        )
                    }
                },
                modifier = Modifier.weight(1f)
            )

            // Tile 4: Assistant / ASK AI
            BentoTileCard(
                topLabel = "Flight Guide",
                title = "ASK AI",
                subtitle = "Tips for ${flight.code} & baggage",
                onClick = onAskAiClick,
                badge = {
                    Box(
                        modifier = Modifier
                            .size(24.dp)
                            .clip(CircleShape)
                            .background(FlightColors.MenuTextPrimary),
                        contentAlignment = Alignment.Center
                    ) {
                        BentoSparkleIcon(
                            tint = Color.White,
                            modifier = Modifier.size(12.dp)
                        )
                    }
                },
                modifier = Modifier.weight(1f)
            )
        }
    }
}

@Composable
private fun BentoTileCard(
    topLabel: String,
    title: String,
    subtitle: String,
    onClick: () -> Unit,
    badge: @Composable () -> Unit,
    modifier: Modifier = Modifier
) {
    Column(
        modifier = modifier
            .height(98.dp)
            .clip(RoundedCornerShape(22.dp))
            .background(FlightColors.MenuSurface)
            .pressableScale(pressedScale = 0.965f, onClick = onClick)
            .padding(horizontal = 14.dp, vertical = 12.dp),
        verticalArrangement = Arrangement.SpaceBetween
    ) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
            Text(
                text = topLabel,
                color = Color(0xFF333333),
                fontSize = 11.5.sp,
                fontWeight = FontWeight.Medium
            )
            badge()
        }

        Column {
            Text(
                text = title,
                color = FlightColors.MenuTextPrimary,
                fontSize = 16.sp,
                fontWeight = FontWeight.Bold,
                lineHeight = 18.sp,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis
            )
            Spacer(modifier = Modifier.height(2.dp))
            Text(
                text = subtitle,
                color = FlightColors.MenuTextMuted,
                fontSize = 11.sp,
                fontWeight = FontWeight.Normal,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis
            )
        }
    }
}

@Composable
private fun SettingsGearCanvasIcon(
    tint: Color,
    modifier: Modifier = Modifier
) {
    Canvas(modifier = modifier) {
        val w = size.width
        val h = size.height
        val cx = w / 2f
        val cy = h / 2f
        val strokeW = w * 0.095f

        drawCircle(
            color = tint,
            radius = w * 0.16f,
            center = Offset(cx, cy),
            style = Stroke(width = strokeW)
        )
        drawCircle(
            color = tint,
            radius = w * 0.33f,
            center = Offset(cx, cy),
            style = Stroke(width = strokeW)
        )
        for (i in 0 until 8) {
            rotate(degrees = i * 45f, pivot = Offset(cx, cy)) {
                drawLine(
                    color = tint,
                    start = Offset(cx, h * 0.07f),
                    end = Offset(cx, h * 0.17f),
                    strokeWidth = w * 0.115f,
                    cap = StrokeCap.Round
                )
            }
        }
    }
}

@Composable
private fun AccountUserCanvasIcon(
    tint: Color,
    modifier: Modifier = Modifier
) {
    Canvas(modifier = modifier) {
        val w = size.width
        val h = size.height
        val strokeW = w * 0.12f

        drawCircle(
            color = tint,
            radius = w * 0.21f,
            center = Offset(w * 0.5f, h * 0.30f),
            style = Stroke(width = strokeW)
        )
        val shoulders = Path().apply {
            moveTo(w * 0.16f, h * 0.88f)
            quadraticTo(w * 0.16f, h * 0.62f, w * 0.5f, h * 0.62f)
            quadraticTo(w * 0.84f, h * 0.62f, w * 0.84f, h * 0.88f)
        }
        drawPath(
            path = shoulders,
            color = tint,
            style = Stroke(width = strokeW, cap = StrokeCap.Round, join = StrokeJoin.Round)
        )
    }
}

@Composable
private fun BentoTriangleIcon(
    tint: Color,
    modifier: Modifier = Modifier
) {
    Canvas(modifier = modifier) {
        val path = Path().apply {
            moveTo(size.width * 0.5f, size.height * 0.14f)
            lineTo(size.width * 0.88f, size.height * 0.84f)
            lineTo(size.width * 0.12f, size.height * 0.84f)
            close()
        }
        drawPath(path = path, color = tint)
    }
}

@Composable
private fun BentoPinSolidIcon(
    tint: Color,
    modifier: Modifier = Modifier
) {
    Canvas(modifier = modifier) {
        val w = size.width
        val h = size.height
        val pin = Path().apply {
            moveTo(w * 0.5f, h * 0.92f)
            cubicTo(w * 0.18f, h * 0.62f, w * 0.18f, h * 0.40f, w * 0.18f, h * 0.38f)
            cubicTo(w * 0.18f, h * 0.18f, w * 0.32f, h * 0.08f, w * 0.5f, h * 0.08f)
            cubicTo(w * 0.68f, h * 0.08f, w * 0.82f, h * 0.18f, w * 0.82f, h * 0.38f)
            cubicTo(w * 0.82f, h * 0.40f, w * 0.82f, h * 0.62f, w * 0.5f, h * 0.92f)
            close()
        }
        drawPath(path = pin, color = tint)
        drawCircle(
            color = FlightColors.MenuInnerPill,
            radius = w * 0.13f,
            center = Offset(w * 0.5f, h * 0.38f)
        )
    }
}

@Composable
private fun BentoSparkleIcon(
    tint: Color,
    modifier: Modifier = Modifier
) {
    Canvas(modifier = modifier) {
        val w = size.width
        val h = size.height
        val cx = w / 2f
        val cy = h / 2f
        val star = Path().apply {
            moveTo(cx, h * 0.06f)
            quadraticTo(cx, cy, w * 0.94f, cy)
            quadraticTo(cx, cy, cx, h * 0.94f)
            quadraticTo(cx, cy, w * 0.06f, cy)
            quadraticTo(cx, cy, cx, h * 0.06f)
            close()
        }
        drawPath(path = star, color = tint)
    }
}
