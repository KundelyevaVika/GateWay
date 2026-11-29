(() => {
  const FLIGHTS = [
    {
      id: 'TKO-ARK',
      code: 'TKO-ARK',
      flightNo: 'JL 509',
      provider: 'Japan Air',
      originCity: 'Tokyo (TKO)',
      destCity: 'Arkhangelsk (ARK)',
      midCity: 'Novosibirsk',
      coastCity: 'Perm',
      depTime: '19:00',
      boardingTime: '18:20',
      arrTime: '22:15',
      tzLabel: 'ARK(-6)',
      gate: '3',
      delayText: 'On time',
      isDelayed: false,
      terminal: 'T2',
      secWait: '5m',
      secZone: 'A',
      statusText: 'In Flight',
      statusColorClass: 'status-blue',
      trackState: 'plane',
      trackProgress: 0.76,
      routeCoords: { x1: 30, y1: 172, x2: 298, y2: 52 }
    },
    {
      id: 'ATH-VIE',
      code: 'ATH-VIE',
      flightNo: 'OS 802',
      provider: 'Austrian',
      originCity: 'Athens (ATH)',
      destCity: 'Vienna (VIE)',
      midCity: 'Belgrade',
      coastCity: 'Graz',
      depTime: '18:35',
      boardingTime: '17:55',
      arrTime: '19:55',
      tzLabel: 'VIE(-1)',
      gate: '4',
      delayText: 'On time',
      isDelayed: false,
      terminal: 'T1',
      secWait: '4m',
      secZone: 'A',
      statusText: 'On Time',
      statusColorClass: 'status-blue',
      trackState: 'start',
      trackProgress: 0.045,
      routeCoords: { x1: 34, y1: 174, x2: 278, y2: 68 }
    },
    {
      id: 'ATH-FCO',
      code: 'ATH-FCO',
      flightNo: 'AZ 719',
      provider: 'ITA Air',
      originCity: 'Athens (ATH)',
      destCity: 'Rome (FCO)',
      midCity: 'Bari',
      coastCity: 'Naples',
      depTime: '18:35',
      boardingTime: '17:55',
      arrTime: '19:45',
      tzLabel: 'FCO(-1)',
      gate: '12',
      delayText: '3 min',
      isDelayed: true,
      terminal: 'T2',
      secWait: '8m',
      secZone: 'C',
      statusText: 'Onboarding',
      statusColorClass: 'status-green',
      trackState: 'start',
      trackProgress: 0.045,
      routeCoords: { x1: 48, y1: 178, x2: 266, y2: 92 }
    },
    {
      id: 'BTS-STN',
      code: 'BTS-STN',
      flightNo: 'FR 2314',
      provider: 'RyanAir',
      originCity: 'Bratislava (BTS)',
      destCity: 'London (STN)',
      midCity: 'Prague',
      coastCity: 'Brussels',
      depTime: '18:35',
      boardingTime: '17:50',
      arrTime: '19:50',
      tzLabel: 'STN(-1)',
      gate: '6',
      delayText: 'On time',
      isDelayed: false,
      terminal: 'T1',
      secWait: '7m',
      secZone: 'B',
      statusText: 'In Flight',
      statusColorClass: 'status-blue',
      trackState: 'plane',
      trackProgress: 0.54,
      routeCoords: { x1: 40, y1: 164, x2: 288, y2: 62 }
    },
    {
      id: 'VIE-ZRH',
      code: 'VIE-ZRH',
      flightNo: 'LX 1579',
      provider: 'SWISS',
      originCity: 'Vienna (VIE)',
      destCity: 'Zurich (ZRH)',
      midCity: 'Salzburg',
      coastCity: 'Innsbruck',
      depTime: '18:35',
      boardingTime: '18:00',
      arrTime: '19:55',
      tzLabel: 'ZRH(0)',
      gate: '11',
      delayText: 'On time',
      isDelayed: false,
      terminal: 'T1',
      secWait: '3m',
      secZone: 'A',
      statusText: 'Arrived',
      statusColorClass: 'status-green',
      trackState: 'end',
      trackProgress: 0.96,
      routeCoords: { x1: 36, y1: 170, x2: 284, y2: 74 }
    },
    {
      id: 'ATH-BTS',
      code: 'ATH-BTS',
      flightNo: 'FR 4182',
      provider: 'RyanAir',
      originCity: 'Athens (ATH)',
      destCity: 'Bratislava (BTS)',
      midCity: 'Budapest',
      coastCity: 'Vienna',
      depTime: '19:39',
      boardingTime: '18:55',
      arrTime: '20:49',
      tzLabel: 'BTS(-1)',
      gate: '9',
      delayText: '5 min',
      isDelayed: true,
      terminal: 'A2',
      secWait: '6m',
      secZone: 'B',
      statusText: 'Onboarding',
      statusColorClass: 'status-green',
      trackState: 'start',
      trackProgress: 0.045,
      routeCoords: { x1: 28, y1: 168, x2: 296, y2: 56 }
    },
    {
      id: 'ATH-CDG',
      code: 'ATH-CDG',
      flightNo: 'AF 1533',
      provider: 'AirFrance',
      originCity: 'Athens (ATH)',
      destCity: 'Paris (CDG)',
      midCity: 'Milan',
      coastCity: 'Zurich',
      depTime: '21:10',
      boardingTime: '20:25',
      arrTime: '23:35',
      tzLabel: 'CDG(-1)',
      gate: '7',
      delayText: '15 min',
      isDelayed: true,
      terminal: 'T1',
      secWait: '11m',
      secZone: 'B',
      statusText: 'Delayed',
      statusColorClass: 'status-orange',
      trackState: 'start',
      trackProgress: 0.045,
      routeCoords: { x1: 30, y1: 180, x2: 304, y2: 44 }
    },
    {
      id: 'FCO-MAD',
      code: 'FCO-MAD',
      flightNo: 'IB 3231',
      provider: 'Iberia',
      originCity: 'Rome (FCO)',
      destCity: 'Madrid (MAD)',
      midCity: 'Barcelona',
      coastCity: 'Valencia',
      depTime: '20:05',
      boardingTime: '19:25',
      arrTime: '22:30',
      tzLabel: 'MAD(0)',
      gate: '14',
      delayText: 'On time',
      isDelayed: false,
      terminal: 'T2',
      secWait: '6m',
      secZone: 'C',
      statusText: 'On Time',
      statusColorClass: 'status-blue',
      trackState: 'start',
      trackProgress: 0.045,
      routeCoords: { x1: 42, y1: 176, x2: 292, y2: 60 }
    },
    {
      id: 'LHR-ATH',
      code: 'LHR-ATH',
      flightNo: 'BA 632',
      provider: 'British Air',
      originCity: 'London (LHR)',
      destCity: 'Athens (ATH)',
      midCity: 'Munich',
      coastCity: 'Sofia',
      depTime: '19:45',
      boardingTime: '19:00',
      arrTime: '23:20',
      tzLabel: 'ATH(+2)',
      gate: '5',
      delayText: '2 min',
      isDelayed: true,
      terminal: 'T1',
      secWait: '5m',
      secZone: 'A',
      statusText: 'In Flight',
      statusColorClass: 'status-blue',
      trackState: 'plane',
      trackProgress: 0.36,
      routeCoords: { x1: 32, y1: 162, x2: 294, y2: 58 }
    }
  ];

  const AIRPORT_ZONES = {
    gate: {
      cameraTransform: 'translate(-22px, 12px) scale(1.16)',
      walkPath: 'M52,178 L72,154 L72,112 L239,112 L239,92',
      pinCoords: { x: 239, y: 70 },
      hudText: (f) => `Аэропорт • Gate ${f.gate} (${f.statusText}, 4 мин пешком)`
    },
    security: {
      cameraTransform: 'translate(28px, -18px) scale(1.18)',
      walkPath: 'M52,178 L72,154',
      pinCoords: { x: 72, y: 154 },
      hudText: (f) => `Досмотр • Zone ${f.secZone} (очередь ~${f.secWait})`
    },
    help: {
      cameraTransform: 'translate(2px, -18px) scale(1.15)',
      walkPath: 'M52,178 L72,154 L72,112 L158,112 L158,132',
      pinCoords: { x: 158, y: 154 },
      hudText: () => 'Стойка помощи #4 • 2 этаж (2 мин пешком)'
    },
    table: {
      cameraTransform: 'translate(26px, 14px) scale(1.12)',
      walkPath: 'M52,178 L72,154 L72,90',
      pinCoords: { x: 76, y: 70 },
      hudText: (f) => `Табло вылетов • ${f.code} (${f.depTime})`
    }
  };

  // State
  let currentFlightId = 'ATH-BTS';
  let isFlightDrawerOpen = false;
  let isMenuOpen = false;
  let mapMode = 'route';
  let currentMapTab = 'gate';
  let currentBottomNav = 'home';
  let savedFlights = new Set();
  let flightsFilter = 'all';
  let selectedAirportFilter = 'ALL';
  let activeTermCategory = 'all';
  let isTermTypeOpen = false;
  let islandTimer = null;
  let poiToastTimer = null;

  // DOM References
  const statusTimeEl = document.getElementById('status-time');
  const dynamicIsland = document.getElementById('dynamic-island');
  const islandText = document.getElementById('island-text');

  const views = {
    home: document.getElementById('view-home'),
    flights: document.getElementById('view-flights'),
    map: document.getElementById('view-map'),
    ai: document.getElementById('view-ai')
  };

  // Home Header & Slide-Out Drawer
  const drawerBackdrop = document.getElementById('drawer-backdrop');
  const backBtn = document.getElementById('back-btn');
  const flightSelectorBtn = document.getElementById('flight-selector-btn');
  const flightCodeEl = document.getElementById('flight-code');
  const flightChatBtn = document.getElementById('flight-chat-btn');
  const flightPopover = document.getElementById('flight-popover');
  const popoverFlightList = document.getElementById('popover-flight-list');
  const bookmarkBtn = document.getElementById('bookmark-btn');

  // Home Map Elements
  const mapCard = document.getElementById('map-card');
  const routeMapSvg = document.getElementById('route-map-svg');
  const flightLockBadge = document.getElementById('flight-lock-badge');
  const flightLockText = document.getElementById('flight-lock-text');
  const mapViewport = document.getElementById('map-viewport');
  const mapPinBtn = document.getElementById('map-pin-btn');
  const mapMenuBtn = document.getElementById('map-menu-btn');
  const segmentedMenu = document.getElementById('segmented-menu');
  const menuIndicator = document.getElementById('menu-indicator');
  const menuTabs = Array.from(document.querySelectorAll('.menu-tab'));

  const mapOriginLabel = document.getElementById('map-origin-label');
  const mapMidLabel = document.getElementById('map-mid-label');
  const mapCoastLabel = document.getElementById('map-coast-label');
  const mapDestLabel = document.getElementById('map-dest-label');
  const routeBgLine = document.getElementById('flight-route-bg');
  const routeLine = document.getElementById('flight-route-line');
  const destMarker = document.getElementById('dest-marker');
  const planeGroup = document.getElementById('plane-group');

  const airportCamera = document.getElementById('airport-camera');
  const airportZones = Array.from(document.querySelectorAll('.airport-zone'));
  const airportGateLabel = document.getElementById('airport-gate-label');
  const airportGateSub = document.getElementById('airport-gate-sub');
  const airportSecLabel = document.getElementById('airport-sec-label');
  const airportWalkBg = document.getElementById('airport-walk-bg');
  const airportWalkPath = document.getElementById('airport-walk-path');
  const airportTargetPin = document.getElementById('airport-target-pin');
  const airportHud = document.getElementById('airport-hud');
  const airportHudText = document.getElementById('airport-hud-text');

  const mapTableOverlay = document.getElementById('map-table-overlay');
  const mapTableClose = document.getElementById('map-table-close');
  const mapTableList = document.getElementById('map-table-list');

  // 4 Info Cards
  const depTimeEl = document.getElementById('dep-time');
  const depGateEl = document.getElementById('dep-gate');
  const depDelayEl = document.getElementById('dep-delay');
  const arrTimeEl = document.getElementById('arr-time');
  const arrTzEl = document.getElementById('arr-tz');
  const providerNameEl = document.getElementById('provider-name');
  const flightStatusTextEl = document.getElementById('flight-status-text');

  const cardDeparture = document.getElementById('card-departure');
  const cardArrival = document.getElementById('card-arrival');
  const cardProvider = document.getElementById('card-provider');
  const cardStatus = document.getElementById('card-status');

  // Flights Search View
  const allFlightsListEl = document.getElementById('all-flights-list');
  const flightsSearchInput = document.getElementById('flights-search-input');
  const flightsSearchClear = document.getElementById('flights-search-clear');
  const flightsAirportBtn = document.getElementById('flights-airport-btn');
  const flightsAirportLabel = document.getElementById('flights-airport-label');
  const flightsAirportDropdown = document.getElementById('flights-airport-dropdown');
  const flightsBookmarkFilterBtn = document.getElementById('flights-bookmark-filter-btn');

  // Terminal Map Explorer View (Tab 3)
  const termSearchInput = document.getElementById('term-search-input');
  const termDropdownBtn = document.getElementById('term-dropdown-btn');
  const termDropdownMenu = document.getElementById('term-dropdown-menu');
  const svgTerminalTitle = document.getElementById('svg-terminal-title');
  const termPois = Array.from(document.querySelectorAll('.term-poi'));
  const termGatesRow = document.getElementById('term-gates-row');
  const termPoiToast = document.getElementById('term-poi-toast');
  const termTypeBtn = document.getElementById('term-type-btn');
  const termTypeBtnText = document.getElementById('term-type-btn-text');
  const termTypeDropdown = document.getElementById('term-type-dropdown');
  const termCatBtns = Array.from(document.querySelectorAll('.term-cat-btn'));
  const legendItems = Array.from(document.querySelectorAll('.legend-item'));
  const legendGatesText = document.getElementById('legend-gates-text');

  // ASK AI View
  const aiFlightTag = document.getElementById('ai-flight-tag');
  const aiWelcomeCode = document.getElementById('ai-welcome-code');
  const aiChatBox = document.getElementById('ai-chat-box');
  const aiPromptChips = Array.from(document.querySelectorAll('.ai-prompt-chip'));

  // Bottom Navigation
  const bottomNavIndicator = document.getElementById('bottom-nav-indicator');
  const bottomNavItems = Array.from(document.querySelectorAll('.bottom-nav-item'));

  function getCurrentFlight() {
    return FLIGHTS.find((f) => f.id === currentFlightId) || FLIGHTS[0];
  }

  function updateClock() {
    const now = new Date();
    const hh = String(now.getHours()).padStart(2, '0');
    const mm = String(now.getMinutes()).padStart(2, '0');
    statusTimeEl.textContent = `${hh}:${mm}`;
  }

  function notifyIsland(message) {
    clearTimeout(islandTimer);
    islandText.textContent = message;
    dynamicIsland.classList.add('expanded');
    islandTimer = setTimeout(() => {
      dynamicIsland.classList.remove('expanded');
    }, 2200);
  }

  function syncMapMenuIndicator() {
    const activeBtn = menuTabs.find((btn) => btn.dataset.tab === currentMapTab);
    if (!activeBtn) return;
    menuIndicator.style.width = `${activeBtn.offsetWidth}px`;
    menuIndicator.style.transform = `translateX(${activeBtn.offsetLeft}px)`;
  }

  function syncBottomNavIndicator() {
    const activeItem = bottomNavItems.find((btn) => btn.dataset.nav === currentBottomNav);
    if (!activeItem) return;
    bottomNavIndicator.style.width = `${activeItem.offsetWidth}px`;
    bottomNavIndicator.style.transform = `translateX(${activeItem.offsetLeft}px)`;
  }

  function isFlightStarted(flight) {
    return flight.trackState === 'plane' || flight.trackState === 'end';
  }

  function positionPlane(progress = 0.045) {
    const flight = getCurrentFlight();
    const { x1, y1, x2, y2 } = flight.routeCoords;
    const x = x1 + (x2 - x1) * progress;
    const y = y1 + (y2 - y1) * progress;
    const angleDeg = (Math.atan2(y2 - y1, x2 - x1) * 180) / Math.PI;
    planeGroup.setAttribute('transform', `translate(${x.toFixed(1)}, ${y.toFixed(1)}) rotate(${angleDeg.toFixed(1)})`);

    // When flight has started, lock camera focus onto the airplane coordinates
    if (isFlightStarted(flight)) {
      const originPctX = Math.min(82, Math.max(18, (x / 356) * 100));
      const originPctY = Math.min(82, Math.max(18, (y / 257) * 100));
      routeMapSvg.style.transformOrigin = `${originPctX.toFixed(1)}% ${originPctY.toFixed(1)}%`;
    } else {
      routeMapSvg.style.transformOrigin = '82% 24%';
    }
  }

  // Smoothly Open Carousel Menu & Morph Map into Airport Terminal Map
  function morphToAirportMap(tabName, announce = true) {
    const flight = getCurrentFlight();
    if (isFlightStarted(flight)) {
      notifyIsland(`Рейс ${flight.code} уже начался • Карта на полёте`);
      return;
    }
    const zoneConfig = AIRPORT_ZONES[tabName] || AIRPORT_ZONES.gate;
    currentMapTab = tabName;
    isMenuOpen = true;
    mapMode = 'airport';

    segmentedMenu.classList.add('is-open');
    segmentedMenu.setAttribute('aria-hidden', 'false');
    mapMenuBtn.setAttribute('aria-expanded', 'true');

    menuTabs.forEach((btn) => {
      const isSelected = btn.dataset.tab === tabName;
      btn.classList.toggle('active', isSelected);
      btn.setAttribute('aria-selected', String(isSelected));
      btn.setAttribute('tabindex', isSelected ? '0' : '-1');
    });
    syncMapMenuIndicator();

    mapViewport.classList.remove('mode-route');
    mapViewport.classList.add('mode-airport');
    mapMenuBtn.classList.add('active-mode');
    mapPinBtn.classList.remove('active-mode');

    airportCamera.style.transform = zoneConfig.cameraTransform;

    airportZones.forEach((z) => {
      z.classList.toggle('active-zone', z.dataset.zone === tabName);
    });

    airportWalkBg.setAttribute('d', zoneConfig.walkPath);
    airportWalkPath.setAttribute('d', zoneConfig.walkPath);
    airportTargetPin.setAttribute('transform', `translate(${zoneConfig.pinCoords.x}, ${zoneConfig.pinCoords.y})`);

    airportHudText.textContent = zoneConfig.hudText(flight);
    airportHud.hidden = false;

    if (tabName === 'table') {
      renderMapTableOverlay();
      mapTableOverlay.hidden = false;
    } else {
      mapTableOverlay.hidden = true;
    }

    if (announce) {
      notifyIsland(zoneConfig.hudText(flight));
    }
  }

  // Collapse Carousel Menu back into ☰ & Smoothly Morph Back to Flight Route Map
  function morphToRouteMap(announce = true) {
    isMenuOpen = false;
    mapMode = 'route';

    segmentedMenu.classList.remove('is-open');
    segmentedMenu.setAttribute('aria-hidden', 'true');
    mapMenuBtn.setAttribute('aria-expanded', 'false');
    menuTabs.forEach((btn) => btn.setAttribute('tabindex', '-1'));

    mapViewport.classList.remove('mode-airport');
    mapViewport.classList.add('mode-route');
    mapMenuBtn.classList.remove('active-mode');
    mapPinBtn.classList.add('active-mode');
    airportHud.hidden = true;
    mapTableOverlay.hidden = true;

    setTimeout(() => {
      mapPinBtn.classList.remove('active-mode');
    }, 900);

    if (announce) {
      const flight = getCurrentFlight();
      notifyIsland(`Маршрут ${flight.originCity} → ${flight.destCity}`);
    }
  }

  function renderFlightData() {
    const flight = getCurrentFlight();

    flightCodeEl.textContent = flight.code;
    depTimeEl.textContent = flight.depTime;
    depGateEl.textContent = flight.gate;

    depDelayEl.textContent = flight.delayText;
    depDelayEl.classList.toggle('is-delayed', flight.isDelayed);
    depDelayEl.classList.toggle('is-ontime', !flight.isDelayed);

    arrTimeEl.textContent = flight.arrTime;
    arrTzEl.textContent = flight.tzLabel;
    providerNameEl.textContent = flight.provider;

    flightStatusTextEl.textContent = flight.statusText;
    flightStatusTextEl.className = `card-status-text ${flight.statusColorClass}`;

    mapOriginLabel.textContent = flight.originCity;
    mapMidLabel.textContent = flight.midCity;
    mapCoastLabel.textContent = flight.coastCity;
    mapDestLabel.textContent = flight.id.split('-')[1];

    const { x1, y1, x2, y2 } = flight.routeCoords;
    routeBgLine.setAttribute('x1', x1);
    routeBgLine.setAttribute('y1', y1);
    routeBgLine.setAttribute('x2', x2);
    routeBgLine.setAttribute('y2', y2);

    routeLine.setAttribute('x1', x1);
    routeLine.setAttribute('y1', y1);
    routeLine.setAttribute('x2', x2);
    routeLine.setAttribute('y2', y2);

    destMarker.setAttribute('transform', `translate(${x2}, ${y2})`);
    positionPlane(flight.trackProgress || 0.045);

    // If flight has already started: hide map buttons & lock map onto flight route
    const started = isFlightStarted(flight);
    if (started && (mapMode === 'airport' || isMenuOpen)) {
      morphToRouteMap(false);
    }
    mapCard.classList.toggle('flight-started', started);
    flightLockBadge.hidden = !started;
    if (started) {
      const pct = Math.round((flight.trackProgress || 0.5) * 100);
      flightLockText.textContent = flight.trackState === 'end'
        ? 'Рейс завершён • Карта полёта'
        : `В полёте (${pct}%) • Карта зафиксирована`;
    }

    airportGateLabel.textContent = `GATE ${flight.gate}`;
    airportGateSub.textContent = flight.statusText;
    airportSecLabel.textContent = `Zone ${flight.secZone} • ${flight.secWait}`;

    if (mapMode === 'airport') {
      const zoneConfig = AIRPORT_ZONES[currentMapTab] || AIRPORT_ZONES.gate;
      airportHudText.textContent = zoneConfig.hudText(flight);
    }

    const isSaved = savedFlights.has(flight.id);
    bookmarkBtn.classList.toggle('saved', isSaved);
    bookmarkBtn.setAttribute('aria-pressed', String(isSaved));

    aiFlightTag.textContent = flight.code;
    aiWelcomeCode.textContent = flight.code;

    renderPopoverList();
    renderMapTableOverlay();
    renderFlightsListView();
  }

  function renderTrackMarker(f) {
    if (f.trackState === 'plane') {
      const pct = Math.round((f.trackProgress || 0.5) * 100);
      return `
        <span class="drawer-track-plane" style="left:${pct}%">
          <svg viewBox="0 0 20 20" width="15" height="15" fill="currentColor" aria-hidden="true">
            <path d="M18.2 10L12.6 8.6L8.2 2.2H6.4L8.6 8.6L3.8 9L2 6.4H0.8L1.8 10L0.8 13.6H2L3.8 11L8.6 11.4L6.4 17.8H8.2L12.6 11.4L18.2 10Z"></path>
          </svg>
        </span>
      `;
    }
    if (f.trackState === 'end') {
      return '<span class="drawer-track-dot dot-end"></span>';
    }
    return '<span class="drawer-track-dot dot-start"></span>';
  }

  function renderPopoverList() {
    popoverFlightList.innerHTML = FLIGHTS.map((f) => {
      const isSelected = f.id === currentFlightId;
      return `
        <button class="flight-drawer-row ${isSelected ? 'current' : ''}" role="option" aria-selected="${isSelected}" data-flight-id="${f.id}" type="button">
          <span class="drawer-row-code">${f.code}</span>
          <span class="drawer-row-track" aria-hidden="true">
            <span class="drawer-track-line"></span>
            ${renderTrackMarker(f)}
          </span>
          <span class="drawer-row-time">${f.depTime}</span>
        </button>
      `;
    }).join('');
  }

  function renderMapTableOverlay() {
    mapTableList.innerHTML = FLIGHTS.slice(0, 5).map((f) => `
      <button class="map-table-row ${f.id === currentFlightId ? 'current' : ''}" data-flight-id="${f.id}" type="button">
        <strong>${f.code}</strong>
        <span>${f.depTime}</span>
        <span>G${f.gate}</span>
        <span style="color:#4ade80;text-align:right">${f.statusText}</span>
      </button>
    `).join('');
  }

  function renderFlightsListView() {
    const query = flightsSearchInput.value.trim().toLowerCase();
    flightsSearchClear.hidden = query.length === 0;

    const isSavedFilter = flightsFilter === 'saved';
    flightsBookmarkFilterBtn.classList.toggle('saved', isSavedFilter);
    flightsBookmarkFilterBtn.setAttribute('aria-pressed', String(isSavedFilter));

    let list = isSavedFilter
      ? FLIGHTS.filter((f) => savedFlights.has(f.id))
      : FLIGHTS;

    if (selectedAirportFilter !== 'ALL') {
      list = list.filter((f) => f.code.includes(selectedAirportFilter));
    }

    if (query) {
      list = list.filter((f) =>
        f.code.toLowerCase().includes(query) ||
        f.flightNo.toLowerCase().includes(query) ||
        f.provider.toLowerCase().includes(query) ||
        f.originCity.toLowerCase().includes(query) ||
        f.destCity.toLowerCase().includes(query)
      );
    }

    if (list.length === 0) {
      const emptyMsg = isSavedFilter && savedFlights.size === 0
        ? 'Сохранённых рейсов пока нет.<br/>Сохраните рейс кнопкой закладки на экране полёта.'
        : 'По выбранному фильтру рейсов не найдено.';
      allFlightsListEl.innerHTML = `
        <div style="padding:28px 14px;text-align:center;color:#8e8e93;font-size:13.5px;">
          ${emptyMsg}
        </div>
      `;
      return;
    }

    allFlightsListEl.innerHTML = list.map((f) => `
      <button class="flight-list-card ${f.id === currentFlightId ? 'selected' : ''}" data-flight-id="${f.id}" type="button">
        <div class="flight-card-main">
          <span class="flight-card-code">${f.code} ${savedFlights.has(f.id) ? '★' : ''}</span>
          <span class="flight-card-sub">${f.provider} (${f.flightNo}) • ${f.originCity} → ${f.destCity}</span>
        </div>
        <div class="flight-card-right">
          <div class="flight-card-time">${f.depTime}</div>
          <div class="flight-card-gate">Gate ${f.gate} • ${f.statusText}</div>
        </div>
      </button>
    `).join('');
  }

  function openFlightDrawer() {
    isFlightDrawerOpen = true;
    flightPopover.classList.add('is-open');
    drawerBackdrop.classList.add('visible');
    flightPopover.setAttribute('aria-hidden', 'false');
    flightSelectorBtn.setAttribute('aria-expanded', 'true');
  }

  function closeFlightDrawer() {
    isFlightDrawerOpen = false;
    flightPopover.classList.remove('is-open');
    drawerBackdrop.classList.remove('visible');
    flightPopover.setAttribute('aria-hidden', 'true');
    flightSelectorBtn.setAttribute('aria-expanded', 'false');
  }

  function openTermTypeDropdown() {
    isTermTypeOpen = true;
    termTypeDropdown.classList.add('is-open');
    termTypeDropdown.setAttribute('aria-hidden', 'false');
    termTypeBtn.setAttribute('aria-expanded', 'true');
  }

  function closeTermTypeDropdown() {
    isTermTypeOpen = false;
    termTypeDropdown.classList.remove('is-open');
    termTypeDropdown.setAttribute('aria-hidden', 'true');
    termTypeBtn.setAttribute('aria-expanded', 'false');
  }

  function switchBottomNav(targetNav) {
    if (!views[targetNav]) return;
    closeFlightDrawer();
    closeTermTypeDropdown();
    flightsAirportDropdown.hidden = true;
    termDropdownMenu.hidden = true;
    currentBottomNav = targetNav;

    bottomNavItems.forEach((btn) => {
      btn.classList.toggle('active', btn.dataset.nav === targetNav);
    });
    syncBottomNavIndicator();

    Object.entries(views).forEach(([key, section]) => {
      section.hidden = key !== targetNav;
    });

    if (targetNav === 'home') {
      requestAnimationFrame(syncMapMenuIndicator);
    } else if (targetNav === 'flights') {
      renderFlightsListView();
    }
  }

  function selectFlight(flightId, resetToRoute = true, closeImmediately = true) {
    currentFlightId = flightId;
    renderFlightData();
    if (resetToRoute) {
      morphToRouteMap(false);
    }
    if (closeImmediately) {
      closeFlightDrawer();
    }
    notifyIsland(`Рейс ${flightId} • ${getCurrentFlight().provider}`);
  }

  // ============================================================
  // TERMINAL MAP EXPLORER INTERACTIONS (TAB 3)
  // ============================================================
  function showPoiToast(text) {
    clearTimeout(poiToastTimer);
    termPoiToast.textContent = text;
    termPoiToast.hidden = false;
    poiToastTimer = setTimeout(() => {
      termPoiToast.hidden = true;
    }, 2600);
  }

  function applyTerminalFilter(category, explicitReset = false) {
    if (explicitReset || category === 'all') {
      activeTermCategory = 'all';
    } else {
      activeTermCategory = activeTermCategory === category ? 'all' : category;
    }

    const labelMap = {
      all: 'Type',
      food: 'Food',
      entertainment: 'Intertament',
      needs: 'Needs'
    };

    // Update the "Type" button text dynamically upon selection
    termTypeBtnText.textContent = labelMap[activeTermCategory] || 'Type';
    termTypeBtn.classList.toggle('has-selection', activeTermCategory !== 'all');

    termCatBtns.forEach((btn) => {
      btn.classList.toggle('active', activeTermCategory !== 'all' && btn.dataset.cat === activeTermCategory);
    });

    legendItems.forEach((item) => {
      item.classList.toggle('active', activeTermCategory !== 'all' && item.dataset.legend === activeTermCategory);
    });

    const query = termSearchInput.value.trim().toLowerCase();

    termPois.forEach((poi) => {
      const catMatch = activeTermCategory === 'all' || poi.dataset.cat === activeTermCategory;
      const textMatch = !query || (poi.dataset.title || '').toLowerCase().includes(query);
      const visible = catMatch && textMatch;
      poi.classList.toggle('dimmed', !visible);
      poi.classList.toggle('highlighted', activeTermCategory !== 'all' && visible);
    });
  }

  // ============================================================
  // EVENT LISTENERS
  // ============================================================

  menuTabs.forEach((btn) => {
    btn.addEventListener('click', () => {
      morphToAirportMap(btn.dataset.tab, true);
    });
  });

  segmentedMenu.addEventListener('keydown', (e) => {
    if (e.key !== 'ArrowRight' && e.key !== 'ArrowLeft') return;
    e.preventDefault();
    const idx = menuTabs.findIndex((b) => b.dataset.tab === currentMapTab);
    const nextIdx = e.key === 'ArrowRight'
      ? (idx + 1) % menuTabs.length
      : (idx - 1 + menuTabs.length) % menuTabs.length;
    menuTabs[nextIdx].focus();
    morphToAirportMap(menuTabs[nextIdx].dataset.tab, true);
  });

  airportZones.forEach((zoneEl) => {
    zoneEl.addEventListener('click', () => {
      morphToAirportMap(zoneEl.dataset.zone, true);
    });
  });

  mapMenuBtn.addEventListener('click', () => {
    if (mapMode === 'route') {
      morphToAirportMap(currentMapTab, true);
    } else {
      morphToRouteMap(true);
    }
  });

  mapCard.addEventListener('click', () => {
    const f = getCurrentFlight();
    if (isFlightStarted(f)) {
      notifyIsland(`Рейс ${f.code} в воздухе • Карта зафиксирована`);
    }
  });

  mapPinBtn.addEventListener('click', () => {
    if (mapMode === 'airport') {
      morphToRouteMap(true);
    } else {
      const start = performance.now();
      const duration = 1350;
      const baseP = getCurrentFlight().trackProgress || 0.045;
      notifyIsland(`Полёт ${getCurrentFlight().code} в пути`);
      function step(now) {
        const t = Math.min(1, (now - start) / duration);
        const p = t < 0.78 ? baseP + (t / 0.78) * (0.92 - baseP) : 0.92 - ((t - 0.78) / 0.22) * (0.92 - baseP);
        positionPlane(Math.max(0.045, p));
        if (t < 1) requestAnimationFrame(step);
      }
      requestAnimationFrame(step);
    }
  });

  mapTableClose.addEventListener('click', (e) => {
    e.stopPropagation();
    mapTableOverlay.hidden = true;
  });

  mapTableList.addEventListener('click', (e) => {
    const row = e.target.closest('[data-flight-id]');
    if (!row) return;
    selectFlight(row.dataset.flightId, false, true);
    morphToAirportMap('gate', true);
  });

  // Slide-out Flight Switcher on Home
  flightSelectorBtn.addEventListener('click', (e) => {
    e.stopPropagation();
    if (isFlightDrawerOpen) {
      closeFlightDrawer();
    } else {
      openFlightDrawer();
    }
  });

  drawerBackdrop.addEventListener('click', closeFlightDrawer);

  popoverFlightList.addEventListener('click', (e) => {
    const item = e.target.closest('[data-flight-id]');
    if (!item) return;
    selectFlight(item.dataset.flightId, true, false);
    setTimeout(() => {
      closeFlightDrawer();
    }, 180);
  });

  // New Chat / Flight Assistant Header Button
  flightChatBtn.addEventListener('click', () => {
    const f = getCurrentFlight();
    notifyIsland(`${f.code}: Gate ${f.gate} • Delay: ${f.delayText}`);
    switchBottomNav('ai');
  });

  bookmarkBtn.addEventListener('click', () => {
    const flight = getCurrentFlight();
    if (savedFlights.has(flight.id)) {
      savedFlights.delete(flight.id);
      notifyIsland(`${flight.code} удалён из избранного`);
    } else {
      savedFlights.add(flight.id);
      notifyIsland(`${flight.code} сохранён ★`);
    }
    renderFlightData();
  });

  backBtn.addEventListener('click', () => {
    switchBottomNav('flights');
  });

  // 4 Info Cards Clicks
  cardDeparture.addEventListener('click', () => {
    morphToAirportMap('gate', false);
    const f = getCurrentFlight();
    notifyIsland(`Вылет ${f.depTime} • Delay: ${f.delayText}`);
  });

  cardArrival.addEventListener('click', () => {
    morphToRouteMap(false);
    const f = getCurrentFlight();
    notifyIsland(`Прилёт в ${f.destCity}: ${f.arrTime}`);
  });

  cardProvider.addEventListener('click', () => {
    const f = getCurrentFlight();
    notifyIsland(`${f.provider} • Рейс ${f.flightNo} (${f.terminal})`);
  });

  cardStatus.addEventListener('click', () => {
    morphToAirportMap('gate', false);
    const f = getCurrentFlight();
    notifyIsland(`Статус: ${f.statusText} • Gate ${f.gate}`);
  });

  // Flights Search View Controls
  flightsSearchInput.addEventListener('input', renderFlightsListView);

  flightsSearchClear.addEventListener('click', (e) => {
    e.preventDefault();
    flightsSearchInput.value = '';
    renderFlightsListView();
    flightsSearchInput.focus();
  });

  flightsAirportBtn.addEventListener('click', (e) => {
    e.stopPropagation();
    const willOpen = flightsAirportDropdown.hidden;
    flightsAirportDropdown.hidden = !willOpen;
    flightsAirportBtn.setAttribute('aria-expanded', String(willOpen));
  });

  flightsAirportDropdown.addEventListener('click', (e) => {
    const opt = e.target.closest('[data-airport]');
    if (!opt) return;
    selectedAirportFilter = opt.dataset.airport;
    flightsAirportDropdown.querySelectorAll('.airport-opt').forEach((el) => {
      el.classList.toggle('active', el === opt);
    });
    flightsAirportLabel.textContent = selectedAirportFilter === 'ALL' ? 'Airport' : selectedAirportFilter;
    flightsAirportBtn.classList.toggle('has-value', selectedAirportFilter !== 'ALL');
    flightsAirportDropdown.hidden = true;
    flightsAirportBtn.setAttribute('aria-expanded', 'false');
    renderFlightsListView();
  });

  flightsBookmarkFilterBtn.addEventListener('click', () => {
    flightsFilter = flightsFilter === 'saved' ? 'all' : 'saved';
    renderFlightsListView();
    notifyIsland(flightsFilter === 'saved' ? 'Фильтр: избранные рейсы ★' : 'Показаны все рейсы');
  });

  allFlightsListEl.addEventListener('click', (e) => {
    const card = e.target.closest('[data-flight-id]');
    if (!card) return;
    selectFlight(card.dataset.flightId, true, true);
    switchBottomNav('home');
  });

  // Terminal Map Explorer Controls (Tab 3)
  termDropdownBtn.addEventListener('click', (e) => {
    e.stopPropagation();
    const willOpen = termDropdownMenu.hidden;
    termDropdownMenu.hidden = !willOpen;
    termDropdownBtn.setAttribute('aria-expanded', String(willOpen));
  });

  termDropdownMenu.addEventListener('click', (e) => {
    const opt = e.target.closest('[data-term]');
    if (!opt) return;
    const termName = opt.dataset.term;
    const gates = opt.dataset.gates.split(',');

    termDropdownMenu.querySelectorAll('.airport-opt').forEach((el) => {
      el.classList.toggle('active', el === opt);
    });
    svgTerminalTitle.textContent = termName;
    termSearchInput.value = '';
    termSearchInput.placeholder = opt.textContent;
    termDropdownMenu.hidden = true;

    const gateEls = termGatesRow.querySelectorAll('.term-gate-pin');
    gateEls.forEach((gEl, idx) => {
      const gNum = gates[idx] || String(idx + 1);
      gEl.dataset.gate = gNum;
      const txt = gEl.querySelector('text');
      if (txt) txt.textContent = gNum;
    });
    if (legendGatesText && gates.length > 0) {
      legendGatesText.textContent = `Gates ${gates[0]}–${gates[gates.length - 1]}`;
    }

    notifyIsland(`Карта: ${termName}`);
  });

  termSearchInput.addEventListener('input', () => {
    const q = termSearchInput.value.trim().toLowerCase();
    termPois.forEach((poi) => {
      const catMatch = activeTermCategory === 'all' || poi.dataset.cat === activeTermCategory;
      const textMatch = !q || (poi.dataset.title || '').toLowerCase().includes(q);
      poi.classList.toggle('dimmed', !(catMatch && textMatch));
    });
  });

  // Dynamic "Type" Dropdown Button & Options
  termTypeBtn.addEventListener('click', (e) => {
    e.stopPropagation();
    if (isTermTypeOpen) {
      closeTermTypeDropdown();
    } else {
      openTermTypeDropdown();
    }
  });

  termCatBtns.forEach((btn) => {
    btn.addEventListener('click', (e) => {
      e.stopPropagation();
      const cat = btn.dataset.cat;
      applyTerminalFilter(cat, cat === 'all');
      closeTermTypeDropdown();
    });
  });

  // Interactive Legend Items
  legendItems.forEach((item) => {
    item.addEventListener('click', () => {
      const kind = item.dataset.legend;
      if (kind === 'gates') {
        const gatesList = Array.from(termGatesRow.querySelectorAll('.term-gate-pin')).map((g) => g.dataset.gate);
        showPoiToast(`Выходы на посадку: Gates ${gatesList[0]}–${gatesList[gatesList.length - 1]}`);
        return;
      }
      applyTerminalFilter(kind, false);
    });
  });

  termPois.forEach((poi) => {
    poi.addEventListener('click', () => {
      showPoiToast(poi.dataset.title);
    });
  });

  termGatesRow.addEventListener('click', (e) => {
    const gPin = e.target.closest('.term-gate-pin');
    if (!gPin) return;
    termGatesRow.querySelectorAll('.term-gate-pin').forEach((el) => {
      const rect = el.querySelector('rect');
      if (el === gPin) {
        rect.setAttribute('stroke', '#0A84FF');
        rect.setAttribute('stroke-width', '2.5');
      } else {
        rect.removeAttribute('stroke');
        rect.removeAttribute('stroke-width');
      }
    });
    showPoiToast(`Gate ${gPin.dataset.gate} • Посадка открыта`);
  });

  // Global Click Outside & Escape for Dropdowns
  document.addEventListener('click', (e) => {
    if (isFlightDrawerOpen && !flightPopover.contains(e.target) && !flightSelectorBtn.contains(e.target)) {
      closeFlightDrawer();
    }
    if (!flightsAirportDropdown.hidden && !flightsAirportDropdown.contains(e.target) && !flightsAirportBtn.contains(e.target)) {
      flightsAirportDropdown.hidden = true;
      flightsAirportBtn.setAttribute('aria-expanded', 'false');
    }
    if (!termDropdownMenu.hidden && !termDropdownMenu.contains(e.target) && !termDropdownBtn.contains(e.target)) {
      termDropdownMenu.hidden = true;
      termDropdownBtn.setAttribute('aria-expanded', 'false');
    }
    if (isTermTypeOpen && !termTypeDropdown.contains(e.target) && !termTypeBtn.contains(e.target)) {
      closeTermTypeDropdown();
    }
  });

  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') {
      closeFlightDrawer();
      closeTermTypeDropdown();
      flightsAirportDropdown.hidden = true;
      termDropdownMenu.hidden = true;
    }
  });

  // Bottom Navigation Clicks
  bottomNavItems.forEach((btn) => {
    btn.addEventListener('click', () => {
      switchBottomNav(btn.dataset.nav);
    });
  });

  // ASK AI Quick Prompts
  aiPromptChips.forEach((chip) => {
    chip.addEventListener('click', () => {
      const question = chip.dataset.q;
      const f = getCurrentFlight();

      const userDiv = document.createElement('div');
      userDiv.className = 'ai-msg user';
      userDiv.textContent = question;
      aiChatBox.appendChild(userDiv);

      let reply = '';
      if (question.includes('задержка')) {
        reply = f.isDelayed
          ? `По рейсу ${f.code} (${f.provider}) есть небольшая задержка: ${f.delayText}. Вылет ожидается около ${f.depTime}, посадка у Gate ${f.gate}.`
          : `Рейс ${f.code} (${f.provider}) выполняется точно по расписанию (${f.depTime}), без задержек.`;
      } else if (question.includes('гейт')) {
        reply = `Ваш выход на посадку — Gate ${f.gate} (терминал ${f.terminal}). Идти около 4 минут после зоны досмотра ${f.secZone}.`;
      } else {
        reply = `На досмотре Zone ${f.secZone} сейчас свободно: ожидание около ${f.secWait}. Fast Track открыт.`;
      }

      setTimeout(() => {
        const botDiv = document.createElement('div');
        botDiv.className = 'ai-msg bot';
        botDiv.textContent = reply;
        aiChatBox.appendChild(botDiv);
        aiChatBox.scrollTop = aiChatBox.scrollHeight;
      }, 240);
    });
  });

  window.addEventListener('resize', () => {
    syncMapMenuIndicator();
    syncBottomNavIndicator();
  });

  // Initialize
  updateClock();
  setInterval(updateClock, 15000);
  renderFlightData();
  requestAnimationFrame(() => {
    syncMapMenuIndicator();
    syncBottomNavIndicator();
  });
  if (document.fonts && document.fonts.ready) {
    document.fonts.ready.then(() => {
      syncMapMenuIndicator();
      syncBottomNavIndicator();
    });
  }
})();
