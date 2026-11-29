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
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalInspectionMode
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.example.myflight.data.AirportMetaDto
import com.example.myflight.data.FeedSummaryDto
import com.example.myflight.data.FlightGeoMath
import com.example.myflight.data.GatewayApiClient
import com.example.myflight.data.GeoPoint
import com.example.myflight.data.LlmProviderOption
import com.example.myflight.model.ChatMessage
import com.example.myflight.model.Flight
import com.example.myflight.model.FlightRepository
import com.example.myflight.ui.components.pressableScale
import com.example.myflight.ui.i18n.LocalAppStrings
import com.example.myflight.ui.theme.FlightColors
import com.example.myflight.ui.theme.GoogleSansFontFamily
import java.time.LocalTime
import java.time.format.DateTimeFormatter
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch

private val chatClockFormatter: DateTimeFormatter = DateTimeFormatter.ofPattern("HH:mm")

private fun nowTimeText(): String = runCatching {
    LocalTime.now().format(chatClockFormatter)
}.getOrDefault("14:30")

@Composable
fun AskAiScreen(
    boundFlight: Flight?,
    allFlights: List<Flight> = emptyList(),
    airportMeta: AirportMetaDto? = null,
    feedSummary: FeedSummaryDto? = null,
    onDetachFlight: () -> Unit = {},
    onOpenMap: () -> Unit = {},
    modifier: Modifier = Modifier
) {
    val context = LocalContext.current
    val isPreview = LocalInspectionMode.current
    val strings = LocalAppStrings.current
    val scope = rememberCoroutineScope()
    val listState = rememberLazyListState()
    var inputText by rememberSaveable { mutableStateOf("") }
    var isTyping by remember { mutableStateOf(false) }
    var showQuickSuggestions by remember { mutableStateOf(true) }
    var lastAnnouncedFlightId by rememberSaveable { mutableStateOf<String?>(boundFlight?.id) }

    var aiProviders by remember {
        mutableStateOf(
            listOf(
                LlmProviderOption("perun:deepseek-v4.1-flash", "PERUN • DeepSeek v4.1 Flash", "perun", "deepseek-v4.1-flash"),
                LlmProviderOption("perun:gpt-oss-120b", "PERUN • GPT-OSS 120B", "perun", "gpt-oss-120b"),
                LlmProviderOption("perun:glm-5.3-flash", "PERUN • GLM 5.3 Flash", "perun", "glm-5.3-flash"),
                LlmProviderOption("ollama:llama3.2", "Ollama Local • llama3.2", "ollama", "llama3.2")
            )
        )
    }
    var selectedAiProviderId by rememberSaveable { mutableStateOf("perun:deepseek-v4.1-flash") }

    LaunchedEffect(isPreview) {
        if (!isPreview) {
            val (active, fetched) = GatewayApiClient.fetchLlmProviders(context)
            if (fetched.isNotEmpty()) {
                aiProviders = fetched
                if (active.isNotBlank()) selectedAiProviderId = active
            }
        }
    }

    val messages = remember {
        mutableStateListOf(
            ChatMessage(
                id = 1L,
                text = if (boundFlight != null) {
                    strings.askAiGreetingFlight(
                        boundFlight.callsign,
                        boundFlight.code,
                        boundFlight.depTime,
                        boundFlight.gate,
                        boundFlight.delayText
                    )
                } else {
                    strings.askAiGreetingEmpty
                },
                isUser = false,
                timestamp = nowTimeText()
            )
        )
    }

    // Announce when user binds a specific flight via a flight card's chat button
    LaunchedEffect(boundFlight?.id) {
        val currentId = boundFlight?.id
        if (currentId != null && currentId != lastAnnouncedFlightId) {
            lastAnnouncedFlightId = currentId
            val tel = FlightGeoMath.computeTelemetry(
                origin = GeoPoint(boundFlight.originLat, boundFlight.originLon),
                dest = GeoPoint(boundFlight.destLat, boundFlight.destLon),
                progress = boundFlight.trackProgress,
                callsign = boundFlight.callsign
            )
            messages.add(
                ChatMessage(
                    id = System.currentTimeMillis(),
                    text = "К диалогу привязан рейс ${boundFlight.callsign} (${boundFlight.originCity} → ${boundFlight.destCity}).\n" +
                        "• Статус: ${boundFlight.statusText} • Выход Gate ${boundFlight.gate}\n" +
                        "• Вылет ${boundFlight.depTime} → Прилёт ${boundFlight.arrTime} (${tel.distanceKm} км, ~${FlightGeoMath.formatDurationRu(tel.durationMinutes)})\n\n" +
                        "Что подсказать по этому рейсу?",
                    isUser = false,
                    timestamp = nowTimeText()
                )
            )
            delay(50)
            listState.animateScrollToItem(messages.lastIndex)
        } else if (currentId == null) {
            lastAnnouncedFlightId = null
        }
    }

    fun sendUserMessage(rawText: String) {
        val clean = rawText.trim()
        if (clean.isEmpty() || isTyping) return

        val baseId = System.currentTimeMillis()
        messages.add(
            ChatMessage(
                id = baseId,
                text = clean,
                isUser = true,
                timestamp = nowTimeText()
            )
        )
        inputText = ""
        isTyping = true

        scope.launch {
            delay(40)
            listState.animateScrollToItem(messages.lastIndex)
            val remoteReply = GatewayApiClient.sendChatMessage(
                context = context,
                message = clean,
                flightId = boundFlight?.flightNo,
                aiProvider = selectedAiProviderId
            )
            val reply = if (!remoteReply.isNullOrBlank()) {
                ChatMessage(
                    id = baseId + 1L,
                    text = remoteReply,
                    isUser = false,
                    timestamp = nowTimeText()
                )
            } else {
                buildConversationalReply(
                    id = baseId + 1L,
                    query = clean,
                    boundFlight = boundFlight,
                    allFlights = allFlights,
                    airportMeta = airportMeta,
                    feedSummary = feedSummary
                )
            }
            isTyping = false
            messages.add(reply)
            delay(40)
            listState.animateScrollToItem(messages.lastIndex)
        }
    }

    Column(
        modifier = modifier
            .fillMaxSize()
            .background(FlightColors.BgPhone)
            .imePadding()
    ) {
        // 1. TOP CHAT HEADER (Shows bound flight pill ONLY when boundFlight != null)
        ChatTopBar(
            boundFlight = boundFlight,
            airportName = airportMeta?.icao ?: "LZIB",
            onDetachFlight = onDetachFlight,
            onClearChat = {
                messages.clear()
                messages.add(buildInitialGreeting(boundFlight, airportMeta, feedSummary))
            }
        )

        // 1.5 AI ENGINE SELECTOR (PERUN Hackathon API / Local Ollama)
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .horizontalScroll(rememberScrollState())
                .padding(horizontal = 16.dp, vertical = 7.dp),
            horizontalArrangement = Arrangement.spacedBy(7.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            aiProviders.forEach { provider ->
                val isSelected = provider.id == selectedAiProviderId
                Box(
                    modifier = Modifier
                        .clip(RoundedCornerShape(50))
                        .background(
                            if (isSelected) FlightColors.BlueIos.copy(alpha = 0.24f)
                            else Color(0xFF171920)
                        )
                        .border(
                            width = 1.dp,
                            color = if (isSelected) FlightColors.BlueIos else Color.White.copy(alpha = 0.1f),
                            shape = RoundedCornerShape(50)
                        )
                        .pressableScale(pressedScale = 0.94f) {
                            selectedAiProviderId = provider.id
                        }
                        .padding(horizontal = 11.dp, vertical = 5.dp)
                ) {
                    Text(
                        text = provider.label,
                        color = if (isSelected) Color(0xFF93C5FD) else Color(0xFFA1A1AA),
                        fontSize = 11.sp,
                        fontWeight = if (isSelected) FontWeight.Bold else FontWeight.Medium,
                        maxLines = 1
                    )
                }
            }
        }

        Box(
            modifier = Modifier
                .fillMaxWidth()
                .height(1.dp)
                .background(Color(0xFF1A1C23))
        )

        // 2. REAL SCROLLABLE CHAT HISTORY
        LazyColumn(
            state = listState,
            modifier = Modifier
                .weight(1f)
                .fillMaxWidth(),
            contentPadding = PaddingValues(horizontal = 16.dp, vertical = 14.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            item(key = "today_divider") {
                TodayChatDivider()
            }

            items(messages, key = { it.id }) { msg ->
                if (msg.isUser) {
                    UserChatBubble(
                        message = msg,
                        modifier = Modifier.animateItem(
                            fadeInSpec = tween(200),
                            placementSpec = spring(
                                dampingRatio = 0.82f,
                                stiffness = Spring.StiffnessMediumLow
                            )
                        )
                    )
                } else {
                    AssistantChatBubble(
                        message = msg,
                        onOpenTerminalMap = onOpenMap,
                        modifier = Modifier.animateItem(
                            fadeInSpec = tween(220),
                            placementSpec = spring(
                                dampingRatio = 0.82f,
                                stiffness = Spring.StiffnessMediumLow
                            )
                        )
                    )
                }
            }

            if (isTyping) {
                item(key = "assistant_typing") {
                    AssistantTypingBubble()
                }
            }
        }

        // 3. CONTEXTUAL QUICK CHIPS (Collapsible via "+" button)
        AnimatedVisibility(
            visible = showQuickSuggestions,
            enter = expandVertically(
                animationSpec = spring(dampingRatio = 0.82f, stiffness = Spring.StiffnessMediumLow)
            ) + fadeIn(tween(150)),
            exit = shrinkVertically(tween(140)) + fadeOut(tween(110))
        ) {
            QuickPromptRow(
                boundFlight = boundFlight,
                onSelectPrompt = { prompt -> sendUserMessage(prompt) },
                onOpenMap = onOpenMap
            )
        }

        // 4. CHAT MESSAGE INPUT BAR
        ChatInputBar(
            value = inputText,
            onValueChange = { inputText = it },
            isSuggestionsVisible = showQuickSuggestions,
            onToggleSuggestions = { showQuickSuggestions = !showQuickSuggestions },
            placeholder = if (boundFlight != null) {
                "Спросите про рейс ${boundFlight.callsign}…"
            } else {
                "Напишите сообщение ассистенту…"
            },
            onSend = { sendUserMessage(inputText) },
            modifier = Modifier
                .padding(horizontal = 14.dp)
                .padding(top = 6.dp, bottom = 6.dp)
        )
    }
}

@Composable
private fun ChatTopBar(
    boundFlight: Flight?,
    airportName: String,
    onDetachFlight: () -> Unit,
    onClearChat: () -> Unit
) {
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .padding(horizontal = 16.dp, vertical = 10.dp),
        horizontalArrangement = Arrangement.SpaceBetween,
        verticalAlignment = Alignment.CenterVertically
    ) {
        // Left: Avatar + Assistant Title + Status
        Row(
            modifier = Modifier.weight(1f),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(10.dp)
        ) {
            Box(
                modifier = Modifier
                    .size(38.dp)
                    .clip(CircleShape)
                    .background(
                        Brush.linearGradient(
                            colors = listOf(Color(0xFF1E293B), Color(0xFF0F172A))
                        )
                    )
                    .border(1.dp, FlightColors.BlueIos.copy(alpha = 0.45f), CircleShape),
                contentAlignment = Alignment.Center
            ) {
                AiFourPointStarIcon(
                    tint = Color(0xFF60A5FA),
                    modifier = Modifier.size(17.dp)
                )
            }

            Column(modifier = Modifier.weight(1f)) {
                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(6.dp)
                ) {
                    Text(
                        text = "AI Ассистент",
                        color = Color.White,
                        fontSize = 15.sp,
                        fontWeight = FontWeight.SemiBold,
                        maxLines = 1
                    )
                    Box(
                        modifier = Modifier
                            .size(7.dp)
                            .clip(CircleShape)
                            .background(FlightColors.MenuGreenLive)
                    )
                }
                val subtitle = if (boundFlight != null) {
                    "Привязан ${boundFlight.code} • Gate ${boundFlight.gate}"
                } else {
                    "Аэропорт Братислава ($airportName) • Общий чат"
                }
                Text(
                    text = subtitle,
                    color = Color(0xFF94A3B8),
                    fontSize = 11.5.sp,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis
                )
            }
        }

        // Right: Bound Flight Pill ONLY when boundFlight != null, otherwise subtle Clear button
        AnimatedContent(
            targetState = boundFlight,
            transitionSpec = {
                (slideInVertically { -it / 2 } + fadeIn(tween(180))) togetherWith
                    (slideOutVertically { -it / 2 } + fadeOut(tween(140)))
            },
            label = "boundFlightBadge"
        ) { flight ->
            if (flight != null) {
                Row(
                    modifier = Modifier
                        .height(42.dp)
                        .clip(RoundedCornerShape(50))
                        .background(
                            Brush.verticalGradient(
                                colors = listOf(
                                    Color(0xFFB5B5B8),
                                    Color(0xFF98989C)
                                )
                            )
                        )
                        .border(1.dp, Color.White.copy(alpha = 0.5f), RoundedCornerShape(50))
                        .padding(start = 13.dp, end = 8.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    Column(verticalArrangement = Arrangement.Center) {
                        Text(
                            text = "Race number",
                            color = Color(0xFF2B4ACB),
                            fontSize = 9.sp,
                            fontWeight = FontWeight.SemiBold,
                            lineHeight = 10.sp
                        )
                        Text(
                            text = flight.callsign.ifBlank { flight.flightNo },
                            color = Color(0xFF0932EB),
                            fontSize = 12.5.sp,
                            fontWeight = FontWeight.Bold,
                            lineHeight = 14.sp
                        )
                    }
                    Box(
                        modifier = Modifier
                            .size(22.dp)
                            .clip(CircleShape)
                            .background(Color.Black.copy(alpha = 0.16f))
                            .pressableScale(pressedScale = 0.88f, onClick = onDetachFlight),
                        contentAlignment = Alignment.Center
                    ) {
                        Text(
                            text = "✕",
                            color = Color(0xFF18181B),
                            fontSize = 10.5.sp,
                            fontWeight = FontWeight.Bold
                        )
                    }
                }
            } else {
                Box(
                    modifier = Modifier
                        .clip(RoundedCornerShape(50))
                        .background(Color(0xFF16181F))
                        .border(1.dp, Color(0xFF272A35), RoundedCornerShape(50))
                        .pressableScale(pressedScale = 0.93f, onClick = onClearChat)
                        .padding(horizontal = 11.dp, vertical = 6.dp),
                    contentAlignment = Alignment.Center
                ) {
                    Text(
                        text = "Новый чат",
                        color = Color(0xFFA1A1AA),
                        fontSize = 11.sp,
                        fontWeight = FontWeight.Medium
                    )
                }
            }
        }
    }
}

@Composable
private fun TodayChatDivider() {
    Column(
        modifier = Modifier
            .fillMaxWidth()
            .padding(vertical = 4.dp),
        horizontalAlignment = Alignment.CenterHorizontally
    ) {
        Text(
            text = "СЕГОДНЯ",
            color = Color(0xFF71717A),
            fontSize = 10.sp,
            fontWeight = FontWeight.SemiBold,
            letterSpacing = 0.8.sp
        )
        Box(
            modifier = Modifier
                .padding(top = 2.dp)
                .width(34.dp)
                .height(2.dp)
                .clip(RoundedCornerShape(2.dp))
                .background(FlightColors.BlueIos)
        )
    }
}

@Composable
private fun UserChatBubble(
    message: ChatMessage,
    modifier: Modifier = Modifier
) {
    Column(
        modifier = modifier.fillMaxWidth(),
        horizontalAlignment = Alignment.End
    ) {
        Box(
            modifier = Modifier
                .widthIn(min = 72.dp, max = 290.dp)
                .clip(
                    RoundedCornerShape(
                        topStart = 18.dp,
                        topEnd = 18.dp,
                        bottomStart = 18.dp,
                        bottomEnd = 4.dp
                    )
                )
                .background(FlightColors.MenuInnerPill)
                .padding(horizontal = 14.dp, vertical = 10.dp)
        ) {
            Text(
                text = message.text,
                color = Color(0xFF18181B),
                fontSize = 13.5.sp,
                fontWeight = FontWeight.Normal,
                lineHeight = 19.sp
            )
        }
        if (message.timestamp.isNotEmpty()) {
            Text(
                text = message.timestamp,
                color = Color(0xFF71717A),
                fontSize = 10.sp,
                modifier = Modifier.padding(top = 3.dp, end = 4.dp)
            )
        }
    }
}

@Composable
private fun AssistantChatBubble(
    message: ChatMessage,
    onOpenTerminalMap: () -> Unit,
    modifier: Modifier = Modifier
) {
    Row(
        modifier = modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.Start,
        verticalAlignment = Alignment.Top
    ) {
        Box(
            modifier = Modifier
                .padding(top = 2.dp)
                .size(28.dp)
                .clip(CircleShape)
                .background(Color(0xFF161922))
                .border(1.dp, Color(0xFF2A3040), CircleShape),
            contentAlignment = Alignment.Center
        ) {
            AiFourPointStarIcon(
                tint = Color(0xFF60A5FA),
                modifier = Modifier.size(13.dp)
            )
        }

        Spacer(modifier = Modifier.width(8.dp))

        Column(
            modifier = Modifier.widthIn(max = 298.dp),
            horizontalAlignment = Alignment.Start
        ) {
            Column(
                modifier = Modifier
                    .clip(
                        RoundedCornerShape(
                            topStart = 4.dp,
                            topEnd = 18.dp,
                            bottomStart = 18.dp,
                            bottomEnd = 18.dp
                        )
                    )
                    .background(Color(0xFF15171E))
                    .border(
                        width = 1.dp,
                        color = Color(0xFF262A36),
                        shape = RoundedCornerShape(
                            topStart = 4.dp,
                            topEnd = 18.dp,
                            bottomStart = 18.dp,
                            bottomEnd = 18.dp
                        )
                    )
                    .padding(horizontal = 14.dp, vertical = 11.dp),
                verticalArrangement = Arrangement.spacedBy(9.dp)
            ) {
                Text(
                    text = message.text,
                    color = Color(0xFFE4E4E7),
                    fontSize = 13.5.sp,
                    fontWeight = FontWeight.Normal,
                    lineHeight = 19.5.sp
                )

                if (message.showMapShortcut) {
                    Row(
                        modifier = Modifier
                            .clip(RoundedCornerShape(50))
                            .background(FlightColors.BlueIos.copy(alpha = 0.16f))
                            .border(
                                1.dp,
                                FlightColors.BlueIos.copy(alpha = 0.42f),
                                RoundedCornerShape(50)
                            )
                            .pressableScale(pressedScale = 0.96f, onClick = onOpenTerminalMap)
                            .padding(horizontal = 11.dp, vertical = 6.dp),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(5.dp)
                    ) {
                        Text(
                            text = "Открыть карту терминала →",
                            color = Color(0xFF93C5FD),
                            fontSize = 11.5.sp,
                            fontWeight = FontWeight.SemiBold
                        )
                    }
                }
            }

            if (message.timestamp.isNotEmpty()) {
                Text(
                    text = message.timestamp,
                    color = Color(0xFF71717A),
                    fontSize = 10.sp,
                    modifier = Modifier.padding(top = 3.dp, start = 4.dp)
                )
            }
        }
    }
}

@Composable
private fun QuickPromptRow(
    boundFlight: Flight?,
    onSelectPrompt: (String) -> Unit,
    onOpenMap: () -> Unit
) {
    val prompts = remember(boundFlight?.id) {
        if (boundFlight != null) {
            listOf(
                "Статус и гейт ${boundFlight.callsign}" to false,
                "Дистанция и время полёта" to false,
                "Где покурить или поесть?" to false,
                "Карта терминала" to true
            )
        } else {
            listOf(
                "Какие рейсы сейчас из Братиславы?" to false,
                "Сколько очередь на досмотр?" to false,
                "Где кафе и бизнес-зал в BTS?" to false,
                "Карта терминала" to true
            )
        }
    }

    Row(
        modifier = Modifier
            .fillMaxWidth()
            .horizontalScroll(rememberScrollState())
            .padding(horizontal = 14.dp, vertical = 4.dp),
        horizontalArrangement = Arrangement.spacedBy(8.dp),
        verticalAlignment = Alignment.CenterVertically
    ) {
        prompts.forEach { (label, isDirectMap) ->
            Box(
                modifier = Modifier
                    .height(34.dp)
                    .clip(RoundedCornerShape(50))
                    .background(Color(0xFF13151B))
                    .border(1.dp, Color(0xFF282C38), RoundedCornerShape(50))
                    .pressableScale(pressedScale = 0.95f) {
                        if (isDirectMap) onOpenMap() else onSelectPrompt(label)
                    }
                    .padding(horizontal = 13.dp),
                contentAlignment = Alignment.Center
            ) {
                Text(
                    text = label,
                    color = Color(0xFFD4D4D8),
                    fontSize = 11.5.sp,
                    fontWeight = FontWeight.Medium,
                    maxLines = 1
                )
            }
        }
    }
}

@Composable
private fun ChatInputBar(
    value: String,
    onValueChange: (String) -> Unit,
    isSuggestionsVisible: Boolean,
    onToggleSuggestions: () -> Unit,
    placeholder: String,
    onSend: () -> Unit,
    modifier: Modifier = Modifier
) {
    val canSend = value.isNotBlank()
    val sendBg by animateColorAsState(
        targetValue = if (canSend) FlightColors.BlueIos else Color(0xFF24262B),
        animationSpec = tween(180),
        label = "sendBtnBg"
    )
    val plusRotation by animateFloatAsState(
        targetValue = if (isSuggestionsVisible) 45f else 0f,
        animationSpec = spring(dampingRatio = 0.72f, stiffness = Spring.StiffnessMedium),
        label = "plusRot"
    )

    Row(
        modifier = modifier
            .fillMaxWidth()
            .height(50.dp)
            .clip(RoundedCornerShape(22.dp))
            .background(FlightColors.MenuSurface)
            .padding(start = 12.dp, end = 8.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(10.dp)
    ) {
        Box(
            modifier = Modifier
                .size(28.dp)
                .clip(CircleShape)
                .background(Color.Black.copy(alpha = 0.08f))
                .pressableScale(pressedScale = 0.9f, onClick = onToggleSuggestions),
            contentAlignment = Alignment.Center
        ) {
            PlusCrossIcon(
                tint = Color(0xFF1F1F23),
                modifier = Modifier
                    .size(15.dp)
                    .graphicsLayer { rotationZ = plusRotation }
            )
        }

        Box(
            modifier = Modifier.weight(1f),
            contentAlignment = Alignment.CenterStart
        ) {
            if (value.isEmpty()) {
                Text(
                    text = placeholder,
                    color = Color(0xFF454549),
                    fontSize = 13.5.sp,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis
                )
            }
            BasicTextField(
                value = value,
                onValueChange = onValueChange,
                singleLine = true,
                textStyle = TextStyle(
                    fontFamily = GoogleSansFontFamily,
                    color = FlightColors.MenuTextPrimary,
                    fontSize = 14.sp,
                    fontWeight = FontWeight.Medium
                ),
                cursorBrush = SolidColor(FlightColors.BlueIos),
                keyboardOptions = KeyboardOptions(imeAction = ImeAction.Send),
                keyboardActions = KeyboardActions(
                    onSend = { if (canSend) onSend() }
                ),
                modifier = Modifier.fillMaxWidth()
            )
        }

        Box(
            modifier = Modifier
                .size(34.dp)
                .clip(CircleShape)
                .background(sendBg)
                .pressableScale(
                    pressedScale = if (canSend) 0.9f else 1f,
                    onClick = { if (canSend) onSend() }
                ),
            contentAlignment = Alignment.Center
        ) {
            SendUpArrowIcon(
                tint = if (canSend) Color.White else Color(0xFF8E8E95),
                modifier = Modifier.size(15.dp)
            )
        }
    }
}

@Composable
private fun AssistantTypingBubble() {
    val infiniteTransition = rememberInfiniteTransition(label = "assistantTyping")
    Row(
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(8.dp)
    ) {
        Box(
            modifier = Modifier
                .size(28.dp)
                .clip(CircleShape)
                .background(Color(0xFF161922))
                .border(1.dp, Color(0xFF2A3040), CircleShape),
            contentAlignment = Alignment.Center
        ) {
            AiFourPointStarIcon(
                tint = Color(0xFF60A5FA),
                modifier = Modifier.size(13.dp)
            )
        }
        Row(
            modifier = Modifier
                .clip(RoundedCornerShape(16.dp))
                .background(Color(0xFF15171E))
                .border(1.dp, Color(0xFF262A36), RoundedCornerShape(16.dp))
                .padding(horizontal = 13.dp, vertical = 10.dp),
            horizontalArrangement = Arrangement.spacedBy(5.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            repeat(3) { idx ->
                val offsetY by infiniteTransition.animateFloat(
                    initialValue = 2f,
                    targetValue = -3.5f,
                    animationSpec = infiniteRepeatable(
                        animation = tween(380, delayMillis = idx * 110, easing = FastOutSlowInEasing),
                        repeatMode = RepeatMode.Reverse
                    ),
                    label = "dot_$idx"
                )
                Box(
                    modifier = Modifier
                        .size(5.5.dp)
                        .offset(y = offsetY.dp)
                        .clip(CircleShape)
                        .background(Color(0xFF94A3B8))
                )
            }
        }
    }
}

@Composable
private fun AiFourPointStarIcon(
    tint: Color,
    modifier: Modifier = Modifier
) {
    Canvas(modifier = modifier) {
        val w = size.width
        val h = size.height
        val cx = w / 2f
        val cy = h / 2f
        val star = Path().apply {
            moveTo(cx, h * 0.04f)
            quadraticTo(cx, cy, w * 0.96f, cy)
            quadraticTo(cx, cy, cx, h * 0.96f)
            quadraticTo(cx, cy, w * 0.04f, cy)
            quadraticTo(cx, cy, cx, h * 0.04f)
            close()
        }
        drawPath(path = star, color = tint)
    }
}

@Composable
private fun PlusCrossIcon(
    tint: Color,
    modifier: Modifier = Modifier
) {
    Canvas(modifier = modifier) {
        val w = size.width
        val h = size.height
        val stroke = w * 0.115f
        drawLine(
            color = tint,
            start = Offset(w * 0.5f, h * 0.15f),
            end = Offset(w * 0.5f, h * 0.85f),
            strokeWidth = stroke,
            cap = StrokeCap.Round
        )
        drawLine(
            color = tint,
            start = Offset(w * 0.15f, h * 0.5f),
            end = Offset(w * 0.85f, h * 0.5f),
            strokeWidth = stroke,
            cap = StrokeCap.Round
        )
    }
}

@Composable
private fun SendUpArrowIcon(
    tint: Color,
    modifier: Modifier = Modifier
) {
    Canvas(modifier = modifier) {
        val w = size.width
        val h = size.height
        val stroke = w * 0.13f
        drawLine(
            color = tint,
            start = Offset(w * 0.5f, h * 0.82f),
            end = Offset(w * 0.5f, h * 0.20f),
            strokeWidth = stroke,
            cap = StrokeCap.Round
        )
        val head = Path().apply {
            moveTo(w * 0.23f, h * 0.46f)
            lineTo(w * 0.5f, h * 0.18f)
            lineTo(w * 0.77f, h * 0.46f)
        }
        drawPath(
            path = head,
            color = tint,
            style = Stroke(width = stroke, cap = StrokeCap.Round, join = StrokeJoin.Round)
        )
    }
}

private fun buildInitialGreeting(
    boundFlight: Flight?,
    airportMeta: AirportMetaDto?,
    feedSummary: FeedSummaryDto?
): ChatMessage {
    val hubName = airportMeta?.name ?: "M. R. Štefánik Airport (Bratislava)"
    val depCount = feedSummary?.departuresCount ?: 45
    val arrCount = feedSummary?.arrivalsCount ?: 53

    return if (boundFlight != null) {
        val tel = FlightGeoMath.computeTelemetry(
            origin = GeoPoint(boundFlight.originLat, boundFlight.originLon),
            dest = GeoPoint(boundFlight.destLat, boundFlight.destLon),
            progress = boundFlight.trackProgress,
            callsign = boundFlight.callsign
        )
        ChatMessage(
            id = 1L,
            text = "Привет! Чат открыт по вашему рейсу ${boundFlight.callsign} (${boundFlight.originCity} → ${boundFlight.destCity}).\n\n" +
                "• Перевозчик: ${boundFlight.provider} (${tel.aircraftModel})\n" +
                "• Вылет: ${boundFlight.depTime} • Посадка с ${boundFlight.boardingTime} у Gate ${boundFlight.gate}\n" +
                "• Маршрут: ${tel.distanceKm} км (~${FlightGeoMath.formatDurationRu(tel.durationMinutes)}) • Статус: ${boundFlight.statusText}\n\n" +
                "Спрашивайте про гейт, досмотр, багаж, время в пути или навигацию по терминалу!",
            isUser = false,
            timestamp = nowTimeText()
        )
    } else {
        ChatMessage(
            id = 1L,
            text = "Привет! Я AI-помощник аэропорта $hubName (LZIB / BTS).\n\n" +
                "Сегодня в базе OpenSky $depCount вылетов и $arrCount прилётов. Могу подсказать расписание рейсов, очереди на контроль, где перекусить или найти нужную зону в терминале.\n\n" +
                "Чтобы привязать конкретный рейс к чату, просто нажмите иконку чата на карточке полёта.",
            isUser = false,
            timestamp = nowTimeText()
        )
    }
}

private fun buildConversationalReply(
    id: Long,
    query: String,
    boundFlight: Flight?,
    allFlights: List<Flight>,
    airportMeta: AirportMetaDto?,
    feedSummary: FeedSummaryDto?
): ChatMessage {
    val q = query.lowercase()
    val timeStr = nowTimeText()
    val depCount = feedSummary?.departuresCount ?: 45
    val arrCount = feedSummary?.arrivalsCount ?: 53

    // Try matching a mentioned flight from allFlights if user typed a callsign or city
    val mentionedFlight = allFlights.firstOrNull { f ->
        val cs = f.callsign.lowercase()
        val destIata = f.destShortCode.lowercase()
        val origIata = f.originShortCode.lowercase()
        (cs.length >= 4 && q.contains(cs)) ||
            (destIata != "bts" && destIata.length == 3 && Regex("\\b$destIata\\b").containsMatchIn(q)) ||
            (origIata != "bts" && origIata.length == 3 && Regex("\\b$origIata\\b").containsMatchIn(q))
    }
    val targetFlight = mentionedFlight ?: boundFlight

    return when {
        q.contains("vienna") || q.contains("loww") || q.contains("вена") ||
            q.contains("prague") || q.contains("lkpr") || q.contains("прага") ||
            q.contains("другие аэропорт") -> {
            ChatMessage(
                id = id,
                text = "Сейчас в приложении активен только аэропорт Братислава — ${airportMeta?.name ?: "M. R. Štefánik Airport"} (LZIB / BTS). " +
                    "Другие хабы (Вена LOWW, Прага LKPR, Лондон EGSS) пока подключены только как пункты назначения для маршрутов из Братиславы.",
                isUser = false,
                timestamp = timeStr
            )
        }

        q.contains("кур") || q.contains("smok") || q.contains("сигар") || q.contains("айкос") -> {
            val gateHint = targetFlight?.let { " (ближайшая к вашему Gate ${it.gate} — в 2 минутах ходьбы)" } ?: ""
            ChatMessage(
                id = id,
                text = "В терминале Братиславы (BTS) курение разрешено в двух местах после прохождения досмотра$gateHint:\n" +
                    "1. Вентилируемая курительная кабина напротив кафе Sky Bistro в чистой зоне.\n" +
                    "2. Открытая терраса сектора B (работает круглосуточно).",
                isUser = false,
                timestamp = timeStr,
                showMapShortcut = true
            )
        }

        q.contains("еда") || q.contains("поесть") || q.contains("кофе") || q.contains("кафе") ||
            q.contains("food") || q.contains("coffee") || q.contains("lounge") || q.contains("зал") -> {
            val gateInfo = targetFlight?.let { "рядом с Gate ${it.gate} " } ?: "в чистой зоне терминала A "
            ChatMessage(
                id = id,
                text = "Вот лучшие места ${gateInfo}в аэропорту Братиславы:\n" +
                    "• Sky Bistro & Coffee — фильтр-кофе, сэндвичи и розетки у каждого столика.\n" +
                    "• Mastercard Caproni Lounge — тихий бизнес-зал с горячими закусками, Wi-Fi и видом на перрон.\n" +
                    "• Duty Free Market — вода и снеки в дорогу прямо перед гейтами.",
                isUser = false,
                timestamp = timeStr,
                showMapShortcut = true
            )
        }

        q.contains("досмотр") || q.contains("очеред") || q.contains("security") || q.contains("fast track") || q.contains("контрол") -> {
            val secText = if (targetFlight != null) {
                "Для рейса ${targetFlight.callsign} рекомендуем проходить через сектор досмотра ${targetFlight.secZone}: сейчас ожидание около ${targetFlight.secWait}. " +
                    "С услугой Fast Track проход займёт 2–3 минуты, далее ещё ~4 минуты пешком до Gate ${targetFlight.gate}."
            } else {
                "Сейчас средняя очередь на предполетный досмотр в терминале Братиславы (LZIB) составляет 6–8 минут в основном коридоре и до 3 минут через линию Fast Track."
            }
            ChatMessage(
                id = id,
                text = secText,
                isUser = false,
                timestamp = timeStr,
                showMapShortcut = true
            )
        }

        q.contains("дистанц") || q.contains("расстоян") || q.contains("сколько лет") ||
            q.contains("время пол") || q.contains("маршрут") || q.contains("самолет") ||
            q.contains("самолёт") || q.contains("высота") || q.contains("скорост") || q.contains("distance") -> {
            if (targetFlight != null) {
                val tel = FlightGeoMath.computeTelemetry(
                    origin = GeoPoint(targetFlight.originLat, targetFlight.originLon),
                    dest = GeoPoint(targetFlight.destLat, targetFlight.destLon),
                    progress = targetFlight.trackProgress,
                    callsign = targetFlight.callsign
                )
                ChatMessage(
                    id = id,
                    text = "Расчёт по ортодромии (Great Circle) для рейса ${targetFlight.callsign} (${targetFlight.originCity} → ${targetFlight.destCity}):\n" +
                        "• Расстояние: ${tel.distanceKm} км\n" +
                        "• Расчётное время в пути: ~${FlightGeoMath.formatDurationRu(tel.durationMinutes)}\n" +
                        "• Борт: ${tel.aircraftModel} (крейсерская ${tel.cruiseSpeedKmh} км/ч, эшелон ${tel.cruiseAltitudeM} м)\n" +
                        "• Текущая фаза: ${tel.phaseRu} (курс ${tel.bearingDeg}°)",
                    isUser = false,
                    timestamp = timeStr
                )
            } else {
                ChatMessage(
                    id = id,
                    text = "Чтобы рассчитать точную дистанцию по ортодромии, время в пути и эшелон, нажмите кнопку чата на карточке нужного рейса или напишите его позывной (например, WZZ633 или RYR1622).",
                    isUser = false,
                    timestamp = timeStr
                )
            }
        }

        q.contains("статус") || q.contains("гейт") || q.contains("gate") ||
            q.contains("вылет") || q.contains("рейс") || q.contains("посадк") || q.contains("flight") -> {
            if (targetFlight != null) {
                val tel = FlightGeoMath.computeTelemetry(
                    origin = GeoPoint(targetFlight.originLat, targetFlight.originLon),
                    dest = GeoPoint(targetFlight.destLat, targetFlight.destLon),
                    progress = targetFlight.trackProgress,
                    callsign = targetFlight.callsign
                )
                val icaoTag = if (targetFlight.icao24.isNotBlank()) " • ICAO24 ${targetFlight.icao24}" else ""
                ChatMessage(
                    id = id,
                    text = "Данные по рейсу ${targetFlight.callsign} (${targetFlight.provider}$icaoTag):\n" +
                        "• Направление: ${targetFlight.originCity} → ${targetFlight.destCity}\n" +
                        "• Статус: ${targetFlight.statusText} • Терминал ${targetFlight.terminal}, Gate ${targetFlight.gate}\n" +
                        "• Посадка: ${targetFlight.boardingTime} • Вылет: ${targetFlight.depTime} • Прибытие: ${targetFlight.arrTime}\n" +
                        "• Дистанция: ${tel.distanceKm} км (~${FlightGeoMath.formatDurationRu(tel.durationMinutes)})",
                    isUser = false,
                    timestamp = timeStr,
                    showMapShortcut = true
                )
            } else {
                val sampleList = allFlights.take(5).joinToString("\n") { f ->
                    "• ${f.callsign} (${f.code}) — ${f.depTime}, Gate ${f.gate}, ${f.statusText}"
                }
                ChatMessage(
                    id = id,
                    text = "В суточной сводке Братиславы (LZIB) $depCount вылетов и $arrCount прилётов. Ближайшие рейсы:\n$sampleList\n\n" +
                        "Откройте карточку нужного рейса и нажмите кнопку чата сверху, чтобы привязать его к диалогу.",
                    isUser = false,
                    timestamp = timeStr
                )
            }
        }

        q.contains("багаж") || q.contains("ручн") || q.contains("baggage") || q.contains("luggage") -> {
            val airlineInfo = targetFlight?.let {
                "Для вашего перевозчика ${it.provider} (${it.callsign}): бесплатная малая ручная кладь 40×20×25 см под сиденье, крупная ручная кладь до 10 кг — по тарифу Priority."
            } ?: "Для большинства рейсов из Братиславы (Ryanair / Wizz Air) в базовый тариф входит ручная кладь 40×20×25 см (или 40×30×20 см у Wizz Air). Стойки сдачи багажа расположены на 1-м этаже зала вылета."
            ChatMessage(
                id = id,
                text = airlineInfo,
                isUser = false,
                timestamp = timeStr
            )
        }

        else -> {
            if (targetFlight != null) {
                ChatMessage(
                    id = id,
                    text = "Принял вопрос! По вашему рейсу ${targetFlight.callsign} (${targetFlight.code}): статус «${targetFlight.statusText}», вылет в ${targetFlight.depTime}, посадка через Gate ${targetFlight.gate} (досмотр в секторе ${targetFlight.secZone} ~${targetFlight.secWait}).\n\n" +
                        "Уточните, если нужно проверить время полёта, правила багажа или показать путь на карте терминала.",
                    isUser = false,
                    timestamp = timeStr,
                    showMapShortcut = true
                )
            } else {
                ChatMessage(
                    id = id,
                    text = "Я на связи в чате по аэропорту Братислава (LZIB / BTS)! Могу проверить рейсы по позывному (например, WZZ633, RYR35JF), подсказать время ожидания на досмотре, кафе, курительные комнаты или бизнес-зал.",
                    isUser = false,
                    timestamp = timeStr
                )
            }
        }
    }
}
