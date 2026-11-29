package com.example.myflight.ui

import androidx.compose.animation.AnimatedContent
import androidx.compose.animation.core.FastOutSlowInEasing
import androidx.compose.animation.core.tween
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.slideInHorizontally
import androidx.compose.animation.slideOutHorizontally
import androidx.compose.animation.togetherWith
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.consumeWindowInsets
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawing
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableLongStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalInspectionMode
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.tooling.preview.Preview
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.example.myflight.data.BratislavaFeedBundle
import com.example.myflight.data.FlightGeoMath
import com.example.myflight.data.GatewayApiClient
import com.example.myflight.model.AirportZoneType
import com.example.myflight.model.BottomTab
import com.example.myflight.model.PoiCategory
import com.example.myflight.ui.components.BottomFlightNavBar
import com.example.myflight.ui.components.pressableScale
import com.example.myflight.ui.i18n.AppI18nStore
import com.example.myflight.ui.i18n.AppLang
import com.example.myflight.ui.i18n.LocalAppStrings
import com.example.myflight.ui.screens.AskAiScreen
import com.example.myflight.ui.screens.FlightsScreen
import com.example.myflight.ui.screens.HomeScreen
import com.example.myflight.ui.screens.MainMenuScreen
import com.example.myflight.ui.screens.TerminalMapScreen
import com.example.myflight.ui.theme.FlightColors
import com.example.myflight.ui.theme.GoogleSansFontFamily
import com.example.myflight.ui.theme.MyFlightTheme
import kotlinx.coroutines.delay

@Composable
fun MyFlightApp() {
    val context = LocalContext.current
    val isPreview = LocalInspectionMode.current

    var selectedAirportIcao by rememberSaveable { mutableStateOf("LZIB") }
    var appLang by remember { mutableStateOf(AppI18nStore.loadLang(context)) }
    val strings = remember(appLang) { AppI18nStore.stringsFor(appLang) }
    var availableHubs by remember { mutableStateOf(GatewayApiClient.defaultHubs) }
    var activeBundle by remember { mutableStateOf<BratislavaFeedBundle?>(null) }
    var isLoadingBoard by remember { mutableStateOf(true) }
    var serverError by remember { mutableStateOf<String?>(null) }
    var isServerConnected by remember { mutableStateOf(false) }
    var connectedServerUrl by remember {
        mutableStateOf(GatewayApiClient.effectiveServerDisplayUrl(context))
    }
    var serverRefreshNonce by remember { mutableIntStateOf(0) }

    var currentFlightId by rememberSaveable { mutableStateOf("") }
    var currentTab by rememberSaveable { mutableStateOf(BottomTab.HOME) }
    var savedFlightIds by rememberSaveable { mutableStateOf(emptySet<String>()) }

    var showAllFlightsSearch by rememberSaveable { mutableStateOf(true) }
    var flightsSearchQuery by rememberSaveable { mutableStateOf("") }
    var flightsSearchRedirectTrigger by rememberSaveable { mutableIntStateOf(0) }
    var trackerAirportMode by rememberSaveable { mutableStateOf(false) }
    var trackerAirportZone by rememberSaveable { mutableStateOf(AirportZoneType.GATE) }
    var mapInitialCategory by rememberSaveable { mutableStateOf(PoiCategory.ALL) }
    var aiBoundFlightId by rememberSaveable { mutableStateOf<String?>(null) }

    // Загрузка доступных аэропортов с удалённого сервера gateway23
    LaunchedEffect(serverRefreshNonce, isPreview) {
        if (!isPreview) {
            availableHubs = GatewayApiClient.fetchAirports(context)
        }
    }

    // Строго удалённый фетч рейсов выбранного аэропорта с сервера gateway23 (без локальных JSON)
    LaunchedEffect(selectedAirportIcao, serverRefreshNonce, isPreview) {
        if (!isPreview) {
            isLoadingBoard = true
            serverError = null
            val result = GatewayApiClient.fetchAirportBoard(context, selectedAirportIcao)
            isLoadingBoard = false
            if (result.bundle != null) {
                val bundle = result.bundle
                val prevFlightStillPresent = bundle.allFlights.any { it.id == currentFlightId }
                activeBundle = bundle
                isServerConnected = result.fromLiveServer
                connectedServerUrl = result.serverUrlUsed
                    ?: GatewayApiClient.effectiveServerDisplayUrl(context)
                if (!prevFlightStillPresent) {
                    currentFlightId = bundle.defaultHeroFlightId
                }
                val hasAnySavedInThisHub = bundle.allFlights.any { savedFlightIds.contains(it.id) }
                if (!hasAnySavedInThisHub) {
                    savedFlightIds = savedFlightIds + bundle.defaultSavedIds
                }
            } else {
                isServerConnected = false
                serverError = result.errorMessage
                    ?: "Сервер Gateway недоступен. Проверьте URL сервера."
            }
        }
    }

    var liveClockMillis by remember { mutableLongStateOf(System.currentTimeMillis()) }
    LaunchedEffect(Unit) {
        while (true) {
            delay(3_000L)
            liveClockMillis = System.currentTimeMillis()
        }
    }

    val loadedBundle = activeBundle
    val allFlights = remember(loadedBundle?.allFlights, liveClockMillis) {
        val base = loadedBundle?.allFlights.orEmpty()
        FlightGeoMath.refreshFlightsWithLiveClock(
            baseFlights = base,
            nowMillis = liveClockMillis
        )
    }

    val activeHubFlightIds = remember(allFlights) { allFlights.map { it.id }.toSet() }
    val activeHubSavedIds = remember(savedFlightIds, activeHubFlightIds) {
        savedFlightIds.intersect(activeHubFlightIds)
    }

    val currentFlight = remember(currentFlightId, allFlights) {
        allFlights.find { it.id == currentFlightId } ?: allFlights.firstOrNull()
    }
    val boundAiFlight = remember(aiBoundFlightId, allFlights) {
        aiBoundFlightId?.let { id -> allFlights.find { it.id == id } }
    }

    fun toggleBookmark(flightId: String) {
        savedFlightIds = if (savedFlightIds.contains(flightId)) {
            savedFlightIds - flightId
        } else {
            savedFlightIds + flightId
        }
    }

    fun applyRemoteServerUrl(nextUrl: String) {
        GatewayApiClient.setCustomBaseUrl(context, nextUrl)
        connectedServerUrl = GatewayApiClient.effectiveServerDisplayUrl(context)
        serverRefreshNonce++
    }

    fun setLanguage(nextLang: AppLang) {
        appLang = nextLang
        AppI18nStore.saveLang(context, nextLang)
    }

    CompositionLocalProvider(LocalAppStrings provides strings) {
    Scaffold(
        modifier = Modifier
            .fillMaxSize()
            .background(FlightColors.BgPhone),
        containerColor = FlightColors.BgPhone,
        contentWindowInsets = WindowInsets.safeDrawing
    ) { innerPadding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(innerPadding)
                .consumeWindowInsets(innerPadding)
                .background(FlightColors.BgPhone)
        ) {
            Spacer(modifier = Modifier.height(4.dp))

            Box(
                modifier = Modifier
                    .weight(1f)
                    .fillMaxSize()
            ) {
                when {
                    loadedBundle == null || currentFlight == null -> {
                        RemoteServerGateStateScreen(
                            isLoading = isLoadingBoard,
                            airportIcao = selectedAirportIcao,
                            serverUrl = GatewayApiClient.getCustomBaseUrl(context)
                                .ifEmpty { connectedServerUrl },
                            errorMessage = serverError,
                            onRetryWithUrl = { urlInput ->
                                applyRemoteServerUrl(urlInput)
                            }
                        )
                    }

                    else -> {
                        AnimatedContent(
                            targetState = currentTab,
                            transitionSpec = {
                                val forward = targetState.ordinal >= initialState.ordinal
                                val slideIn = slideInHorizontally(
                                    animationSpec = tween(290, easing = FastOutSlowInEasing),
                                    initialOffsetX = { fullWidth -> if (forward) fullWidth / 5 else -fullWidth / 5 }
                                ) + fadeIn(tween(240))
                                val slideOut = slideOutHorizontally(
                                    animationSpec = tween(240, easing = FastOutSlowInEasing),
                                    targetOffsetX = { fullWidth -> if (forward) -fullWidth / 7 else fullWidth / 7 }
                                ) + fadeOut(tween(180))
                                slideIn togetherWith slideOut
                            },
                            label = "tabScreenTransition"
                        ) { tab ->
                            when (tab) {
                                BottomTab.HOME -> {
                                    MainMenuScreen(
                                        upcomingFlight = currentFlight,
                                        allFlights = allFlights,
                                        savedFlightIds = activeHubSavedIds,
                                        airportMeta = loadedBundle.feed.airport,
                                        feedSummary = loadedBundle.feed.summary,
                                        selectedAirportIcao = selectedAirportIcao,
                                        availableHubs = availableHubs,
                                        isServerConnected = isServerConnected,
                                        serverUrlLabel = connectedServerUrl,
                                        currentLang = appLang,
                                        onSelectLanguage = ::setLanguage,
                                        onUpdateServerUrl = ::applyRemoteServerUrl,
                                        onSelectAirportHub = { nextIcao ->
                                            selectedAirportIcao = nextIcao
                                        },
                                        onOpenFlightTracker = { selectedId ->
                                            currentFlightId = selectedId
                                            showAllFlightsSearch = false
                                            trackerAirportMode = false
                                            trackerAirportZone = AirportZoneType.GATE
                                            currentTab = BottomTab.FLIGHTS
                                        },
                                        onOpenSecurityFastTrack = {
                                            mapInitialCategory = PoiCategory.NEEDS
                                            currentTab = BottomTab.MAP
                                        },
                                        onOpenAirportMap = {
                                            mapInitialCategory = PoiCategory.ALL
                                            currentTab = BottomTab.MAP
                                        },
                                        onOpenFoodAndLounge = {
                                            mapInitialCategory = PoiCategory.FOOD
                                            currentTab = BottomTab.MAP
                                        },
                                        onOpenAiAssistant = {
                                            aiBoundFlightId = null
                                            currentTab = BottomTab.AI
                                        },
                                        onOpenFlightChat = { flightId ->
                                            currentFlightId = flightId
                                            aiBoundFlightId = flightId
                                            currentTab = BottomTab.AI
                                        },
                                        onSearchAllFlights = { query ->
                                            flightsSearchQuery = query
                                            flightsSearchRedirectTrigger++
                                            showAllFlightsSearch = true
                                            currentTab = BottomTab.FLIGHTS
                                        },
                                        onToggleSaveFlight = ::toggleBookmark
                                    )
                                }

                                BottomTab.FLIGHTS -> {
                                    AnimatedContent(
                                        targetState = showAllFlightsSearch,
                                        transitionSpec = {
                                            fadeIn(tween(220)) togetherWith fadeOut(tween(160))
                                        },
                                        label = "flightsSubMode"
                                    ) { isSearchList ->
                                        if (isSearchList) {
                                            FlightsScreen(
                                                flights = allFlights,
                                                currentFlightId = currentFlight.id,
                                                savedFlightIds = activeHubSavedIds,
                                                feedSummary = loadedBundle.feed.summary,
                                                selectedAirportIcao = selectedAirportIcao,
                                                availableHubs = availableHubs,
                                                isServerConnected = isServerConnected,
                                                initialSearchQuery = flightsSearchQuery,
                                                searchRedirectTrigger = flightsSearchRedirectTrigger,
                                                onSelectAirportHub = { nextIcao ->
                                                    selectedAirportIcao = nextIcao
                                                },
                                                onRefreshFromServer = {
                                                    serverRefreshNonce++
                                                },
                                                onSelectFlightAndOpenHome = { selectedId ->
                                                    currentFlightId = selectedId
                                                    showAllFlightsSearch = false
                                                },
                                                onToggleSaveFlight = ::toggleBookmark
                                            )
                                        } else {
                                            HomeScreen(
                                                flight = currentFlight,
                                                allFlights = allFlights,
                                                airportIcao = selectedAirportIcao,
                                                isBookmarked = savedFlightIds.contains(currentFlight.id),
                                                onToggleBookmark = { toggleBookmark(currentFlight.id) },
                                                onSelectFlight = { selectedId ->
                                                    currentFlightId = selectedId
                                                },
                                                onBackToMainMenu = {
                                                    currentTab = BottomTab.HOME
                                                },
                                                onOpenAllFlights = {
                                                    showAllFlightsSearch = true
                                                },
                                                onOpenAiAssistant = {
                                                    aiBoundFlightId = currentFlight.id
                                                    currentTab = BottomTab.AI
                                                },
                                                initialAirportMode = trackerAirportMode,
                                                initialAirportZone = trackerAirportZone
                                            )
                                        }
                                    }
                                }

                                BottomTab.MAP -> {
                                    TerminalMapScreen(
                                        defaultGate = currentFlight.gate,
                                        initialCategory = mapInitialCategory
                                    )
                                }

                                BottomTab.AI -> {
                                    AskAiScreen(
                                        boundFlight = boundAiFlight,
                                        allFlights = allFlights,
                                        airportMeta = loadedBundle.feed.airport,
                                        feedSummary = loadedBundle.feed.summary,
                                        onDetachFlight = {
                                            aiBoundFlightId = null
                                        },
                                        onOpenMap = {
                                            mapInitialCategory = PoiCategory.NEEDS
                                            currentTab = BottomTab.MAP
                                        }
                                    )
                                }
                            }
                        }
                    }
                }
            }

            Spacer(modifier = Modifier.height(6.dp))

            BottomFlightNavBar(
                currentTab = currentTab,
                onSelectTab = { nextTab ->
                    // Tapping Flights tab always opens the flights list & search screen
                    if (nextTab == BottomTab.FLIGHTS) {
                        showAllFlightsSearch = true
                    }
                    if (nextTab == BottomTab.AI && currentTab != BottomTab.AI) {
                        aiBoundFlightId = null
                    }
                    if (nextTab != BottomTab.MAP) {
                        mapInitialCategory = PoiCategory.ALL
                    }
                    if (nextTab != BottomTab.FLIGHTS) {
                        trackerAirportMode = false
                    }
                    currentTab = nextTab
                },
                modifier = Modifier.padding(bottom = 8.dp)
            )
        }
    }
    }
}

@Composable
private fun RemoteServerGateStateScreen(
    isLoading: Boolean,
    airportIcao: String,
    serverUrl: String,
    errorMessage: String?,
    onRetryWithUrl: (String) -> Unit
) {
    val strings = LocalAppStrings.current
    var urlDraft by remember(serverUrl) { mutableStateOf(serverUrl) }

    Box(
        modifier = Modifier
            .fillMaxSize()
            .padding(horizontal = 22.dp),
        contentAlignment = Alignment.Center
    ) {
        if (isLoading) {
            Column(
                horizontalAlignment = Alignment.CenterHorizontally,
                verticalArrangement = Arrangement.spacedBy(14.dp)
            ) {
                CircularProgressIndicator(
                    color = FlightColors.BlueIos,
                    strokeWidth = 3.dp,
                    modifier = Modifier.size(38.dp)
                )
                Text(
                    text = strings.loadingBoardTitle(airportIcao),
                    color = Color.White,
                    fontSize = 15.sp,
                    fontWeight = FontWeight.SemiBold,
                    textAlign = TextAlign.Center
                )
                Text(
                    text = serverUrl,
                    color = Color(0xFF9CA3AF),
                    fontSize = 12.sp,
                    textAlign = TextAlign.Center
                )
            }
        } else {
            Column(
                modifier = Modifier
                    .fillMaxWidth()
                    .clip(RoundedCornerShape(22.dp))
                    .background(Color(0xFF181A20))
                    .border(1.dp, Color.White.copy(alpha = 0.14f), RoundedCornerShape(22.dp))
                    .padding(20.dp),
                horizontalAlignment = Alignment.CenterHorizontally,
                verticalArrangement = Arrangement.spacedBy(12.dp)
            ) {
                Text(
                    text = strings.serverUnavailableTitle,
                    color = Color.White,
                    fontSize = 16.sp,
                    fontWeight = FontWeight.Bold,
                    textAlign = TextAlign.Center
                )
                Text(
                    text = errorMessage.orEmpty(),
                    color = Color(0xFF9CA3AF),
                    fontSize = 12.5.sp,
                    textAlign = TextAlign.Center,
                    lineHeight = 18.sp
                )
                Box(
                    modifier = Modifier
                        .fillMaxWidth()
                        .clip(RoundedCornerShape(12.dp))
                        .background(Color.White.copy(alpha = 0.08f))
                        .padding(horizontal = 12.dp, vertical = 10.dp)
                ) {
                    BasicTextField(
                        value = urlDraft,
                        onValueChange = { urlDraft = it },
                        singleLine = true,
                        textStyle = TextStyle(
                            fontFamily = GoogleSansFontFamily,
                            color = Color.White,
                            fontSize = 13.sp,
                            fontWeight = FontWeight.Medium
                        ),
                        cursorBrush = SolidColor(FlightColors.BlueIos),
                        modifier = Modifier.fillMaxWidth()
                    )
                }
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .clip(RoundedCornerShape(12.dp))
                        .background(FlightColors.BlueIos)
                        .pressableScale(pressedScale = 0.96f) {
                            onRetryWithUrl(urlDraft.trim())
                        }
                        .padding(vertical = 11.dp),
                    horizontalArrangement = Arrangement.Center,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Text(
                        text = strings.connectToServerBtn,
                        color = Color.White,
                        fontSize = 13.5.sp,
                        fontWeight = FontWeight.SemiBold
                    )
                }
            }
        }
    }
}

@Preview(showBackground = true, backgroundColor = 0xFF000000, widthDp = 393, heightDp = 780)
@Composable
fun MyFlightTerminalMapPreview() {
    MyFlightTheme {
        TerminalMapScreen(
            defaultGate = "9"
        )
    }
}
