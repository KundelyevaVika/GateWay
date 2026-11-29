/* GatewayHub Desktop & Responsive Web Application.
 * Strictly remote client powered by the unified FastAPI backend (/api/*):
 *   - Multi-language support: English (default) & Slovak (Slovenčina)
 *   - Clean vector SVG icons (zero emoji) & smooth spring animations
 *   - Live multi-airport flight boards (bts.aero + OpenSky OAuth2)
 *   - Native HTML5 Canvas slippy-tile Dark Flight Map (Esri Dark Gray Canvas + Great Circle + live jet)
 *   - Interactive multi-floor Terminal Map & accessible route planner (/api/route)
 *   - Grounded AI Assistant (/api/chat) + Official Airport Guide (/api/info)
 */
"use strict";

const $ = (sel) => document.querySelector(sel);
const $$ = (sel) => Array.from(document.querySelectorAll(sel));
const esc = (s) =>
  String(s ?? "").replace(/[&<>"']/g, (c) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  }[c]));

const SVG_PLANE = `<svg viewBox="0 0 24 24" width="14" height="14" fill="currentColor" aria-hidden="true"><path d="M21 16v-2l-8-5V3.5a1.5 1.5 0 0 0-3 0V9l-8 5v2l8-2.5V19l-2 1.5V22l3.5-1 3.5 1v-1.5L13 19v-5.5l8 2.5z"/></svg>`;
const SVG_CHAT = `<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><path d="M21 11.5a8.38 8.38 0 0 1-.9 3.8 8.5 8.5 0 0 1-7.6 4.7 8.38 8.38 0 0 1-3.8-.9L3 21l1.9-5.7a8.38 8.38 0 0 1-.9-3.8 8.5 8.5 0 0 1 4.7-7.6 8.38 8.38 0 0 1 3.8-.9h.5a8.48 8.48 0 0 1 8 8v.5z"/></svg>`;
const SVG_BOOKMARK = (filled) =>
  `<svg viewBox="0 0 24 24" width="15" height="15" fill="${filled ? "currentColor" : "none"}" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><path d="m19 21-7-5-7 5V5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2z"/></svg>`;
const SVG_ALERT = `<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3Z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>`;
const SVG_MAP = `<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2.1"><polygon points="3 6 9 3 15 6 21 3 21 18 15 21 9 18 3 21"/></svg>`;
const SVG_TICKET = `<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2.1"><path d="M2 9a3 3 0 0 1 0 6v2a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-2a3 3 0 0 1 0-6V7a2 2 0 0 0-2-2H4a2 2 0 0 0-2 2Z"/></svg>`;

const I18N = {
  en: {
    nav_home: "Home",
    nav_card: "Flight Card",
    nav_flights: "Flights",
    nav_map: "Terminal Map",
    nav_ai: "Ask AI",
    active_hub: "Active Airport Hub",
    accessible: "Accessible",
    saved_btn: "Saved",
    settings_title: "Gateway Preferences",
    done: "Done",
    language_label: "Language:",
    terminal_loc_label: "My terminal location:",
    search_fav_placeholder: "Search favourite flights",
    search_all_placeholder: "Callsign, flight number, city or airport…",
    ai_placeholder: "Ask about your flight, gate, security, baggage or route…",
    ai_engine_label: "AI Engine",
    bento_map: "Airport Map",
    bento_sec_kicker: "Security",
    bento_sec_title: "Fast Track",
    bento_food_kicker: "Amenities",
    bento_food_title: "Food & Lounge",
    bento_ai_kicker: "Flight Guide",
    live_radar: "LIVE FLIGHT RADAR",
    open_card_btn: "Open Flight Card →",
    live_deps_board: "Live Departures Board",
    see_full_board: "See full board →",
    zone_gate: "Gate",
    zone_security: "Security",
    zone_help: "Help",
    zone_table: "Table",
    card_dep: "Departure",
    card_gate: "Gate:",
    card_info: "Info:",
    card_arr: "Arrival",
    card_local_time: "Local time",
    card_provider: "Provider",
    card_status: "Status",
    poi_all: "All",
    poi_gates: "Gates",
    poi_food: "Food & Café",
    poi_needs: "WC & Services",
    iam_here: "I'm here",
    term_nav_title: "Terminal Navigation",
    route_from: "From",
    route_to: "Destination (gate, lounge, café, belt)",
    stop_by: "Stop by on the way:",
    via_cafe: "Café",
    via_wc: "Restroom",
    via_atm: "ATM",
    build_route_btn: "Build Route",
    route_placeholder: "Select a destination or tap \"Route to Gate\" in any flight card to build a step-by-step terminal path.",
    detach_btn: "Detach",
    guide_title: "Airport Official Guide",
    guide_sub: "Verified security rules, baggage, transport and passenger rights.",
    upcoming_flight: "Upcoming flight",
    fav_title: "Your favourite flights:",
    fav_matching: "Favourites matching",
    saved_count_suffix: "saved",
    show_less: "Show less",
    and_more: (n) => `and ${n} more..`,
    no_fav_match: "No matching favourite flights.",
    no_fav_yet: "No saved flights yet.",
    search_all_cta: "Search all flights →",
    departures: "Departures",
    arrivals: "Arrivals",
    all: "All",
    no_flights_found: "No flights found for this filter.",
    open_all_flights: "Open full flight board →",
    route_to_gate: (g) => `Route to Gate ${g} →`,
    distance: "Distance",
    cruise_speed: "Cruise Speed",
    altitude: "Altitude",
    boarding_at: "Boarding at",
    floor_n: (n) => `Floor ${n}`,
    building_route: "Building route…",
    route_header: "Route:",
    stops_along: "Stops along the way:",
    route_failed: "Could not build route:",
    step_arrive: (fl, conn, tgt) => `${fl}: exit via "${conn}" and head to "${tgt}"`,
    step_transfer: (fl, tgt, conn, nextFl) => `${fl}: walk to "${tgt}", then take the ${conn} to ${nextFl}`,
    step_walk: (fl, tgt) => `${fl}: walk to "${tgt}"`,
    conn_elevator: "elevator",
    conn_stairs: "stairs / escalator",
    ai_greeting: "Hello! I am the GatewayHub Airport Assistant. Select a flight or ask about your gate, terminal directions, security rules, or baggage.",
    ai_thinking: "Analyzing airport data…",
    ai_offline: "The AI model (Ollama / API) is currently offline, while live flight boards, interactive maps, and the official airport guide remain fully available.",
    ai_open_flight: (id) => `Open flight ${id}`,
    ai_show_route: "Show route on map",
    ai_sources: "Sources:",
    ai_suggestions: [
      "Where is my gate and when does boarding start?",
      "Can I bring liquids through security?",
      "How do I get from the airport to the city center?",
      "Is there a pharmacy or left luggage inside the terminal?",
      "What should I do if my flight is delayed or cancelled?",
    ],
    status: {
      "On Time": "On Time",
      "Boarding": "Boarding",
      "Gate Closed": "Gate Closed",
      "In Flight": "In Flight",
      "Delayed": "Delayed",
      "Cancelled": "Cancelled",
      "Landed": "Landed",
      "Arrived": "Arrived",
    },
    zone_hud: {
      gate: (f) => `Airport • Gate ${f.gate} (${f.eval.statusText})`,
      security: (f) => `Security Control • Est. wait ~${f.secWait}`,
      help: () => "Passenger Help & Information Desk",
      table: (f) => `Departures Board • ${f.flightId} (${f.depTime})`,
    },
    help: {
      fab: "Help",
      title: "Call airport staff",
      what: "What do you need help with?",
      emergency: "Life-threatening emergency? Call <a href=\"tel:112\">112</a> now. Staff will also come to you.",
      note: "Anything staff should know (optional)",
      where: "Where:",
      flight: "Flight:",
      hint: "Wrong place? Set it with “I'm here” on the Terminal Map or in Settings.",
      send: "Call staff",
      sending: "Sending…",
      cancel: "Cancel request",
      again: "New request",
      not_set: "not set",
      none: "none selected",
      map_point: (fl) => `point you marked on the map (${fl})`,
      request_n: (id) => `Request #${id}`,
      unavailable: "Help service is not available on this server.",
      failed: (m) => `Could not call staff: ${m}`,
      states: {
        new: ["⏳", "Request sent", "Staff have been notified. Please stay where you are."],
        accepted: ["🧑‍✈️", "Staff on the way", (staff) => staff ? `${staff} is coming to you.` : "A staff member is coming to you."],
        done: ["✅", "Request closed", "Staff marked your request as done. Have a good flight!"],
        cancelled: ["✖️", "Request cancelled", "You cancelled this request."],
      },
      reasons: {},
    },
  },
  sk: {
    nav_home: "Domov",
    nav_card: "Karta letu",
    nav_flights: "Lety",
    nav_map: "Mapa terminálu",
    nav_ai: "Opýtaj sa AI",
    active_hub: "Aktívne letisko",
    accessible: "Bezbariérovo",
    saved_btn: "Uložené",
    settings_title: "Nastavenia Gateway",
    done: "Hotovo",
    language_label: "Jazyk / Language:",
    terminal_loc_label: "Moja poloha v termináli:",
    search_fav_placeholder: "Hľadať v obľúbených letoch",
    search_all_placeholder: "Volací znak, číslo letu, mesto alebo letisko…",
    ai_placeholder: "Opýtajte sa na let, bránu, kontrolu, batožinu alebo cestu…",
    ai_engine_label: "AI model",
    bento_map: "Mapa letiska",
    bento_sec_kicker: "Bezpečnostná kontrola",
    bento_sec_title: "Fast Track",
    bento_food_kicker: "Služby",
    bento_food_title: "Jedlo a salónik",
    bento_ai_kicker: "Sprievodca letom",
    live_radar: "ŽIVÝ LETOVÝ RADAR",
    open_card_btn: "Otvoriť kartu letu →",
    live_deps_board: "Odlety naživo",
    see_full_board: "Celá tabuľa →",
    zone_gate: "Brána",
    zone_security: "Kontrola",
    zone_help: "Pomoc",
    zone_table: "Tabuľa",
    card_dep: "Odlet",
    card_gate: "Brána:",
    card_info: "Info:",
    card_arr: "Prílet",
    card_local_time: "Miestny čas",
    card_provider: "Dopravca",
    card_status: "Stav",
    poi_all: "Všetko",
    poi_gates: "Brány",
    poi_food: "Jedlo a kaviareň",
    poi_needs: "WC a služby",
    iam_here: "Som tu",
    term_nav_title: "Navigácia v termináli",
    route_from: "Odkiaľ",
    route_to: "Cieľ (brána, salónik, kaviareň, pás)",
    stop_by: "Zastaviť sa cestou:",
    via_cafe: "Kaviareň",
    via_wc: "Toaleta",
    via_atm: "Bankomat",
    build_route_btn: "Vytvoriť trasu",
    route_placeholder: "Vyberte cieľ alebo v karte letu ťuknite na „Trasa k bráne“ a zobrazí sa trasa krok za krokom.",
    detach_btn: "Zrušiť",
    guide_title: "Oficiálny sprievodca letiskom",
    guide_sub: "Overené pravidlá kontroly, batožiny, dopravy a práva cestujúcich.",
    upcoming_flight: "Najbližší let",
    fav_title: "Vaše obľúbené lety:",
    fav_matching: "Obľúbené podľa hľadania",
    saved_count_suffix: "uložené",
    show_less: "Zobraziť menej",
    and_more: (n) => `a ďalších ${n}…`,
    no_fav_match: "Žiadne obľúbené lety nezodpovedajú hľadaniu.",
    no_fav_yet: "Zatiaľ nemáte uložené lety.",
    search_all_cta: "Hľadať vo všetkých letoch →",
    departures: "Odlety",
    arrivals: "Prílety",
    all: "Všetko",
    no_flights_found: "Pre tento filter sa nenašli žiadne lety.",
    open_all_flights: "Otvoriť celú tabuľu letov →",
    route_to_gate: (g) => `Trasa k bráne ${g} →`,
    distance: "Vzdialenosť",
    cruise_speed: "Cestovná rýchlosť",
    altitude: "Výška",
    boarding_at: "Nástup o",
    floor_n: (n) => `${n}. poschodie`,
    building_route: "Vytváram trasu…",
    route_header: "Trasa:",
    stops_along: "Zastávky cestou:",
    route_failed: "Trasu sa nepodarilo vytvoriť:",
    step_arrive: (fl, conn, tgt) => `${fl}: vystúpte pri „${conn}“ a choďte k „${tgt}“`,
    step_transfer: (fl, tgt, conn, nextFl) => `${fl}: choďte k „${tgt}“ a potom použite ${conn} na ${nextFl}`,
    step_walk: (fl, tgt) => `${fl}: choďte k „${tgt}“`,
    conn_elevator: "výťah",
    conn_stairs: "schody / eskalátor",
    ai_greeting: "Dobrý deň! Som letiskový asistent GatewayHub. Vyberte let alebo sa opýtajte na bránu, cestu v termináli, bezpečnostnú kontrolu či batožinu.",
    ai_thinking: "Prehľadávam údaje letiska…",
    ai_offline: "AI model (Ollama / API) je momentálne offline, ale tabule letov, interaktívne mapy a oficiálny sprievodca letiskom fungujú.",
    ai_open_flight: (id) => `Otvoriť let ${id}`,
    ai_show_route: "Zobraziť trasu na mape",
    ai_sources: "Zdroje:",
    ai_suggestions: [
      "Kde je moja brána a kedy začína nástup?",
      "Môžem si vziať tekutiny cez bezpečnostnú kontrolu?",
      "Ako sa dostanem z letiska do centra mesta?",
      "Je v termináli lekáreň alebo úschovňa batožiny?",
      "Čo mám robiť, ak môj let mešká alebo je zrušený?",
    ],
    status: {
      "On Time": "Načas",
      "Boarding": "Nástup",
      "Gate Closed": "Brána zatvorená",
      "In Flight": "Vo vzduchu",
      "Delayed": "Mešká",
      "Cancelled": "Zrušený",
      "Landed": "Pristál",
      "Arrived": "Prilietol",
    },
    zone_hud: {
      gate: (f) => `Letisko • Brána ${f.gate} (${f.eval.statusText})`,
      security: (f) => `Bezpečnostná kontrola • čakanie ~${f.secWait}`,
      help: () => "Pomoc a informácie pre cestujúcich",
      table: (f) => `Tabuľa odletov • ${f.flightId} (${f.depTime})`,
    },
    help: {
      fab: "Pomoc",
      title: "Privolať personál letiska",
      what: "S čím potrebujete pomôcť?",
      emergency: "Ohrozenie života? Volajte ihneď <a href=\"tel:112\">112</a>. Personál príde aj k vám.",
      note: "Čo by mal personál vedieť (nepovinné)",
      where: "Kde:",
      flight: "Let:",
      hint: "Nesprávne miesto? Nastavte ho tlačidlom „Som tu“ na mape terminálu alebo v nastaveniach.",
      send: "Privolať personál",
      sending: "Odosielam…",
      cancel: "Zrušiť požiadavku",
      again: "Nová požiadavka",
      not_set: "nenastavené",
      none: "žiadny vybraný",
      map_point: (fl) => `bod označený na mape (${fl})`,
      request_n: (id) => `Požiadavka #${id}`,
      unavailable: "Pomoc nie je na tomto serveri dostupná.",
      failed: (m) => `Personál sa nepodarilo privolať: ${m}`,
      states: {
        new: ["⏳", "Požiadavka odoslaná", "Personál je upovedomený. Zostaňte prosím na mieste."],
        accepted: ["🧑‍✈️", "Personál je na ceste", (staff) => staff ? `${staff} ide za vami.` : "Pracovník letiska ide za vami."],
        done: ["✅", "Požiadavka uzavretá", "Personál označil požiadavku ako vybavenú. Príjemný let!"],
        cancelled: ["✖️", "Požiadavka zrušená", "Túto požiadavku ste zrušili."],
      },
      reasons: {
        mobility: "Invalidný vozík / obmedzená pohyblivosť",
        medical: "Necítim sa dobre",
        lost: "Stratil(a) som sa / neviem nájsť bránu",
        missed_flight: "Zmeškaný alebo zrušený let",
        baggage: "Problém s batožinou",
        child: "Cestujem s dieťaťom / dieťa samo",
        language: "Potrebujem tlmočníka",
        other: "Iné",
      },
    },
  },
};

/* ==========================================================================
   1. SPHERICAL GREAT-CIRCLE & FLIGHT TELEMETRY ENGINE
   ========================================================================== */
const FlightGeo = {
  EARTH_R_KM: 6371.0,
  MAX_LAT: 85.05112878,
  toRad: (d) => (d * Math.PI) / 180,
  toDeg: (r) => (r * 180) / Math.PI,

  normalizeLon(lon) {
    let l = (((lon + 180) % 360) + 360) % 360 - 180;
    if (l === -180 && lon > 0) l = 180;
    return l;
  },

  haversineKm(a, b) {
    const dLat = this.toRad(b.lat - a.lat);
    const dLon = this.toRad(b.lon - a.lon);
    const lat1 = this.toRad(a.lat);
    const lat2 = this.toRad(b.lat);
    const h =
      Math.sin(dLat / 2) ** 2 +
      Math.cos(lat1) * Math.cos(lat2) * Math.sin(dLon / 2) ** 2;
    return 2 * this.EARTH_R_KM * Math.asin(Math.min(1, Math.sqrt(h)));
  },

  toCartesian(p) {
    const lat = this.toRad(p.lat);
    const lon = this.toRad(p.lon);
    const cl = Math.cos(lat);
    return [cl * Math.cos(lon), cl * Math.sin(lon), Math.sin(lat)];
  },

  fromCartesian(v) {
    const hyp = Math.hypot(v[0], v[1]);
    return {
      lat: this.toDeg(Math.atan2(v[2], hyp)),
      lon: this.normalizeLon(this.toDeg(Math.atan2(v[1], v[0]))),
    };
  },

  interpolateGreatCircle(a, b, t) {
    if (t <= 0) return { ...a };
    if (t >= 1) return { ...b };
    const v1 = this.toCartesian(a);
    const v2 = this.toCartesian(b);
    const dot = Math.max(-1, Math.min(1, v1[0] * v2[0] + v1[1] * v2[1] + v1[2] * v2[2]));
    const omega = Math.acos(dot);
    if (omega < 1e-6) {
      return { lat: a.lat + (b.lat - a.lat) * t, lon: a.lon + (b.lon - a.lon) * t };
    }
    const sinO = Math.sin(omega);
    const s1 = Math.sin((1 - t) * omega) / sinO;
    const s2 = Math.sin(t * omega) / sinO;
    return this.fromCartesian([
      s1 * v1[0] + s2 * v2[0],
      s1 * v1[1] + s2 * v2[1],
      s1 * v1[2] + s2 * v2[2],
    ]);
  },

  sampleGreatCircle(a, b, steps = 96) {
    const pts = [];
    for (let i = 0; i <= steps; i++) {
      pts.push(this.interpolateGreatCircle(a, b, i / steps));
    }
    return pts;
  },

  lonToWorldX(lon) {
    return (lon + 180) / 360;
  },

  latToWorldY(lat) {
    const c = Math.max(-this.MAX_LAT, Math.min(this.MAX_LAT, lat));
    const s = Math.sin(this.toRad(c));
    return Math.max(0, Math.min(1, 0.5 - Math.log((1 + s) / (1 - s)) / (4 * Math.PI)));
  },

  computeOptimalViewport(origin, dest, widthPx, heightPx, padPx = 64) {
    const sampled = this.sampleGreatCircle(origin, dest, 64);
    const refLon = origin.lon;
    let minWx = Infinity, maxWx = -Infinity, minWy = Infinity, maxWy = -Infinity;
    for (const pt of sampled) {
      let dLon = pt.lon - refLon;
      while (dLon > 180) dLon -= 360;
      while (dLon < -180) dLon += 360;
      const wx = (refLon + dLon + 180) / 360;
      const wy = this.latToWorldY(pt.lat);
      if (wx < minWx) minWx = wx;
      if (wx > maxWx) maxWx = wx;
      if (wy < minWy) minWy = wy;
      if (wy > maxWy) maxWy = wy;
    }
    const usableW = Math.max(120, widthPx - padPx * 2);
    const usableH = Math.max(100, heightPx - padPx * 2);
    const spanWx = Math.max(0.0009, maxWx - minWx);
    const spanWy = Math.max(0.0009, maxWy - minWy);
    const zX = Math.log2(usableW / (256 * spanWx));
    const zY = Math.log2(usableH / (256 * spanWy));
    const zoom = Math.max(1.8, Math.min(8.2, Math.min(zX, zY)));
    return {
      centerWx: (((minWx + maxWx) * 0.5) % 1 + 1) % 1,
      centerWy: Math.max(0.08, Math.min(0.92, (minWy + maxWy) * 0.5)),
      zoom,
    };
  },

  pickAircraftSpec(distKm, flightId = "") {
    const u = flightId.toUpperCase();
    if (u.startsWith("FR") || u.startsWith("RYR") || u.startsWith("RR")) {
      return { model: "Boeing 737-8200 MAX", speedKmh: 839, altM: 10900 };
    }
    if (u.startsWith("W6") || u.startsWith("W4") || u.startsWith("WZZ")) {
      return { model: "Airbus A321neo", speedKmh: 845, altM: 11000 };
    }
    if (u.startsWith("6D") || u.startsWith("QS") || u.startsWith("TVQ")) {
      return distKm > 3500
        ? { model: "Boeing 737 MAX 8 (LR)", speedKmh: 842, altM: 11300 }
        : { model: "Boeing 737-800", speedKmh: 835, altM: 10700 };
    }
    if (u.startsWith("PC") || u.startsWith("PGT")) {
      return { model: "Airbus A320neo", speedKmh: 840, altM: 10800 };
    }
    if (distKm < 2600) return { model: "Airbus A320neo", speedKmh: 840, altM: 10600 };
    return { model: "Boeing 787-9 Dreamliner", speedKmh: 903, altM: 11900 };
  },

  parseHhMmSec(hhmm) {
    if (!hhmm || !hhmm.includes(":")) return null;
    const [h, m] = hhmm.split(":").map(Number);
    if (Number.isNaN(h) || Number.isNaN(m)) return null;
    return h * 3600 + m * 60;
  },

  evaluateLiveFlight(flight, nowDate = new Date()) {
    const depSec = this.parseHhMmSec(flight.depTime);
    const durationSec = Math.max(25, flight.durationMin) * 60;
    const parts = new Intl.DateTimeFormat("en-GB", {
      timeZone: flight.timezone || "Europe/Bratislava",
      hour: "2-digit", minute: "2-digit", second: "2-digit", hour12: false,
    }).formatToParts(nowDate);
    const getP = (t) => Number(parts.find((x) => x.type === t)?.value || 0);
    const nowSec = getP("hour") * 3600 + getP("minute") * 60 + getP("second");

    let activeElapsed = null;
    // Seconds since take-off when the full date is known (flights kept from an earlier day).
    const sinceDep = flight.depMs ? (nowDate.getTime() - flight.depMs) / 1000 : null;
    if (sinceDep !== null) {
      if (sinceDep >= 0 && sinceDep <= durationSec) activeElapsed = sinceDep;
    } else if (depSec !== null) {
      const eToday = nowSec - depSec;
      const eYesterday = nowSec + 86400 - depSec;
      if (eToday >= 0 && eToday <= durationSec) activeElapsed = eToday;
      else if (eYesterday >= 0 && eYesterday <= durationSec) activeElapsed = eYesterday;
    }

    const raw = (flight.rawStatus || "").toLowerCase();
    if (raw === "cancelled") {
      return { state: "START", progress: 0, statusKey: "Cancelled", statusText: "Cancelled", pillClass: "orange", airborne: false };
    }
    if (flight.liveStatus && raw === "landed") {
      return { state: "END", progress: 1, statusKey: "Landed", statusText: "Landed", pillClass: "green", airborne: false };
    }
    if (activeElapsed !== null) {
      const p = Math.max(0.02, Math.min(0.99, activeElapsed / durationSec));
      return { state: "PLANE", progress: p, statusKey: "In Flight", statusText: "In Flight", pillClass: "blue", airborne: true };
    }
    if (flight.liveStatus && raw === "boarding") {
      return { state: "START", progress: 0, statusKey: "Boarding", statusText: "Boarding", pillClass: "green", airborne: false };
    }
    if (flight.liveStatus && raw === "gate_closed") {
      return { state: "START", progress: 0, statusKey: "Gate Closed", statusText: "Gate Closed", pillClass: "orange", airborne: false };
    }
    if (sinceDep !== null && sinceDep > durationSec) {
      return { state: "END", progress: 1, statusKey: "Arrived", statusText: "Arrived", pillClass: "green", airborne: false };
    }
    if (depSec !== null) {
      const untilDep = sinceDep !== null ? -sinceDep : depSec >= nowSec ? depSec - nowSec : depSec + 86400 - nowSec;
      if (untilDep <= 45 * 60) {
        const key = flight.isDelayed ? "Delayed" : "Boarding";
        return {
          state: "START", progress: 0,
          statusKey: key, statusText: key,
          pillClass: flight.isDelayed ? "orange" : "green", airborne: false,
        };
      }
      if (sinceDep !== null ? sinceDep < 0 : nowSec < depSec) {
        const key = flight.isDelayed ? "Delayed" : "On Time";
        return {
          state: "START", progress: 0,
          statusKey: key, statusText: key,
          pillClass: flight.isDelayed ? "orange" : "blue", airborne: false,
        };
      }
      return { state: "END", progress: 1, statusKey: "Arrived", statusText: "Arrived", pillClass: "green", airborne: false };
    }
    return { state: "START", progress: 0, statusKey: "On Time", statusText: "On Time", pillClass: "blue", airborne: false };
  },
};

/* ==========================================================================
   2. ESRI DARK GRAY CANVAS SLIPPY-TILE LOADER + INTERACTIVE FLIGHT MAP
   ========================================================================== */
const DarkTileCache = {
  baseTiles: new Map(),
  refTiles: new Map(),
  listeners: new Set(),

  notify() {
    this.listeners.forEach((fn) => fn());
  },

  getTile(kind, z, x, y) {
    const n = 1 << z;
    if (y < 0 || y >= n) return null;
    const wx = ((x % n) + n) % n;
    const key = `${z}/${wx}/${y}`;
    const map = kind === "base" ? this.baseTiles : this.refTiles;
    const cached = map.get(key);
    if (cached) return cached.complete && cached.naturalWidth > 0 ? cached : null;

    const img = new Image();
    img.crossOrigin = "anonymous";
    const service = kind === "base" ? "World_Dark_Gray_Base" : "World_Dark_Gray_Reference";
    img.src = `https://services.arcgisonline.com/ArcGIS/rest/services/Canvas/${service}/MapServer/tile/${z}/${y}/${wx}`;
    img.onload = () => this.notify();
    map.set(key, img);
    return null;
  },

  resolveBaseOrAncestor(z, x, y) {
    const direct = this.getTile("base", z, x, y);
    if (direct) return { img: direct, sx: 0, sy: 0, sw: 256, sh: 256 };
    for (let step = 1; step <= 3 && z - step >= 1; step++) {
      const ancZ = z - step;
      const scale = 1 << step;
      const n = 1 << z;
      const wx = ((x % n) + n) % n;
      const ancX = Math.floor(wx / scale);
      const ancY = Math.floor(y / scale);
      const ancMap = this.baseTiles.get(`${ancZ}/${ancX}/${ancY}`);
      if (ancMap && ancMap.complete && ancMap.naturalWidth > 0) {
        const sub = 256 / scale;
        return {
          img: ancMap,
          sx: (wx % scale) * sub,
          sy: (y % scale) * sub,
          sw: sub,
          sh: sub,
        };
      }
    }
    return null;
  },
};

const TERM_MAX_SCALE = 2.5; // biggest zoom of the terminal plan (buttons and pinch)

class DarkFlightMapCanvas {
  constructor(canvas) {
    this.canvas = canvas;
    this.ctx = canvas.getContext("2d");
    this.flight = null;
    this.routeSamples = [];
    this.liveAdsb = null;

    this.centerWx = 0.54;
    this.centerWy = 0.34;
    this.zoom = 4.2;
    this.hasUserPanned = false;

    this.sweepStartMs = 0;
    this.sweepActive = false;
    this.dragging = false;
    this.lastX = 0;
    this.lastY = 0;

    this._bindInteractions();
    DarkTileCache.listeners.add(() => this.requestDraw());
    this._startLoop();
  }

  _bindInteractions() {
    this.canvas.addEventListener("mousedown", (e) => {
      this.dragging = true;
      this.hasUserPanned = true;
      this.lastX = e.clientX;
      this.lastY = e.clientY;
    });
    window.addEventListener("mousemove", (e) => {
      if (!this.dragging) return;
      const dx = e.clientX - this.lastX;
      const dy = e.clientY - this.lastY;
      this.lastX = e.clientX;
      this.lastY = e.clientY;
      const worldPx = 256 * Math.pow(2, this.zoom);
      this.centerWx = (((this.centerWx - dx / worldPx) % 1) + 1) % 1;
      this.centerWy = Math.max(0.06, Math.min(0.94, this.centerWy - dy / worldPx));
    });
    window.addEventListener("mouseup", () => {
      this.dragging = false;
    });
    this.canvas.addEventListener("wheel", (e) => {
      e.preventDefault();
      this.hasUserPanned = true;
      const rect = this.canvas.getBoundingClientRect();
      const mx = e.clientX - rect.left - rect.width * 0.5;
      const my = e.clientY - rect.top - rect.height * 0.5;
      const oldZoom = this.zoom;
      const newZoom = Math.max(1.7, Math.min(11.2, oldZoom - e.deltaY * 0.0016));
      const wOld = 256 * Math.pow(2, oldZoom);
      const wNew = 256 * Math.pow(2, newZoom);
      const focusWx = this.centerWx + mx / wOld;
      const focusWy = this.centerWy + my / wOld;
      this.centerWx = (((focusWx - mx / wNew) % 1) + 1) % 1;
      this.centerWy = Math.max(0.06, Math.min(0.94, focusWy - my / wNew));
      this.zoom = newZoom;
    }, { passive: false });
    this._bindTouch();
  }

  /** Phone gestures: two fingers pinch-zoom and move the map. One finger is left to the page,
   *  so the page still scrolls when the swipe starts on the map. */
  _bindTouch() {
    let last = null;
    const pts = (e) => [...e.touches].map((t) => ({ x: t.clientX, y: t.clientY }));
    const snapshot = (p) => p.length >= 2
      ? { mx: (p[0].x + p[1].x) / 2, my: (p[0].y + p[1].y) / 2, dist: Math.hypot(p[0].x - p[1].x, p[0].y - p[1].y) }
      : { mx: p[0].x, my: p[0].y, dist: 0 };
    this.canvas.addEventListener("touchstart", (e) => {
      if (e.touches.length < 2) return;
      e.preventDefault();
      this.hasUserPanned = true;
      last = snapshot(pts(e));
    }, { passive: false });
    this.canvas.addEventListener("touchmove", (e) => {
      if (!last || e.touches.length < 2) return;
      e.preventDefault();
      const cur = snapshot(pts(e));
      const rect = this.canvas.getBoundingClientRect();
      const wOld = 256 * Math.pow(2, this.zoom);
      // the map point that was under the fingers stays under them
      const ox = last.mx - rect.left - rect.width * 0.5;
      const oy = last.my - rect.top - rect.height * 0.5;
      const focusWx = this.centerWx + ox / wOld;
      const focusWy = this.centerWy + oy / wOld;
      if (cur.dist && last.dist) {
        this.zoom = Math.max(1.7, Math.min(11.2, this.zoom + Math.log2(cur.dist / last.dist)));
      }
      const wNew = 256 * Math.pow(2, this.zoom);
      const nx = cur.mx - rect.left - rect.width * 0.5;
      const ny = cur.my - rect.top - rect.height * 0.5;
      this.centerWx = (((focusWx - nx / wNew) % 1) + 1) % 1;
      this.centerWy = Math.max(0.06, Math.min(0.94, focusWy - ny / wNew));
      last = cur;
    }, { passive: false });
    const end = (e) => { last = e.touches.length >= 2 ? snapshot(pts(e)) : null; };
    this.canvas.addEventListener("touchend", end);
    this.canvas.addEventListener("touchcancel", end);
  }

  setFlight(flight, triggerSweep = false) {
    const changed = !this.flight || this.flight.uid !== flight?.uid;
    this.flight = flight;
    if (!flight) return;
    this.routeSamples = FlightGeo.sampleGreatCircle(
      { lat: flight.originLat, lon: flight.originLon },
      { lat: flight.destLat, lon: flight.destLon },
      100
    );
    if (changed) {
      this.hasUserPanned = false;
      this.liveAdsb = null;
      this.fitRoute();
    }
    if (changed || triggerSweep) {
      this.triggerPreviewSweep();
    }
  }

  fitRoute(focusMode = "route") {
    if (!this.flight) return;
    const rect = this.canvas.getBoundingClientRect();
    const w = Math.max(300, rect.width || 600);
    const h = Math.max(240, rect.height || 380);
    const full = FlightGeo.computeOptimalViewport(
      { lat: this.flight.originLat, lon: this.flight.originLon },
      { lat: this.flight.destLat, lon: this.flight.destLon },
      w, h, 64
    );
    this.hasUserPanned = focusMode !== "route";
    if (focusMode === "origin") {
      this.centerWx = FlightGeo.lonToWorldX(this.flight.originLon);
      this.centerWy = FlightGeo.latToWorldY(this.flight.originLat);
      this.zoom = Math.min(8.0, Math.max(5.8, full.zoom + 1.35));
    } else if (focusMode === "dest") {
      this.centerWx = FlightGeo.lonToWorldX(this.flight.destLon);
      this.centerWy = FlightGeo.latToWorldY(this.flight.destLat);
      this.zoom = Math.min(8.0, Math.max(5.8, full.zoom + 1.35));
    } else {
      this.centerWx = full.centerWx;
      this.centerWy = full.centerWy;
      this.zoom = full.zoom;
    }
  }

  triggerPreviewSweep() {
    this.sweepStartMs = performance.now();
    this.sweepActive = true;
  }

  requestDraw() {}

  _startLoop() {
    const tick = (nowMs) => {
      this._renderFrame(nowMs);
      requestAnimationFrame(tick);
    };
    requestAnimationFrame(tick);
  }

  _renderFrame(nowMs) {
    const rect = this.canvas.getBoundingClientRect();
    if (rect.width < 10 || rect.height < 10) return;
    const dpr = window.devicePixelRatio || 1;
    const cw = Math.round(rect.width * dpr);
    const ch = Math.round(rect.height * dpr);
    if (this.canvas.width !== cw || this.canvas.height !== ch) {
      this.canvas.width = cw;
      this.canvas.height = ch;
      if (!this.hasUserPanned && this.flight) this.fitRoute();
    }

    const ctx = this.ctx;
    ctx.save();
    ctx.scale(dpr, dpr);
    const W = rect.width;
    const H = rect.height;

    const bgGrad = ctx.createRadialGradient(W * 0.5, H * 0.5, 10, W * 0.5, H * 0.5, Math.max(W, H) * 0.8);
    bgGrad.addColorStop(0, "#0c1628");
    bgGrad.addColorStop(1, "#050a14");
    ctx.fillStyle = bgGrad;
    ctx.fillRect(0, 0, W, H);

    const tileZ = Math.max(1, Math.min(13, Math.round(this.zoom)));
    const numTiles = 1 << tileZ;
    const worldPx = 256 * Math.pow(2, this.zoom);
    const tileSpan = worldPx / numTiles;
    const halfW = W * 0.5;
    const halfH = H * 0.5;
    const leftWorldPx = this.centerWx * worldPx - halfW;
    const topWorldPx = this.centerWy * worldPx - halfH;

    ctx.strokeStyle = "rgba(56, 189, 248, 0.06)";
    ctx.lineWidth = 1;
    for (let lon = -180; lon <= 180; lon += 10) {
      const sx = (FlightGeo.lonToWorldX(lon) - this.centerWx) * worldPx + halfW;
      if (sx >= 0 && sx <= W) {
        ctx.beginPath(); ctx.moveTo(sx, 0); ctx.lineTo(sx, H); ctx.stroke();
      }
    }
    for (let lat = -70; lat <= 70; lat += 10) {
      const sy = (FlightGeo.latToWorldY(lat) - this.centerWy) * worldPx + halfH;
      if (sy >= 0 && sy <= H) {
        ctx.beginPath(); ctx.moveTo(0, sy); ctx.lineTo(W, sy); ctx.stroke();
      }
    }

    const minTx = Math.floor(leftWorldPx / tileSpan);
    const maxTx = Math.floor((leftWorldPx + W) / tileSpan);
    const minTy = Math.max(0, Math.floor(topWorldPx / tileSpan));
    const maxTy = Math.min(numTiles - 1, Math.floor((topWorldPx + H) / tileSpan));

    for (let ty = minTy; ty <= maxTy; ty++) {
      const dstY = Math.round(ty * tileSpan - topWorldPx);
      const dstH = Math.max(1, Math.round((ty + 1) * tileSpan - topWorldPx) - dstY);
      for (let tx = minTx; tx <= maxTx; tx++) {
        const dstX = Math.round(tx * tileSpan - leftWorldPx);
        const dstW = Math.max(1, Math.round((tx + 1) * tileSpan - leftWorldPx) - dstX);
        const basePatch = DarkTileCache.resolveBaseOrAncestor(tileZ, tx, ty);
        if (basePatch) {
          ctx.drawImage(basePatch.img, basePatch.sx, basePatch.sy, basePatch.sw, basePatch.sh, dstX, dstY, dstW, dstH);
        }
        const refImg = DarkTileCache.getTile("ref", tileZ, tx, ty);
        if (refImg) {
          ctx.globalAlpha = 0.88;
          ctx.drawImage(refImg, dstX, dstY, dstW, dstH);
          ctx.globalAlpha = 1.0;
        }
      }
    }

    if (!this.flight || this.routeSamples.length < 2) {
      ctx.restore();
      return;
    }

    const project = (pt) => {
      let dWx = FlightGeo.lonToWorldX(pt.lon) - this.centerWx;
      while (dWx > 0.5) dWx -= 1;
      while (dWx < -0.5) dWx += 1;
      return {
        x: halfW + dWx * worldPx,
        y: halfH + (FlightGeo.latToWorldY(pt.lat) - this.centerWy) * worldPx,
      };
    };

    const pts = this.routeSamples.map(project);
    const totalSeg = pts.length - 1;

    ctx.beginPath();
    ctx.moveTo(pts[0].x, pts[0].y);
    for (let i = 1; i <= totalSeg; i++) ctx.lineTo(pts[i].x, pts[i].y);
    ctx.strokeStyle = "rgba(56, 189, 248, 0.18)";
    ctx.lineWidth = 7;
    ctx.lineCap = "round";
    ctx.lineJoin = "round";
    ctx.stroke();

    ctx.save();
    ctx.setLineDash([7, 6]);
    ctx.lineDashOffset = -((nowMs * 0.032) % 26);
    ctx.strokeStyle = "rgba(148, 163, 184, 0.72)";
    ctx.lineWidth = 2.1;
    ctx.stroke();
    ctx.restore();

    const evalState = FlightGeo.evaluateLiveFlight(this.flight, new Date());
    let planeP = evalState.progress;

    if (this.sweepActive) {
      const elapsedSweep = (nowMs - this.sweepStartMs) / 2200;
      if (elapsedSweep < 1) {
        planeP = elapsedSweep < 0.5
          ? 4 * elapsedSweep ** 3
          : 1 - Math.pow(-2 * elapsedSweep + 2, 3) / 2;
      } else {
        this.sweepActive = false;
        planeP = evalState.progress;
      }
    } else if (this.liveAdsb && !this.liveAdsb.on_ground) {
      const dOrig = FlightGeo.haversineKm(
        { lat: this.flight.originLat, lon: this.flight.originLon },
        { lat: this.liveAdsb.latitude, lon: this.liveAdsb.longitude }
      );
      const dDest = FlightGeo.haversineKm(
        { lat: this.liveAdsb.latitude, lon: this.liveAdsb.longitude },
        { lat: this.flight.destLat, lon: this.flight.destLon }
      );
      planeP = Math.max(0.02, Math.min(0.98, dOrig / Math.max(1, dOrig + dDest)));
    }

    if (evalState.state === "START" && !this.sweepActive) {
      const scanT = (nowMs % 2600) / 2600;
      const scanIdx = Math.min(totalSeg, Math.floor(scanT * totalSeg));
      const startIdx = Math.max(0, scanIdx - 12);
      if (scanIdx > startIdx) {
        ctx.beginPath();
        ctx.moveTo(pts[startIdx].x, pts[startIdx].y);
        for (let i = startIdx + 1; i <= scanIdx; i++) ctx.lineTo(pts[i].x, pts[i].y);
        const sGrad = ctx.createLinearGradient(pts[startIdx].x, pts[startIdx].y, pts[scanIdx].x, pts[scanIdx].y);
        sGrad.addColorStop(0, "rgba(56,189,248,0)");
        sGrad.addColorStop(1, "rgba(125,211,252,0.95)");
        ctx.strokeStyle = sGrad;
        ctx.lineWidth = 3.5;
        ctx.stroke();
      }
    }

    const clampedP = Math.max(0, Math.min(1, planeP));
    const exactIdx = clampedP * totalSeg;
    const baseIdx = Math.min(totalSeg, Math.floor(exactIdx));
    const frac = exactIdx - baseIdx;
    const planePos = baseIdx < totalSeg
      ? {
          x: pts[baseIdx].x + (pts[baseIdx + 1].x - pts[baseIdx].x) * frac,
          y: pts[baseIdx].y + (pts[baseIdx + 1].y - pts[baseIdx].y) * frac,
        }
      : pts[totalSeg];

    if (clampedP > 0.005) {
      ctx.beginPath();
      ctx.moveTo(pts[0].x, pts[0].y);
      for (let i = 1; i <= baseIdx; i++) ctx.lineTo(pts[i].x, pts[i].y);
      ctx.lineTo(planePos.x, planePos.y);
      ctx.strokeStyle = "rgba(14, 165, 233, 0.28)";
      ctx.lineWidth = 9;
      ctx.stroke();

      const wakeGrad = ctx.createLinearGradient(pts[0].x, pts[0].y, planePos.x + 1, planePos.y + 1);
      wakeGrad.addColorStop(0, "#10b981");
      wakeGrad.addColorStop(0.65, "#38bdf8");
      wakeGrad.addColorStop(1, "#e0f2fe");
      ctx.strokeStyle = wakeGrad;
      ctx.lineWidth = 3.2;
      ctx.stroke();
    }

    const pulse = (nowMs % 2000) / 2000;
    this._drawBeacon(ctx, pts[0], "#10b981", "#34d399", pulse);
    this._drawBeacon(ctx, pts[totalSeg], "#f59e0b", "#fbbf24", (pulse + 0.45) % 1);

    const routeDy = pts[totalSeg].y - pts[0].y;
    this._drawTag(ctx, pts[0], `${this.flight.originIata} · ${this.flight.originCity}`, "#10b981", routeDy > 18);
    this._drawTag(ctx, pts[totalSeg], `${this.flight.destIata} · ${this.flight.destCity}`, "#f59e0b", routeDy < -18);

    const aheadIdx = Math.min(totalSeg, baseIdx + 1);
    const behindIdx = Math.max(0, aheadIdx - 1);
    const angleRad = Math.atan2(pts[aheadIdx].y - pts[behindIdx].y, pts[aheadIdx].x - pts[behindIdx].x);
    this._drawJet(ctx, planePos, angleRad, pulse, this.sweepActive || (clampedP > 0.01 && clampedP < 0.99));

    ctx.restore();
  }

  _drawBeacon(ctx, pt, coreCol, haloCol, pulse) {
    const r = 5 + 18 * pulse;
    ctx.beginPath();
    ctx.arc(pt.x, pt.y, r, 0, Math.PI * 2);
    ctx.fillStyle = haloCol + Math.round((1 - pulse) * 60).toString(16).padStart(2, "0");
    ctx.fill();
    ctx.strokeStyle = haloCol + Math.round((1 - pulse) * 140).toString(16).padStart(2, "0");
    ctx.lineWidth = 1.5;
    ctx.stroke();

    ctx.beginPath();
    ctx.arc(pt.x, pt.y, 5.8, 0, Math.PI * 2);
    ctx.fillStyle = "#ffffff";
    ctx.fill();

    ctx.beginPath();
    ctx.arc(pt.x, pt.y, 4.2, 0, Math.PI * 2);
    ctx.fillStyle = coreCol;
    ctx.fill();
  }

  _drawTag(ctx, anchor, text, dotCol, above) {
    const shortLabel = text.length > 19 ? text.slice(0, 18) + "…" : text;
    ctx.font = "700 11px Inter, Noto Sans JP, sans-serif";
    const tw = ctx.measureText(shortLabel).width;
    const bw = tw + 24;
    const bh = 23;
    const bx = anchor.x - bw * 0.5;
    const by = above ? anchor.y - bh - 12 : anchor.y + 12;

    ctx.fillStyle = "rgba(9, 15, 28, 0.88)";
    ctx.strokeStyle = dotCol;
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.roundRect(bx, by, bw, bh, 99);
    ctx.fill();
    ctx.stroke();

    ctx.beginPath();
    ctx.arc(bx + 10, by + bh * 0.5, 3.2, 0, Math.PI * 2);
    ctx.fillStyle = dotCol;
    ctx.fill();

    ctx.fillStyle = "#f8fafc";
    ctx.textBaseline = "middle";
    ctx.fillText(shortLabel, bx + 18, by + bh * 0.5 + 0.5);
  }

  _drawJet(ctx, pos, angleRad, pulse, airborne) {
    ctx.save();
    ctx.translate(pos.x, pos.y);
    ctx.rotate(angleRad);

    if (airborne) {
      ctx.beginPath();
      ctx.arc(0, 0, 8 + pulse * 15, 0, Math.PI * 2);
      ctx.strokeStyle = `rgba(56, 189, 248, ${(1 - pulse) * 0.45})`;
      ctx.lineWidth = 1.3;
      ctx.stroke();

      const trail = ctx.createLinearGradient(-22, 0, -7, 0);
      trail.addColorStop(0, "rgba(56,189,248,0)");
      trail.addColorStop(1, "rgba(255,255,255,0.92)");
      ctx.strokeStyle = trail;
      ctx.lineWidth = 3.2;
      ctx.beginPath();
      ctx.moveTo(-22, 0);
      ctx.lineTo(-7, 0);
      ctx.stroke();
    }

    ctx.beginPath();
    ctx.arc(0, 0, 12, 0, Math.PI * 2);
    ctx.fillStyle = "rgba(56, 189, 248, 0.32)";
    ctx.fill();

    const s = 1.18;
    ctx.beginPath();
    ctx.moveTo(11.5 * s, 0);
    ctx.quadraticCurveTo(7.5 * s, -1.8 * s, 3.6 * s, -1.9 * s);
    ctx.lineTo(-2.2 * s, -10.2 * s);
    ctx.lineTo(-4.8 * s, -10.2 * s);
    ctx.lineTo(-1.8 * s, -1.9 * s);
    ctx.lineTo(-7.6 * s, -1.3 * s);
    ctx.lineTo(-10.2 * s, -4.6 * s);
    ctx.lineTo(-11.8 * s, -4.6 * s);
    ctx.lineTo(-10.2 * s, 0);
    ctx.lineTo(-11.8 * s, 4.6 * s);
    ctx.lineTo(-10.2 * s, 4.6 * s);
    ctx.lineTo(-7.6 * s, 1.3 * s);
    ctx.lineTo(-1.8 * s, 1.9 * s);
    ctx.lineTo(-4.8 * s, 10.2 * s);
    ctx.lineTo(-2.2 * s, 10.2 * s);
    ctx.lineTo(3.6 * s, 1.9 * s);
    ctx.quadraticCurveTo(7.5 * s, 1.8 * s, 11.5 * s, 0);
    ctx.closePath();
    ctx.fillStyle = "#ffffff";
    ctx.fill();
    ctx.strokeStyle = "#0284c7";
    ctx.lineWidth = 1.1;
    ctx.stroke();

    ctx.restore();
  }
}

/* ==========================================================================
   3. API CLIENT & MAIN APPLICATION CONTROLLER
   ========================================================================== */
class GatewayHubWebApp {
  constructor() {
    this.lang = localStorage.getItem("gh_lang") === "sk" ? "sk" : "en";
    document.documentElement.lang = this.lang;
    this.airports = [];
    this.selectedAirport = localStorage.getItem("gh_airport") || "LZIB";
    this.flights = [];
    this.stats = null;
    this.currentFlightUid = localStorage.getItem("gh_flight_uid") || "";
    // Older versions filled the favourites with 5 demo flights: drop those once.
    if (localStorage.getItem("gh_saved_v") !== "2") {
      localStorage.removeItem("gh_saved");
      localStorage.setItem("gh_saved_v", "2");
    }
    this.savedUids = new Set(JSON.parse(localStorage.getItem("gh_saved") || "[]"));

    this.activeView = "home";
    this.favExpanded = false;
    this.homeSearchQuery = "";

    this.boardDir = "departure";
    this.boardSearchQuery = "";
    this.boardOnlySaved = false;

    this.trackerAirportMode = false;
    this.trackerActiveZone = "gate";

    this.floors = [];
    this.places = [];
    this.activeFloorId = "f1";
    this.poiCat = "all";
    this.termScale = 0; // 0 = whole floor fits in the panel (see _termFitScale)
    this.pickingLocation = false;
    this.userLocation = { placeId: "f1:33_counter_e" };
    this.wheelchair = false;
    this.currentRoute = null;

    this.aiBoundFlightId = null;
    this.aiProvider = localStorage.getItem("gh_ai_provider") || "";

    this.homeMap = new DarkFlightMapCanvas($("#home-flight-canvas"));
    this.trackerMap = new DarkFlightMapCanvas($("#tracker-flight-canvas"));
  }

  t() {
    return I18N[this.lang] || I18N.en;
  }

  statusLabel(flight) {
    const key = flight.eval.statusKey;
    return this.t().status[key] || flight.eval.statusText;
  }

  setLanguage(lang) {
    this.lang = lang === "sk" ? "sk" : "en";
    localStorage.setItem("gh_lang", this.lang);
    document.documentElement.lang = this.lang;
    this.applyTranslations();
    this.renderAll();
    this._renderFloorButtons();
    this._renderSuggestions();
    this._checkHealth();
    if (this.onLanguageChange) this.onLanguageChange();
  }

  applyTranslations() {
    const dict = this.t();
    $$("[data-i18n]").forEach((el) => {
      const k = el.getAttribute("data-i18n");
      if (typeof dict[k] === "string") el.textContent = dict[k];
    });
    $("#home-fav-search").placeholder = dict.search_fav_placeholder;
    $("#flights-search-input").placeholder = dict.search_all_placeholder;
    $("#ai-chat-input").placeholder = dict.ai_placeholder;
    $$("#lang-switcher button").forEach((b) => {
      b.classList.toggle("active", b.dataset.lang === this.lang);
    });
  }

  async apiGet(path) {
    const res = await fetch(path);
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      const msg = data?.detail?.message || data?.detail || `HTTP ${res.status}`;
      const err = new Error(msg);
      err.code = data?.detail?.code;
      throw err;
    }
    return data;
  }

  async apiPost(path, body = {}) {
    const res = await fetch(path, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      const msg = data?.detail?.message || data?.detail || `HTTP ${res.status}`;
      const err = new Error(msg);
      err.code = data?.detail?.code;
      throw err;
    }
    return data;
  }

  toast(msg) {
    const el = $("#app-toast");
    el.textContent = msg;
    el.classList.remove("hidden");
    clearTimeout(this._toastTimer);
    this._toastTimer = setTimeout(() => el.classList.add("hidden"), 2600);
  }

  async init() {
    this._bindEvents();
    this.applyTranslations();
    await this._loadStaticTerminalAndInfo();
    await this._loadLlmProviders();
    await this._loadAirports();
    await this.loadBoardForAirport(this.selectedAirport);
    this._checkHealth();
    this._initChatGreeting();

    setInterval(() => this._refreshUiLiveTick(), 5000);
    setInterval(() => this._pollLiveAdsb(), 20000);
  }

  _bindEvents() {
    $("#main-nav").addEventListener("click", (e) => {
      const btn = e.target.closest("[data-view]");
      if (btn) this.switchView(btn.dataset.view);
    });

    $("#lang-switcher").addEventListener("click", (e) => {
      const b = e.target.closest("[data-lang]");
      if (b) {
        this.setLanguage(b.dataset.lang);
        this.toast(b.dataset.lang === "sk" ? "Jazyk prepnutý na slovenčinu" : "Language switched to English");
      }
    });

    $("#global-airport-select").addEventListener("change", (e) => {
      this.selectAirportHub(e.target.value);
    });
    $("#flights-hub-select").addEventListener("change", (e) => {
      this.selectAirportHub(e.target.value);
    });
    $("#mobile-airport-select")?.addEventListener("change", (e) => {
      this.selectAirportHub(e.target.value);
    });

    $("#wheelchair-btn").addEventListener("click", () => {
      this.wheelchair = !this.wheelchair;
      $("#wheelchair-btn").classList.toggle("active", this.wheelchair);
      this.toast(
        this.lang === "sk"
          ? (this.wheelchair ? "Bezbariérové trasy zapnuté (prednosť majú výťahy)" : "Späť na bežné trasy")
          : (this.wheelchair ? "Step-free accessible routing enabled" : "Standard routing enabled")
      );
    });

    $("#refresh-board-btn").addEventListener("click", async () => {
      this.toast(this.lang === "sk" ? `Obnovujem ${this.selectedAirport}…` : `Refreshing ${this.selectedAirport}…`);
      try {
        await this.apiPost(`/api/flights/refresh?airport=${encodeURIComponent(this.selectedAirport)}&source=auto`);
        await this.loadBoardForAirport(this.selectedAirport);
        this.toast(this.lang === "sk" ? `Tabuľa ${this.selectedAirport} obnovená` : `${this.selectedAirport} board updated`);
      } catch (err) {
        this.toast(`Error: ${err.message}`);
      }
    });

    $("#settings-toggle-btn").addEventListener("click", () => {
      $("#settings-popover").classList.toggle("hidden");
    });
    $("#close-settings-btn").addEventListener("click", () => {
      $("#settings-popover").classList.add("hidden");
    });
    $("#account-toggle-btn").addEventListener("click", () => {
      this.boardOnlySaved = true;
      $("#flights-saved-only-btn").classList.add("active");
      this.switchView("flights");
    });

    $("#home-fav-search").addEventListener("input", (e) => {
      this.homeSearchQuery = e.target.value;
      $("#home-search-clear").classList.toggle("hidden", !this.homeSearchQuery);
      this.renderHomeFavourites();
    });
    $("#home-search-clear").addEventListener("click", () => {
      this.homeSearchQuery = "";
      $("#home-fav-search").value = "";
      $("#home-search-clear").classList.add("hidden");
      this.renderHomeFavourites();
    });
    $("#home-search-form").addEventListener("submit", (e) => {
      e.preventDefault();
      this.redirectToFlightsSearch(this.homeSearchQuery.trim());
    });

    $("#fav-expand-btn").addEventListener("click", () => {
      this.favExpanded = !this.favExpanded;
      this.renderHomeFavourites();
    });

    $("#bento-map-btn").addEventListener("click", () => {
      this.poiCat = "all";
      this.switchView("map");
    });
    $("#bento-security-btn").addEventListener("click", () => {
      this.poiCat = "needs";
      this.switchView("map");
    });
    $("#bento-food-btn").addEventListener("click", () => {
      this.poiCat = "food";
      this.switchView("map");
    });
    $("#bento-ai-btn").addEventListener("click", () => {
      const f = this.getCurrentFlight();
      if (f) this.aiBoundFlightId = f.flightId;
      this.switchView("ai");
    });

    $("#open-full-tracker-btn").addEventListener("click", () => this.switchView("tracker"));
    $("#home-map-pin-btn").addEventListener("click", () => {
      this.homeMap.fitRoute("route");
      this.homeMap.triggerPreviewSweep();
    });
    $("#home-see-all-deps").addEventListener("click", () => {
      this.boardDir = "departure";
      this.switchView("flights");
    });

    $("#tracker-back-btn").addEventListener("click", () => this.switchView("home"));
    $("#tracker-flight-selector-btn").addEventListener("click", () => {
      $("#tracker-flight-dropdown").classList.toggle("hidden");
    });
    $("#tracker-chat-btn").addEventListener("click", () => {
      const f = this.getCurrentFlight();
      if (f) this.aiBoundFlightId = f.flightId;
      this.switchView("ai");
    });
    $("#tracker-bookmark-btn").addEventListener("click", () => {
      const f = this.getCurrentFlight();
      if (f) this.toggleSaveFlight(f.uid);
    });

    $("#tracker-pin-btn").addEventListener("click", () => {
      if (this.trackerAirportMode) this.setTrackerAirportMode(false);
      this.trackerMap.fitRoute("route");
      this.trackerMap.triggerPreviewSweep();
    });

    $("#tracker-burger-btn").addEventListener("click", () => {
      this.setTrackerAirportMode(!this.trackerAirportMode);
    });

    $("#tracker-zone-carousel").addEventListener("click", (e) => {
      const btn = e.target.closest("[data-zone]");
      if (!btn) return;
      this.trackerActiveZone = btn.dataset.zone;
      $$("#tracker-zone-carousel button").forEach((b) => b.classList.toggle("active", b === btn));
      this.renderInlineTrackerTerminal();
    });

    $("#card-departure").addEventListener("click", () => {
      this.setTrackerAirportMode(false);
      this.trackerMap.fitRoute("origin");
    });
    $("#card-arrival").addEventListener("click", () => {
      this.setTrackerAirportMode(false);
      this.trackerMap.fitRoute("dest");
    });

    $("#flights-search-input").addEventListener("input", (e) => {
      this.boardSearchQuery = e.target.value;
      $("#flights-search-clear").classList.toggle("hidden", !this.boardSearchQuery);
      this.renderFlightsBoard();
    });
    $("#flights-search-clear").addEventListener("click", () => {
      this.boardSearchQuery = "";
      $("#flights-search-input").value = "";
      $("#flights-search-clear").classList.add("hidden");
      this.renderFlightsBoard();
    });
    $("#flights-saved-only-btn").addEventListener("click", () => {
      this.boardOnlySaved = !this.boardOnlySaved;
      $("#flights-saved-only-btn").classList.toggle("active", this.boardOnlySaved);
      this.renderFlightsBoard();
    });
    $("#flights-dir-chips").addEventListener("click", (e) => {
      const btn = e.target.closest("[data-dir]");
      if (!btn) return;
      this.boardDir = btn.dataset.dir;
      $$("#flights-dir-chips button").forEach((b) => b.classList.toggle("active", b === btn));
      this.renderFlightsBoard();
    });

    $("#poi-category-chips").addEventListener("click", (e) => {
      const btn = e.target.closest("[data-cat]");
      if (!btn) return;
      this.poiCat = btn.dataset.cat;
      $$("#poi-category-chips button").forEach((b) => b.classList.toggle("active", b === btn));
      this.renderTerminalMap();
    });
    $("#term-zoom-in").addEventListener("click", () => {
      this.termScale = Math.min(TERM_MAX_SCALE, (this.currentTermScale || this.termScale) * 1.25);
      this.renderTerminalMap();
    });
    this._bindTerminalPinch();
    // the plan fills the panel height, so refit it when the window / phone orientation changes
    let resizeTimer = 0;
    window.addEventListener("resize", () => {
      clearTimeout(resizeTimer);
      resizeTimer = setTimeout(() => { if (this.activeView === "map") this.renderTerminalMap(); }, 150);
    });
    $("#term-zoom-out").addEventListener("click", () => {
      this.termScale = (this.currentTermScale || this.termScale) / 1.25; // never below "whole floor"
      this.renderTerminalMap();
    });
    $("#term-pick-loc").addEventListener("click", () => {
      this.pickingLocation = !this.pickingLocation;
      $("#term-pick-loc").classList.toggle("active", this.pickingLocation);
      $("#terminal-canvas").classList.toggle("picking", this.pickingLocation);
    });
    $("#terminal-canvas").addEventListener("click", (e) => {
      if (!this.pickingLocation) return;
      const rect = $("#terminal-canvas").getBoundingClientRect();
      const x = Math.round((e.clientX - rect.left) / this.currentTermScale);
      const y = Math.round((e.clientY - rect.top) / this.currentTermScale);
      this.userLocation = { floor: this.activeFloorId, x, y };
      this.pickingLocation = false;
      $("#term-pick-loc").classList.remove("active");
      $("#terminal-canvas").classList.remove("picking");
      this.renderTerminalMap();
      this.toast(this.lang === "sk" ? "Vaša poloha na mape bola aktualizovaná" : "Your map position has been updated");
    });
    $("#route-from-select").addEventListener("change", (e) => {
      if (e.target.value) this.userLocation = { placeId: e.target.value };
      this.renderTerminalMap();
    });
    $("#user-location-select").addEventListener("change", (e) => {
      if (e.target.value) {
        this.userLocation = { placeId: e.target.value };
        $("#route-from-select").value = e.target.value;
        this.renderTerminalMap();
      }
    });
    $("#terminal-route-form").addEventListener("submit", (e) => {
      e.preventDefault();
      const toId = $("#route-to-select").value;
      const via = $$(".via-checks input:checked").map((i) => i.value);
      this.buildTerminalRoute(toId, via);
    });

    $("#ai-detach-btn").addEventListener("click", () => {
      this.aiBoundFlightId = null;
      this.renderAiBoundBanner();
    });
    $("#ai-provider-select")?.addEventListener("change", (e) => {
      this.aiProvider = e.target.value;
      localStorage.setItem("gh_ai_provider", this.aiProvider);
      const label = e.target.options[e.target.selectedIndex]?.text || this.aiProvider;
      this.toast(`AI: ${label}`);
    });
    $("#ai-chat-form").addEventListener("submit", (e) => {
      e.preventDefault();
      const txt = $("#ai-chat-input").value.trim();
      if (txt) this.sendChatMessage(txt);
    });
  }

  async _loadLlmProviders() {
    const sel = $("#ai-provider-select");
    if (!sel) return;
    try {
      const data = await this.apiGet("/api/llm/providers");
      const list = data.providers || [];
      if (!list.length) return;
      sel.innerHTML = list
        .map((p) => `<option value="${esc(p.id)}">${esc(p.label)}</option>`)
        .join("");
      const validSaved = list.some((p) => p.id === this.aiProvider);
      this.aiProvider = validSaved ? this.aiProvider : (data.active || list[0].id);
      sel.value = this.aiProvider;
    } catch (_) {
      // This server has one AI (set in .env) and no /api/llm/providers: never send ai_provider,
      // the /api/chat endpoint rejects unknown fields.
      sel.innerHTML = `<option value="">Default Server AI</option>`;
      this.aiProvider = "";
      localStorage.removeItem("gh_ai_provider");
    }
  }

  async _loadAirports() {
    try {
      this.airports = await this.apiGet("/api/airports");
    } catch (_) {
      // This server serves one airport (GATEWAY_AIRPORT) and has no /api/airports: take it from /api/health.
      const KNOWN = {
        LZIB: { icao: "LZIB", iata: "BTS", city: "Bratislava", name: "Bratislava Airport", timezone: "Europe/Bratislava", lat: 48.1702, lon: 17.2127 },
        EKCH: { icao: "EKCH", iata: "CPH", city: "Copenhagen", name: "Copenhagen Airport", timezone: "Europe/Copenhagen", lat: 55.6181, lon: 12.6561 },
      };
      let icao = "LZIB";
      try { icao = ((await this.apiGet("/api/health")).airport || icao).toUpperCase(); } catch (_) {}
      this.airports = [KNOWN[icao] || { ...KNOWN.LZIB, icao, iata: icao.slice(1), city: icao, name: icao }];
    }
    if (!this.airports.some((a) => a.icao === this.selectedAirport)) {
      const def = this.airports.find((a) => a.is_default) || this.airports[0];
      this.selectedAirport = def.icao;
      localStorage.setItem("gh_airport", def.icao);
    }
    const optsHtml = this.airports
      .map((a) => `<option value="${esc(a.icao)}">${esc(a.icao)} • ${esc(a.city)} (${esc(a.iata)})</option>`)
      .join("");
    $("#global-airport-select").innerHTML = optsHtml;
    $("#flights-hub-select").innerHTML = optsHtml;
    if ($("#mobile-airport-select")) $("#mobile-airport-select").innerHTML = optsHtml;
    $("#global-airport-select").value = this.selectedAirport;
    $("#flights-hub-select").value = this.selectedAirport;
    if ($("#mobile-airport-select")) $("#mobile-airport-select").value = this.selectedAirport;

    $("#settings-hub-pills").innerHTML = this.airports
      .map((a) => `<button class="hub-pill ${a.icao === this.selectedAirport ? "active" : ""}" data-hub="${esc(a.icao)}">${esc(a.iata)} (${esc(a.icao)})</button>`)
      .join("");
    $("#settings-hub-pills").onclick = (e) => {
      const b = e.target.closest("[data-hub]");
      if (b) {
        this.selectAirportHub(b.dataset.hub);
        $("#settings-popover").classList.add("hidden");
      }
    };
  }

  _renderFloorButtons() {
    if (!this.floors.length) return;
    const dict = this.t();
    $("#floor-tabs").innerHTML = this.floors
      .map((f) => `<button data-floor="${esc(f.id)}" class="${f.id === this.activeFloorId ? "active" : ""}">${esc(dict.floor_n(f.level_index + 1))}</button>`)
      .join("");
    $("#floor-tabs").onclick = (e) => {
      const b = e.target.closest("[data-floor]");
      if (b) {
        this.activeFloorId = b.dataset.floor;
        this.renderTerminalMap();
        this._scrollToRoute();
      }
    };
  }

  /** Smallest zoom of the floor plan: the whole floor fits in the map panel (this is also the start view).
   *  Zoom in with +, or with two fingers on a phone. */
  _termFitScale(floor) {
    const vp = $("#terminal-viewport");
    const w = vp && vp.clientWidth > 50 ? vp.clientWidth : 600;
    const h = vp && vp.clientHeight > 50 ? vp.clientHeight : 440;
    return Math.min(w / floor.width_px, h / floor.height_px);
  }

  /** Wide floors leave an empty band above and below the plan: make the panel only as tall as the
   *  whole-floor view needs (but at least 240px, so there is room to zoom in). */
  _fitTerminalPanel(floor) {
    const vp = $("#terminal-viewport");
    if (!vp) return;
    vp.style.height = "";                       // back to the CSS height to measure it
    const cssH = vp.clientHeight;
    if (cssH < 50) return;                      // view hidden
    const needH = Math.ceil(floor.height_px * (vp.clientWidth / floor.width_px)) + 2;
    if (needH < cssH) vp.style.height = `${Math.max(240, needH)}px`;
  }

  /** Two-finger pinch on the floor plan. One finger keeps the normal scrolling of the plan. */
  _bindTerminalPinch() {
    const vp = $("#terminal-viewport");
    const canvas = $("#terminal-canvas");
    let pinch = null;
    const two = (e) => {
      const [a, b] = e.touches;
      return { mx: (a.clientX + b.clientX) / 2, my: (a.clientY + b.clientY) / 2,
               dist: Math.hypot(a.clientX - b.clientX, a.clientY - b.clientY) };
    };
    vp.addEventListener("touchstart", (e) => {
      if (e.touches.length !== 2) return;
      const t = two(e);
      const rect = vp.getBoundingClientRect();
      const k = this.currentTermScale || this.termScale;
      pinch = { dist: t.dist, scale: k,
                // plan coordinates (unscaled pixels) under the fingers
                px: (vp.scrollLeft + t.mx - rect.left - canvas.offsetLeft) / k,
                py: (vp.scrollTop + t.my - rect.top - canvas.offsetTop) / k };
    }, { passive: true });
    vp.addEventListener("touchmove", (e) => {
      if (!pinch || e.touches.length !== 2) return;
      e.preventDefault();
      const floor = this.floors.find((f) => f.id === this.activeFloorId) || this.floors[0];
      if (!floor) return;
      const t = two(e);
      const fit = this._termFitScale(floor);
      const k = Math.max(fit, Math.min(TERM_MAX_SCALE, pinch.scale * t.dist / pinch.dist));
      this.termScale = k;
      this.currentTermScale = k;
      // resize only (the pins are drawn in plan coordinates, so they scale with the canvas)
      canvas.style.width = `${Math.round(floor.width_px * k)}px`;
      canvas.style.height = `${Math.round(floor.height_px * k)}px`;
      const rect = vp.getBoundingClientRect();
      vp.scrollLeft = pinch.px * k + canvas.offsetLeft - (t.mx - rect.left);
      vp.scrollTop = pinch.py * k + canvas.offsetTop - (t.my - rect.top);
    }, { passive: false });
    const end = (e) => {
      if (e.touches.length >= 2 || !pinch) return;
      pinch = null;
      // redraw so the pins get their normal on-screen size for the new zoom
      const left = vp.scrollLeft, top = vp.scrollTop;
      this.renderTerminalMap();
      vp.scrollLeft = left; vp.scrollTop = top;
    };
    vp.addEventListener("touchend", end);
    vp.addEventListener("touchcancel", end);
  }

  /** Scroll the floor plan so the route part on the shown floor is in view (the plan is wider than the panel). */
  _scrollToRoute() {
    const vp = $("#terminal-viewport");
    const pts = (this.currentRoute?.legs || [])
      .filter((l) => l.floor_id === this.activeFloorId)
      .flatMap((l) => l.points);
    if (!vp || !pts.length) return;
    const xs = pts.map((p) => p[0]);
    const ys = pts.map((p) => p[1]);
    const k = this.currentTermScale || this.termScale;
    const cx = ((Math.min(...xs) + Math.max(...xs)) / 2) * k + $("#terminal-canvas").offsetLeft;
    const cy = ((Math.min(...ys) + Math.max(...ys)) / 2) * k + $("#terminal-canvas").offsetTop;
    vp.scrollTo({ left: Math.max(0, cx - vp.clientWidth / 2), top: Math.max(0, cy - vp.clientHeight / 2), behavior: "smooth" });
  }

  async _loadStaticTerminalAndInfo() {
    try {
      const [airportData, allPlaces, infoTopics] = await Promise.all([
        this.apiGet("/api/airport"),
        this.apiGet("/api/places"),
        this.apiGet("/api/info"),
      ]);
      this.floors = (airportData.floors || []).sort((a, b) => a.level_index - b.level_index);
      this.places = allPlaces || [];
      if (this.floors.length) this.activeFloorId = this.floors[0].id;
      this._renderFloorButtons();

      const routable = this.places.filter((p) => p.routable && !["elevator", "stairs_or_escalator"].includes(p.category));
      const groupedHtml = this._groupPlacesOptions(routable);
      $("#route-from-select").innerHTML = groupedHtml;
      $("#route-to-select").innerHTML = groupedHtml;
      $("#user-location-select").innerHTML = groupedHtml;
      $("#route-from-select").value = "f1:33_counter_e";
      $("#user-location-select").value = "f1:33_counter_e";

      $("#official-info-list").innerHTML = (infoTopics || [])
        .map((t) => `<details class="info-topic-item">
          <summary>${esc(t.title)}</summary>
          <p>${esc(t.text)}</p>
          ${t.sources?.length ? `<div class="chat-sources">${t.sources.map((s) => s.url ? `<a href="${esc(s.url)}" target="_blank" rel="noopener">${esc(s.title)}</a>` : esc(s.title)).join(" · ")}</div>` : ""}
        </details>`)
        .join("");

      this.renderTerminalMap();
    } catch (err) {
      console.warn("Terminal data load error:", err);
    }
  }

  _groupPlacesOptions(places) {
    const byFloor = {};
    places.forEach((p) => (byFloor[p.floor_id] ||= []).push(p));
    return Object.entries(byFloor)
      .map(([fid, list]) => {
        const floor = this.floors.find((x) => x.id === fid);
        const label = floor ? `${this.t().floor_n(floor.level_index + 1)} — ${floor.name}` : fid;
        const opts = list
          .sort((a, b) => a.name.localeCompare(b.name, "en"))
          .map((p) => `<option value="${esc(p.id)}">${esc(p.name)}</option>`)
          .join("");
        return `<optgroup label="${esc(label)}">${opts}</optgroup>`;
      })
      .join("");
  }

  async _checkHealth() {
    try {
      const h = await this.apiGet("/api/health");
      const aiTxt = h.llm_ready
        ? (this.lang === "sk" ? `Pripravené (${h.model})` : `Ready (${h.model})`)
        : (this.lang === "sk" ? "Offline (tabule fungujú)" : "Offline (boards active)");
      $("#settings-health-line").textContent = `Live • ${h.airport} (${h.flights} flights) • AI: ${aiTxt}`;
    } catch (_) {
      $("#settings-health-line").textContent = "Cannot reach /api/health";
    }
  }

  async selectAirportHub(icao) {
    this.selectedAirport = icao;
    localStorage.setItem("gh_airport", icao);
    $("#global-airport-select").value = icao;
    $("#flights-hub-select").value = icao;
    if ($("#mobile-airport-select")) $("#mobile-airport-select").value = icao;
    $$("#settings-hub-pills .hub-pill").forEach((b) => b.classList.toggle("active", b.dataset.hub === icao));
    await this.loadBoardForAirport(icao);
    this.toast(this.lang === "sk" ? `Letisko prepnuté: ${icao}` : `Switched airport: ${icao}`);
  }

  async loadBoardForAirport(icao) {
    $("#sidebar-source-meta").textContent = this.lang === "sk" ? `Načítavam ${icao}…` : `Loading ${icao}…`;
    const hub = this.airports.find((a) => a.icao === icao) || {
      icao, iata: icao.slice(0, 3), city: icao, timezone: "Europe/Bratislava", lat: 48.1702, lon: 17.2127,
    };

    try {
      const [rawFlights, stats] = await Promise.all([
        this.apiGet(`/api/flights?airport=${encodeURIComponent(icao)}`),
        this.apiGet(`/api/flights/stats?airport=${encodeURIComponent(icao)}`),
      ]);
      this.stats = stats;
      this.flights = rawFlights.map((f, idx) => this._normalizeFlight(f, hub, idx));
      $("#sidebar-source-meta").textContent = `Live • ${stats.source || "Gateway Server"}`;

      if (!this.flights.some((f) => f.uid === this.currentFlightUid)) {
        const deps = this.flights.filter((f) => f.direction === "departure");
        const hero =
          deps.find((f) => ["Boarding", "Gate Closed", "In Flight"].includes(f.eval.statusKey)) ||
          deps.find((f) => f.eval.state === "START" && f.eval.statusKey !== "Cancelled") ||
          this.flights[0];
        if (hero) this.currentFlightUid = hero.uid;
      }

      // No demo favourites: the list starts empty, the passenger saves flights with the bookmark button.

      this.renderAll();
      this._pollLiveAdsb();
    } catch (err) {
      $("#sidebar-source-meta").textContent = `Offline: ${err.message}`;
      this.toast(`Server error: ${err.message}`);
    }
  }

  _normalizeFlight(raw, hub, idx) {
    const dir = raw.type === "arrival" ? "arrival" : "departure";
    const tz = hub.timezone || "Europe/Bratislava";
    const fmtHhMm = (iso) => {
      if (!iso) return null;
      const d = new Date(iso);
      return Number.isNaN(d.getTime())
        ? null
        : d.toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit", hour12: false, timeZone: tz });
    };

    const origLat = raw.origin_lat ?? (dir === "departure" ? hub.lat : 50.0379);
    const origLon = raw.origin_lon ?? (dir === "departure" ? hub.lon : 8.5622);
    const destLat = raw.destination_lat ?? (dir === "arrival" ? hub.lat : 50.0379);
    const destLon = raw.destination_lon ?? (dir === "arrival" ? hub.lon : 8.5622);
    const distKm = Math.max(40, Math.round(FlightGeo.haversineKm({ lat: origLat, lon: origLon }, { lat: destLat, lon: destLon })));
    const spec = FlightGeo.pickAircraftSpec(distKm, raw.flight_id);
    const estDurMin = Math.max(35, Math.round((distKm / spec.speedKmh) * 60 + 22));
    const expDate = raw.expected ? new Date(raw.expected) : new Date(raw.scheduled);
    // Real flight time when the server knows the landing (OpenSky); otherwise an estimate from the distance.
    const realMin = dir === "departure" && raw.arrives_at ? Math.round((new Date(raw.arrives_at) - expDate) / 60000) : 0;
    const durationMin = Math.max(30, raw.duration_minutes || (realMin > 0 ? realMin : estDurMin));

    const depDate = dir === "departure" ? expDate : new Date(expDate.getTime() - durationMin * 60000);
    const arrDate = dir === "departure" ? new Date(expDate.getTime() + durationMin * 60000) : expDate;

    const depTime = fmtHhMm(depDate.toISOString()) || "12:00";
    const arrTime = fmtHhMm(arrDate.toISOString()) || "14:00";
    const boardingTime = fmtHhMm(raw.boarding_start) || fmtHhMm(new Date(depDate.getTime() - 40 * 60000).toISOString()) || "11:20";

    const origIata = (raw.origin_iata || (dir === "departure" ? hub.iata : raw.origin.slice(0, 3))).toUpperCase();
    const destIata = (raw.destination_iata || (dir === "arrival" ? hub.iata : raw.destination.slice(0, 3))).toUpperCase();
    const gateClean = (raw.gate || raw.belt || "—").replace(/^Gate\s+/i, "").replace(/^Belt\s+/i, "").trim() || "—";

    const h = Math.floor(durationMin / 60);
    const m = durationMin % 60;
    const durText = h > 0 ? `${h}h ${m}m` : `${m}m flight`;
    const delayMin = Math.max(0, raw.delay_minutes || 0);

    const fObj = {
      uid: `${hub.icao}_${dir}_${raw.flight_id}`,
      hubIcao: hub.icao,
      hubIata: hub.iata,
      flightId: raw.flight_id,
      direction: dir,
      code: `${origIata}-${destIata}`,
      originIata: origIata,
      destIata: destIata,
      originCity: raw.origin || hub.city,
      destCity: raw.destination || "Destination",
      airline: raw.airline || "Airline",
      depTime,
      arrTime,
      boardingTime,
      durationMin,
      durText,
      depMs: depDate.getTime(),
      delayMin,
      delayLabel: raw.status === "cancelled" ? "Cancelled" : delayMin > 0 ? `+${delayMin}m delay` : durText,
      isDelayed: delayMin > 0 || raw.status === "delayed" || raw.status === "cancelled",
      gate: gateClean,
      gatePlaceId: raw.gate_place_id || raw.belt_place_id || null,
      icao24: raw.icao24 || "",
      originLat: origLat,
      originLon: origLon,
      destLat: destLat,
      destLon: destLon,
      distKm,
      aircraftModel: spec.model,
      cruiseSpeedKmh: spec.speedKmh,
      cruiseAltM: spec.altM,
      timezone: tz,
      tzShort: tz.includes("London") ? "GMT" : tz.includes("Athens") ? "EET" : "CET",
      rawStatus: raw.status || "on_time",
      liveStatus: Boolean(raw.live_status),
      secWait: `${((idx * 3 + raw.flight_id.length) % 7) + 4} min`,
    };
    fObj.eval = FlightGeo.evaluateLiveFlight(fObj);
    return fObj;
  }

  _refreshUiLiveTick() {
    if (!this.flights.length) return;
    this.flights.forEach((f) => {
      f.eval = FlightGeo.evaluateLiveFlight(f);
    });
    if (this.activeView === "home") {
      this.renderHomeHero();
      this.renderHomeFavourites();
    } else if (this.activeView === "tracker") {
      this.renderTrackerInfoCards();
    }
  }

  async _pollLiveAdsb() {
    const f = this.getCurrentFlight();
    if (!f || !f.icao24) return;
    try {
      const state = await this.apiGet(`/api/opensky/state/${encodeURIComponent(f.icao24)}`);
      if (state && state.latitude != null && state.longitude != null) {
        this.homeMap.liveAdsb = state;
        this.trackerMap.liveAdsb = state;
      }
    } catch (_) {}
  }

  getCurrentFlight() {
    return this.flights.find((f) => f.uid === this.currentFlightUid) || this.flights[0] || null;
  }

  selectFlight(uid, openTracker = true) {
    this.currentFlightUid = uid;
    localStorage.setItem("gh_flight_uid", uid);
    $("#tracker-flight-dropdown").classList.add("hidden");
    this.setTrackerAirportMode(false);
    this.renderAll();
    if (openTracker) this.switchView("tracker");
  }

  toggleSaveFlight(uid) {
    if (this.savedUids.has(uid)) this.savedUids.delete(uid);
    else this.savedUids.add(uid);
    this._persistSaved();
    this.renderAll();
  }

  _persistSaved() {
    localStorage.setItem("gh_saved", JSON.stringify(Array.from(this.savedUids)));
  }

  redirectToFlightsSearch(query) {
    this.boardSearchQuery = query;
    this.boardOnlySaved = false;
    $("#flights-saved-only-btn").classList.remove("active");
    $("#flights-search-input").value = query;
    $("#flights-search-clear").classList.toggle("hidden", !query);
    this.boardDir = query ? "all" : "departure";
    $$("#flights-dir-chips button").forEach((b) => b.classList.toggle("active", b.dataset.dir === this.boardDir));
    this.switchView("flights");
    if (query) $("#flights-search-input").focus();
  }

  switchView(viewName) {
    this.activeView = viewName;
    $$(".view").forEach((v) => v.classList.toggle("active", v.id === `view-${viewName}`));
    $$("#main-nav .nav-btn").forEach((b) => b.classList.toggle("active", b.dataset.view === viewName));

    const dict = this.t();
    const titles = {
      home: "GatewayHub",
      tracker: dict.nav_card,
      flights: `${dict.nav_flights} (${this.selectedAirport})`,
      map: dict.nav_map,
      ai: dict.nav_ai,
    };
    $("#page-heading").textContent = titles[viewName] || "GatewayHub";

    const f = this.getCurrentFlight();
    if (viewName === "home" && f) {
      requestAnimationFrame(() => {
        this.homeMap.setFlight(f, false);
        this.homeMap.fitRoute("route");
      });
    } else if (viewName === "tracker" && f) {
      requestAnimationFrame(() => {
        this.trackerMap.setFlight(f, true);
        this.trackerMap.fitRoute("route");
      });
      this.renderTrackerView();
    } else if (viewName === "flights") {
      this.renderFlightsBoard();
    } else if (viewName === "map") {
      this.renderTerminalMap();
    } else if (viewName === "ai") {
      this.renderAiBoundBanner();
    }
  }

  renderAll() {
    const activeHubUids = new Set(this.flights.map((f) => f.uid));
    const savedInHubCount = Array.from(this.savedUids).filter((id) => activeHubUids.has(id)).length;
    $("#header-saved-count").textContent = String(savedInHubCount);

    const f = this.getCurrentFlight();
    if (f) {
      this.homeMap.setFlight(f, false);
      this.trackerMap.setFlight(f, false);
    }

    this.renderHomeHero();
    this.renderHomeFavourites();
    this.renderHomeMiniBoard();
    this.renderTrackerView();
    this.renderFlightsBoard();
    this.renderAiBoundBanner();
  }

  /* ------------------------------------------------------------------ HOME */
  renderHomeHero() {
    const f = this.getCurrentFlight();
    if (!f) return;
    const dict = this.t();

    const statusCol =
      f.eval.pillClass === "green" ? "#009e1b" : f.eval.pillClass === "orange" ? "#c25e00" : "#0866d6";

    $("#home-hero-card").innerHTML = `
      <div class="hero-top-row">
        <div class="hero-title-group">
          <span>${esc(dict.upcoming_flight)}</span>
          <span class="hero-flight-no">• ${esc(f.flightId)}</span>
        </div>
        <div class="hero-status-group">
          <span class="hero-status-text" style="color:${statusCol}">${esc(this.statusLabel(f))}</span>
          <button type="button" class="hero-chat-mini" id="hero-inline-chat-btn" title="${esc(dict.nav_ai)}">${SVG_CHAT}</button>
        </div>
      </div>
      <div class="hero-inner-pill" id="hero-open-tracker-pill">
        <div class="hero-endpoint">
          <div class="time">${esc(f.depTime)}</div>
          <div class="iata">${esc(f.originIata)}</div>
          <div class="city">${esc(f.originCity)}</div>
        </div>
        <div class="hero-mid-track">
          <div class="track-dashed-line">${SVG_PLANE}</div>
          <div class="hero-airline">${esc(f.airline)}</div>
          <div class="hero-dur">${esc(f.delayLabel)}</div>
        </div>
        <div class="hero-endpoint right">
          <div class="time">${esc(f.arrTime)}</div>
          <div class="iata">${esc(f.destIata)}</div>
          <div class="city">${esc(f.destCity)}</div>
        </div>
      </div>
      <div class="hero-facts-row">
        <div class="fact-chip">${esc(f.aircraftModel)}</div>
        <div class="fact-chip">${f.distKm} km • Gate ${esc(f.gate)}</div>
        <div class="fact-chip">${esc(dict.boarding_at)} ${esc(f.boardingTime)}</div>
      </div>
    `;

    $("#hero-open-tracker-pill").onclick = () => this.switchView("tracker");
    $("#hero-inline-chat-btn").onclick = () => {
      this.aiBoundFlightId = f.flightId;
      this.switchView("ai");
    };

    $("#home-radar-title").textContent = `${f.originCity} (${f.originIata}) → ${f.destCity} (${f.destIata})`;
    $("#bento-map-kicker").textContent = `${f.hubIcao} • Terminal`;
    $("#bento-map-sub").textContent = `Gate ${f.gate} • Walk route`;
    $("#bento-sec-wait").textContent = f.secWait;
    $("#bento-sec-sub").textContent = `${dict.boarding_at} ${f.boardingTime}`;
    $("#bento-food-sub").textContent = `Near Gate ${f.gate} • Wi-Fi & Cafés`;
    $("#bento-ai-sub").textContent = `${f.code} • ${dict.bento_ai_kicker}`;
  }

  renderHomeFavourites() {
    const dict = this.t();
    const savedFlights = this.flights.filter((f) => this.savedUids.has(f.uid));
    const q = this.homeSearchQuery.trim().toLowerCase();
    const filtered = q
      ? savedFlights.filter((f) =>
          [f.code, f.flightId, f.originCity, f.destCity, f.airline, f.originIata, f.destIata]
            .some((v) => v.toLowerCase().includes(q))
        )
      : savedFlights;

    $("#fav-card-title").textContent = q ? `${dict.fav_matching} "${this.homeSearchQuery.trim()}":` : dict.fav_title;
    $("#fav-card-count").textContent = q ? `${filtered.length}/${savedFlights.length}` : `${savedFlights.length} ${dict.saved_count_suffix}`;

    const listEl = $("#home-fav-list");
    const expandBtn = $("#fav-expand-btn");

    if (!filtered.length) {
      expandBtn.classList.add("hidden");
      listEl.innerHTML = `
        <div class="fav-empty-box">
          <div>${esc(q ? dict.no_fav_match : dict.no_fav_yet)}</div>
          <button type="button" id="fav-search-all-btn">${esc(dict.search_all_cta)}</button>
        </div>
      `;
      $("#fav-search-all-btn").onclick = () => this.redirectToFlightsSearch(this.homeSearchQuery.trim());
      return;
    }

    const visible = q || this.favExpanded ? filtered : filtered.slice(0, 3);
    listEl.innerHTML = visible
      .map((f) => {
        const col = f.eval.pillClass === "green" ? "#009e1b" : f.eval.pillClass === "orange" ? "#b85d00" : "#0866d6";
        return `<div class="fav-row-pill" data-uid="${esc(f.uid)}">
          <div class="fav-ep"><div class="t">${esc(f.depTime)}</div><div class="c">${esc(f.originIata)}</div></div>
          <div class="fav-mid">
            <div class="fav-dots"></div>
            <div class="fav-status" style="color:${col}">${esc(f.flightId)} • ${esc(this.statusLabel(f))}</div>
          </div>
          <div class="fav-ep right"><div class="t">${esc(f.arrTime)}</div><div class="c">${esc(f.destIata)}</div></div>
        </div>`;
      })
      .join("");

    listEl.onclick = (e) => {
      const row = e.target.closest("[data-uid]");
      if (row) this.selectFlight(row.dataset.uid, true);
    };

    if (!q && filtered.length > 3) {
      expandBtn.classList.remove("hidden");
      expandBtn.textContent = this.favExpanded ? dict.show_less : dict.and_more(filtered.length - 3);
    } else {
      expandBtn.classList.add("hidden");
    }
  }

  renderHomeMiniBoard() {
    const deps = this.flights.filter((f) => f.direction === "departure").slice(0, 12);
    $("#home-mini-board").innerHTML = deps
      .map((f) => `<div class="mini-dep-row" data-uid="${esc(f.uid)}">
        <span class="m-time">${esc(f.depTime)}</span>
        <span class="m-id">${esc(f.flightId)}</span>
        <span class="m-city">${esc(f.destCity)} (${esc(f.destIata)})</span>
        <span class="m-gate">Gate ${esc(f.gate)}</span>
        <span class="status-pill ${f.eval.pillClass}">${esc(this.statusLabel(f))}</span>
      </div>`)
      .join("");
    $("#home-mini-board").onclick = (e) => {
      const r = e.target.closest("[data-uid]");
      if (r) this.selectFlight(r.dataset.uid, true);
    };
  }

  /* --------------------------------------------------------------- TRACKER */
  setTrackerAirportMode(enabled) {
    this.trackerAirportMode = enabled;
    $("#tracker-zone-carousel").classList.toggle("hidden", !enabled);
    $("#tracker-terminal-layer").classList.toggle("hidden", !enabled);
    $("#tracker-burger-btn").classList.toggle("active", enabled);
    if (enabled) this.renderInlineTrackerTerminal();
  }

  async renderInlineTrackerTerminal() {
    const f = this.getCurrentFlight();
    if (!f || !this.floors.length) return;
    const dict = this.t();
    const hudFn = dict.zone_hud[this.trackerActiveZone];
    $("#inline-zone-hud").textContent = hudFn ? hudFn(f) : dict.nav_map;

    let targetPlace = null;
    if (this.trackerActiveZone === "gate" && f.gatePlaceId) {
      targetPlace = this.places.find((p) => p.id === f.gatePlaceId);
    } else if (this.trackerActiveZone === "security") {
      targetPlace = this.places.find((p) => p.category === "security" || p.name.toLowerCase().includes("security"));
    } else if (this.trackerActiveZone === "help") {
      targetPlace = this.places.find((p) => p.category === "info" || p.name.toLowerCase().includes("info"));
    } else {
      targetPlace = this.places.find((p) => p.id === "f1:33_counter_e") || this.places[0];
    }

    const floorId = targetPlace?.floor_id || (this.trackerActiveZone === "gate" ? "f3" : "f1");
    const floor = this.floors.find((x) => x.id === floorId) || this.floors[0];
    $("#inline-terminal-img").src = floor.image_url;
    $("#inline-terminal-svg").setAttribute("viewBox", `0 0 ${floor.width_px} ${floor.height_px}`);

    let svgHtml = "";
    if (targetPlace && targetPlace.routable && targetPlace.id !== "f1:33_counter_e") {
      try {
        const route = await this.apiGet(
          `/api/route?to=${encodeURIComponent(targetPlace.id)}&from_place=f1:33_counter_e&accessible=${this.wheelchair}`
        );
        const leg = route.legs.find((l) => l.floor_id === floor.id) || route.legs[route.legs.length - 1];
        if (leg) {
          const shownFloor = this.floors.find((x) => x.id === leg.floor_id) || floor;
          $("#inline-terminal-img").src = shownFloor.image_url;
          $("#inline-terminal-svg").setAttribute("viewBox", `0 0 ${shownFloor.width_px} ${shownFloor.height_px}`);
          svgHtml += `<polyline points="${leg.points.map((p) => p.join(",")).join(" ")}" fill="none" stroke="#0a84ff" stroke-width="14" stroke-linecap="round" stroke-linejoin="round"/>`;
          const [ex, ey] = leg.points[leg.points.length - 1];
          svgHtml += `<circle cx="${ex}" cy="${ey}" r="22" fill="#f59e0b" stroke="#fff" stroke-width="6"/>`;
        }
      } catch (_) {
        if (targetPlace.x != null) {
          svgHtml += `<circle cx="${targetPlace.x}" cy="${targetPlace.y}" r="24" fill="#0a84ff" stroke="#fff" stroke-width="6"/>`;
        }
      }
    } else if (targetPlace && targetPlace.x != null) {
      svgHtml += `<circle cx="${targetPlace.x}" cy="${targetPlace.y}" r="24" fill="#0a84ff" stroke="#fff" stroke-width="6"/>`;
    }
    $("#inline-terminal-svg").innerHTML = svgHtml;
  }

  renderTrackerView() {
    const f = this.getCurrentFlight();
    if (!f) return;
    const dict = this.t();

    $("#tracker-pill-meta").textContent = `${f.hubIcao} • ${f.flightId}`;
    $("#tracker-pill-code").textContent = f.code;
    $("#tracker-bookmark-btn").classList.toggle("saved", this.savedUids.has(f.uid));

    $("#tracker-flight-dropdown").innerHTML =
      this.flights.slice(0, 25).map((item) => `
        <button class="dd-flight-item ${item.uid === f.uid ? "active" : ""}" data-uid="${esc(item.uid)}">
          <span><b>${esc(item.code)}</b> • ${esc(item.flightId)} (${esc(item.airline)})</span>
          <span>${esc(item.depTime)}</span>
        </button>
      `).join("") +
      `<button class="dd-flight-item" id="dd-open-all-flights" style="justify-content:center;color:#60a5fa;font-weight:700">${esc(dict.open_all_flights)}</button>`;

    $("#tracker-flight-dropdown").onclick = (e) => {
      if (e.target.closest("#dd-open-all-flights")) {
        $("#tracker-flight-dropdown").classList.add("hidden");
        this.switchView("flights");
        return;
      }
      const item = e.target.closest("[data-uid]");
      if (item) this.selectFlight(item.dataset.uid, false);
    };

    this.renderTrackerInfoCards();
  }

  renderTrackerInfoCards() {
    const f = this.getCurrentFlight();
    if (!f) return;
    const dict = this.t();

    $("#tr-dep-time").textContent = f.depTime;
    $("#tr-delay-info").textContent = f.delayLabel;
    $("#tr-gate-num").textContent = f.gate;
    $("#tr-arr-time").textContent = f.arrTime;
    $("#tr-tz-label").textContent = f.tzShort;
    $("#tr-provider").textContent = f.airline;
    $("#tr-status").textContent = this.statusLabel(f);
    $("#tr-status").style.color =
      f.eval.pillClass === "green" ? "#009e1b" : f.eval.pillClass === "orange" ? "#c96400" : "#0a84ff";

    $("#tracker-telemetry-box").innerHTML = `
      <div style="display:flex;justify-content:space-between;align-items:center;gap:10px">
        <div>
          <div style="font-size:15px;font-weight:700">${esc(f.originCity)} (${esc(f.originIata)}) → ${esc(f.destCity)} (${esc(f.destIata)})</div>
          <div style="font-size:12px;color:var(--text-muted);margin-top:2px">${esc(f.aircraftModel)} • ${esc(dict.boarding_at)} ${esc(f.boardingTime)}</div>
        </div>
        ${f.gatePlaceId ? `<button class="pill-outline-btn" id="tr-build-gate-route">${esc(dict.route_to_gate(f.gate))}</button>` : ""}
      </div>
      <div class="tel-grid">
        <div class="tel-stat"><div class="k">${esc(dict.distance)}</div><div class="v">${f.distKm} km</div></div>
        <div class="tel-stat"><div class="k">${esc(dict.cruise_speed)}</div><div class="v">${f.cruiseSpeedKmh} km/h</div></div>
        <div class="tel-stat"><div class="k">${esc(dict.altitude)}</div><div class="v">${f.cruiseAltM} m</div></div>
      </div>
    `;
    $("#tr-build-gate-route")?.addEventListener("click", () => {
      this.switchView("map");
      this.buildTerminalRoute(f.gatePlaceId, []);
    });
  }

  /* --------------------------------------------------------- FLIGHTS BOARD */
  renderFlightsBoard() {
    const dict = this.t();
    const depsCount = this.flights.filter((f) => f.direction === "departure").length;
    const arrsCount = this.flights.filter((f) => f.direction === "arrival").length;
    $("#chip-dep").textContent = `${dict.departures} (${depsCount})`;
    $("#chip-arr").textContent = `${dict.arrivals} (${arrsCount})`;
    $("#chip-all").textContent = `${dict.all} (${this.flights.length})`;

    const q = this.boardSearchQuery.trim().toLowerCase();
    const filtered = this.flights.filter((f) => {
      if (this.boardOnlySaved && !this.savedUids.has(f.uid)) return false;
      if (this.boardDir !== "all" && f.direction !== this.boardDir) return false;
      if (!q) return true;
      return [f.code, f.flightId, f.airline, f.originCity, f.destCity, f.originIata, f.destIata, f.icao24]
        .some((v) => (v || "").toLowerCase().includes(q));
    });

    const container = $("#flights-board-list");
    if (!filtered.length) {
      container.innerHTML = `<p class="muted-note" style="grid-column:1/-1;text-align:center;padding:36px">${esc(dict.no_flights_found)}</p>`;
      return;
    }

    container.innerHTML = filtered
      .map((f, idx) => {
        const isSel = f.uid === this.currentFlightUid;
        const isSaved = this.savedUids.has(f.uid);
        const pPct = Math.round(f.eval.progress * 100);
        const markerHtml = f.eval.state === "PLANE"
          ? `<span class="fbc-plane" style="left:${Math.max(8, Math.min(92, pPct))}%">${SVG_PLANE}</span>`
          : `<span class="fbc-dot" style="left:${f.eval.state === "END" ? "96%" : "4%"}"></span>`;

        return `<div class="flight-board-card ${isSel ? "selected" : ""}" data-uid="${esc(f.uid)}" style="animation-delay:${Math.min(idx, 12) * 24}ms">
          <div class="fbc-top">
            <div class="fbc-left">
              <span class="dir-tag ${f.direction === "departure" ? "dep" : "arr"}">${f.direction === "departure" ? "DEP" : "ARR"}</span>
              <span class="fbc-code">${esc(f.code)}</span>
              <span class="fbc-airline">${esc(f.airline)} • ${esc(f.flightId)}</span>
            </div>
            <div class="fbc-right">
              <span class="status-pill ${f.eval.pillClass}">${esc(this.statusLabel(f))}</span>
              <button type="button" class="save-star-btn ${isSaved ? "saved" : ""}" data-save="${esc(f.uid)}" title="Save">${SVG_BOOKMARK(isSaved)}</button>
            </div>
          </div>
          <div class="fbc-track-pill">
            <span>${esc(f.depTime)}</span>
            <div class="fbc-track-bar">${markerHtml}</div>
            <span>${esc(f.arrTime)}</span>
          </div>
          <div class="fbc-bottom">
            <span>${esc(f.originCity)} (${esc(f.originIata)}) → ${esc(f.destCity)} (${esc(f.destIata)})</span>
            <span class="fbc-gate-meta ${f.isDelayed ? "delayed" : ""}">Gate ${esc(f.gate)} • ${esc(f.delayLabel)}</span>
          </div>
        </div>`;
      })
      .join("");

    container.onclick = (e) => {
      const saveBtn = e.target.closest("[data-save]");
      if (saveBtn) {
        e.stopPropagation();
        this.toggleSaveFlight(saveBtn.dataset.save);
        return;
      }
      const card = e.target.closest("[data-uid]");
      if (card) this.selectFlight(card.dataset.uid, true);
    };
  }

  /* ---------------------------------------------------------- TERMINAL MAP */
  renderTerminalMap() {
    if (!this.floors.length) return;
    const floor = this.floors.find((f) => f.id === this.activeFloorId) || this.floors[0];

    $$("#floor-tabs button").forEach((b) => {
      b.classList.toggle("active", b.dataset.floor === floor.id);
      b.classList.toggle("has-route", Boolean(this.currentRoute && this.currentRoute.floors.includes(b.dataset.floor)));
    });

    $("#terminal-floor-img").src = floor.image_url;
    $("#terminal-floor-svg").setAttribute("viewBox", `0 0 ${floor.width_px} ${floor.height_px}`);

    this._fitTerminalPanel(floor);
    const fit = this._termFitScale(floor);
    this.currentTermScale = Math.max(fit, this.termScale);
    $("#terminal-canvas").style.width = `${Math.round(floor.width_px * this.currentTermScale)}px`;
    $("#terminal-canvas").style.height = `${Math.round(floor.height_px * this.currentTermScale)}px`;

    let svg = "";
    // pin size in plan pixels, but never smaller than ~10 screen pixels when the whole floor is shown
    const r = Math.max(11, floor.height_px / 44, 7 / this.currentTermScale);

    const matchCat = (cat) => {
      if (this.poiCat === "all") return true;
      if (this.poiCat === "gate") return cat === "gate";
      if (this.poiCat === "food") return ["cafe", "restaurant", "bar", "shop"].includes(cat);
      if (this.poiCat === "needs") return ["toilet", "atm", "security", "info", "baggage_belt"].includes(cat);
      return true;
    };

    this.places
      .filter((p) => p.floor_id === floor.id && p.x != null && p.y != null && !["elevator", "stairs_or_escalator"].includes(p.category) && matchCat(p.category))
      .forEach((p) => {
        const col = p.category === "gate" ? "#38bdf8" : ["cafe", "restaurant", "bar"].includes(p.category) ? "#f59e0b" : "#a855f7";
        svg += `<g class="poi-pin" data-place="${esc(p.id)}" style="cursor:pointer">
          <circle cx="${p.x}" cy="${p.y}" r="${r * 0.78}" fill="${col}" stroke="#0b101b" stroke-width="3" opacity="0.9"/>
        </g>`;
      });

    if (this.currentRoute) {
      this.currentRoute.legs
        .filter((l) => l.floor_id === floor.id)
        .forEach((leg) => {
          svg += `<polyline points="${leg.points.map((p) => p.join(",")).join(" ")}" fill="none" stroke="#f97316" stroke-width="${r * 0.72}" stroke-linecap="round" stroke-linejoin="round"/>`;
          const [sx, sy] = leg.points[0];
          const [ex, ey] = leg.points[leg.points.length - 1];
          svg += `<circle cx="${sx}" cy="${sy}" r="${r}" fill="#fff" stroke="#f97316" stroke-width="${r * 0.45}"/>`;
          svg += `<circle cx="${ex}" cy="${ey}" r="${r * 1.15}" fill="#f97316" stroke="#fff" stroke-width="4"/>`;
        });
    }

    if (this.userLocation.floor === floor.id && this.userLocation.x != null) {
      svg += `<circle cx="${this.userLocation.x}" cy="${this.userLocation.y}" r="${r}" fill="#0a84ff" stroke="#fff" stroke-width="4"/>`;
    }

    $("#terminal-floor-svg").innerHTML = svg;
    $("#terminal-floor-svg").onclick = (e) => {
      const g = e.target.closest("[data-place]");
      if (g) {
        $("#route-to-select").value = g.dataset.place;
        this.buildTerminalRoute(g.dataset.place, []);
      }
    };
  }

  async buildTerminalRoute(toPlaceId, via = []) {
    if (!toPlaceId) return;
    const dict = this.t();
    $("#route-to-select").value = toPlaceId;
    const startParams = this.userLocation.placeId
      ? { from_place: this.userLocation.placeId }
      : { floor: this.userLocation.floor, x: this.userLocation.x, y: this.userLocation.y };

    const qs = new URLSearchParams({
      to: toPlaceId,
      via: via.join(","),
      accessible: String(this.wheelchair),
      ...startParams,
    });

    $("#terminal-route-output").innerHTML = `<p class="muted-note">${esc(dict.building_route)}</p>`;
    try {
      const route = await this.apiGet(`/api/route?${qs}`);
      this.currentRoute = route;
      this.activeFloorId = route.legs[0]?.floor_id || this.activeFloorId;
      this.renderTerminalMap();
      this._scrollToRoute();

      const stepsHtml = route.legs.map((leg) => `<li>${esc(this._formatRouteStep(leg))}</li>`).join("");
      const visitedHtml = route.visited_places?.length
        ? `<p class="muted-note">${esc(dict.stops_along)} <b>${route.visited_places.map((p) => esc(p.name)).join(", ")}</b></p>`
        : "";
      $("#terminal-route-output").innerHTML = `
        <div style="font-size:15px;font-weight:700;color:#fff">${esc(dict.route_header)} ${esc(route.destination.name)}</div>
        ${visitedHtml}
        <ol class="route-steps-list">${stepsHtml}</ol>
        ${route.warnings?.length ? `<p class="muted-note" style="color:#fbbf24;display:flex;align-items:center;gap:6px">${SVG_ALERT} <span>${route.warnings.map(esc).join("; ")}</span></p>` : ""}
      `;
    } catch (err) {
      this.currentRoute = null;
      this.renderTerminalMap();
      $("#terminal-route-output").innerHTML = `<p class="muted-note" style="color:#f87171">${esc(dict.route_failed)} ${esc(err.message)}</p>`;
    }
  }

  _formatRouteStep(leg) {
    const dict = this.t();
    const ins = leg.instruction || {};
    const floor = this.floors.find((f) => f.id === leg.floor_id);
    const fName = floor ? dict.floor_n(floor.level_index + 1) : leg.floor_id;
    if (ins.arrive_by) return dict.step_arrive(fName, ins.from_connector, ins.target);
    if (ins.then_floor) {
      const nextF = this.floors.find((f) => f.id === ins.then_floor);
      const nextLabel = nextF ? dict.floor_n(nextF.level_index + 1) : ins.then_floor;
      const conn = ins.connector === "elevator" ? dict.conn_elevator : dict.conn_stairs;
      return dict.step_transfer(fName, ins.target, conn, nextLabel);
    }
    return dict.step_walk(fName, ins.target);
  }

  /* ---------------------------------------------------------------- AI CHAT */
  _renderSuggestions() {
    $("#ai-suggestions").innerHTML = this.t().ai_suggestions.map((s) => `<button type="button">${esc(s)}</button>`).join("");
    $("#ai-suggestions").onclick = (e) => {
      if (e.target.tagName === "BUTTON") this.sendChatMessage(e.target.textContent);
    };
  }

  _initChatGreeting() {
    this._renderSuggestions();
    this._appendChatMsg("bot", esc(this.t().ai_greeting));
  }

  renderAiBoundBanner() {
    const banner = $("#ai-bound-banner");
    if (!this.aiBoundFlightId) {
      banner.classList.add("hidden");
      return;
    }
    const f = this.flights.find((x) => x.flightId === this.aiBoundFlightId);
    banner.classList.remove("hidden");
    $("#ai-bound-text").textContent = f
      ? `Flight Context: ${f.flightId} (${f.code} • Gate ${f.gate} • ${f.depTime})`
      : `Flight Context: ${this.aiBoundFlightId}`;
  }

  _appendChatMsg(role, html, extraClass = "") {
    const div = document.createElement("div");
    div.className = `chat-msg ${role} ${extraClass}`;
    div.innerHTML = html;
    const log = $("#ai-chat-log");
    log.appendChild(div);
    log.scrollTop = log.scrollHeight;
    return div;
  }

  async sendChatMessage(text) {
    const dict = this.t();
    $("#ai-chat-input").value = "";
    this._appendChatMsg("user", esc(text));
    const pending = this._appendChatMsg("bot", esc(dict.ai_thinking));

    const context = { needs: this.wheelchair ? ["wheelchair"] : [] };
    const activeFlightId = this.aiBoundFlightId || this.getCurrentFlight()?.flightId;
    if (activeFlightId) context.flight_id = activeFlightId;
    if (this.userLocation.placeId) context.location_place_id = this.userLocation.placeId;
    else if (this.userLocation.floor) {
      Object.assign(context, { floor_id: this.userLocation.floor, x: this.userLocation.x, y: this.userLocation.y });
    }

    try {
      const payload = { message: text, context };
      if (this.aiProvider) payload.ai_provider = this.aiProvider;
      const reply = await this.apiPost("/api/chat", payload);
      pending.remove();
      let html = esc(reply.reply_text || "");
      const acts = [];
      if (reply.flight) {
        acts.push(`<button data-chat-flight="${esc(reply.flight.flight_id)}">${SVG_TICKET} <span>${esc(dict.ai_open_flight(reply.flight.flight_id))}</span></button>`);
      }
      if (reply.routes?.length) {
        acts.push(`<button data-chat-route="1">${SVG_MAP} <span>${esc(dict.ai_show_route)}</span></button>`);
      }
      if (acts.length) html += `<div class="chat-actions">${acts.join("")}</div>`;
      if (reply.sources?.length) {
        html += `<div class="chat-sources">${esc(dict.ai_sources)} ${reply.sources
          .map((s) => (s.url ? `<a href="${esc(s.url)}" target="_blank" rel="noopener">${esc(s.title)}</a>` : esc(s.title)))
          .join(" · ")}</div>`;
      }
      const msgEl = this._appendChatMsg("bot", html);
      msgEl.querySelector("[data-chat-flight]")?.addEventListener("click", (ev) => {
        const fid = ev.currentTarget.dataset.chatFlight;
        const found = this.flights.find((x) => x.flightId.toLowerCase() === fid.toLowerCase());
        if (found) this.selectFlight(found.uid, true);
      });
      msgEl.querySelector("[data-chat-route]")?.addEventListener("click", () => {
        const lastRoute = reply.routes[reply.routes.length - 1];
        this.currentRoute = lastRoute;
        this.activeFloorId = lastRoute.legs[0]?.floor_id || this.activeFloorId;
        this.switchView("map");
      });
    } catch (err) {
      pending.remove();
      const friendly = err.code === "llm_unavailable" ? dict.ai_offline : `Error: ${err.message}`;
      this._appendChatMsg("bot", esc(friendly), "error");
    }
  }
}

/**
 * Help button: the passenger picks a reason and calls a staff member.
 * The request goes to /api/help; staff handle it on the /staff page. While a request is open,
 * its status is polled so the passenger sees "staff on the way".
 */
class HelpWidget {
  constructor(app) {
    this.app = app;
    this.reasons = [];
    this.reason = null;
    this.requestId = localStorage.getItem("gh_help_id") || null;
    this.lastStatus = null;
    this.timer = 0;

    $("#help-fab").addEventListener("click", () => this.open());
    $("#help-close").addEventListener("click", () => this.close());
    $("#help-overlay").addEventListener("click", (e) => { if (e.target.id === "help-overlay") this.close(); });
    document.addEventListener("keydown", (e) => { if (e.key === "Escape") this.close(); });
    $("#help-reasons").addEventListener("click", (e) => {
      const b = e.target.closest("[data-reason]");
      if (b) this.pick(b.dataset.reason);
    });
    $("#help-form").addEventListener("submit", (e) => { e.preventDefault(); this.send(); });
    $("#help-cancel").addEventListener("click", () => this.cancel());
    $("#help-new").addEventListener("click", () => this.forget(true));

    app.onLanguageChange = () => this.translate();
    this.translate();
    this.loadReasons();
    if (this.requestId) this.poll();
  }

  /** Texts of the help button and window in the current app language (English / Slovak). */
  get tx() {
    return this.app.t().help || I18N.en.help;
  }

  translate() {
    const t = this.tx;
    $("#help-fab span").textContent = t.fab;
    $("#help-title").textContent = t.title;
    $("#help-emergency").innerHTML = t.emergency;
    $("#help-note").placeholder = t.note;
    $("#help-where-label").textContent = t.where;
    $("#help-flight-label").textContent = t.flight;
    $("#help-hint").textContent = t.hint;
    $("#help-send").textContent = t.send;
    $("#help-cancel").textContent = t.cancel;
    $("#help-new").textContent = t.again;
    this.renderReasons();
    if (!$("#help-form").classList.contains("hidden")) this.showForm();
    if (this.lastReq) this.render(this.lastReq);
  }

  reasonTitle(r) {
    return this.tx.reasons?.[r.id] || r.title;
  }

  async loadReasons() {
    try {
      this.reasons = await this.app.apiGet("/api/help/reasons");
    } catch (_) {
      this.reasons = [];
    }
    this.renderReasons();
  }

  renderReasons() {
    $("#help-reasons").innerHTML = this.reasons.map((r) => `
      <button type="button" class="help-reason ${r.urgent ? "urgent" : ""} ${r.id === this.reason ? "active" : ""}" data-reason="${esc(r.id)}">${esc(this.reasonTitle(r))}</button>
    `).join("") || `<p class="muted-note">${esc(this.tx.unavailable)}</p>`;
  }

  open() {
    $("#help-overlay").classList.remove("hidden");
    if (this.requestId) {
      this.showStatus();
    } else {
      this.showForm();
    }
  }

  close() {
    $("#help-overlay").classList.add("hidden");
  }

  pick(id) {
    this.reason = id;
    $$("#help-reasons .help-reason").forEach((b) => b.classList.toggle("active", b.dataset.reason === id));
    $("#help-emergency").classList.toggle("hidden", id !== "medical");
    $("#help-send").disabled = false;
  }

  /** What we will send as the passenger's position and flight. */
  context() {
    const loc = this.app.userLocation || {};
    const f = this.app.getCurrentFlight();
    const ctx = { flight_id: f?.flightId || null, flight_code: f?.code ? `${f.code}${f.flightId ? ` (${f.flightId})` : ""}` : null };
    let where = this.tx.not_set;
    if (loc.placeId) {
      ctx.place_id = loc.placeId;
      where = this.app.places.find((p) => p.id === loc.placeId)?.name || loc.placeId;
    } else if (loc.floor && loc.x != null) {
      Object.assign(ctx, { floor_id: loc.floor, x: loc.x, y: loc.y });
      where = this.tx.map_point(loc.floor);
    }
    return { ctx, where, flight: ctx.flight_code || this.tx.none };
  }

  showForm() {
    $("#help-form").classList.remove("hidden");
    $("#help-status").classList.add("hidden");
    $("#help-sub").textContent = this.tx.what;
    const { where, flight } = this.context();
    $("#help-where-text").textContent = where;
    $("#help-flight-text").textContent = flight;
  }

  async send() {
    if (!this.reason) return;
    const btn = $("#help-send");
    btn.disabled = true;
    btn.textContent = this.tx.sending;
    try {
      const req = await this.app.apiPost("/api/help", { reason: this.reason, note: $("#help-note").value, ...this.context().ctx });
      this.requestId = req.id;
      localStorage.setItem("gh_help_id", req.id);
      $("#help-note").value = "";
      this.render(req);
      this.showStatus();
      this.schedule();
    } catch (err) {
      this.app.toast(this.tx.failed(err.message));
      btn.disabled = false;
    } finally {
      btn.textContent = this.tx.send;
    }
  }

  showStatus() {
    $("#help-form").classList.add("hidden");
    $("#help-status").classList.remove("hidden");
    $("#help-sub").textContent = this.requestId ? this.tx.request_n(this.requestId) : "";
  }

  render(req) {
    this.lastReq = req;
    const state = this.tx.states[req.status] || ["⏳", req.status, ""];
    const view = [state[0], state[1], typeof state[2] === "function" ? state[2](req.staff) : state[2]];
    $("#help-status-icon").textContent = view[0];
    $("#help-status-title").textContent = view[1];
    $("#help-status-text").textContent = view[2];
    $("#help-status-meta").textContent = `${this.reasonTitle({ id: req.reason, title: req.reason_title })} • ${req.location_text}`;
    const open = req.status === "new" || req.status === "accepted";
    $("#help-cancel").classList.toggle("hidden", !open);
    $("#help-new").classList.toggle("hidden", open);
    $("#help-fab-dot").classList.toggle("hidden", !open);
    $("#help-fab").classList.toggle("active", open);
    if (this.lastStatus && this.lastStatus !== req.status && req.status === "accepted") {
      this.app.toast(view[2]);
      if (navigator.vibrate) navigator.vibrate([200, 100, 200]);
    }
    this.lastStatus = req.status;
  }

  async poll() {
    if (!this.requestId) return;
    try {
      const req = await this.app.apiGet(`/api/help/${encodeURIComponent(this.requestId)}`);
      this.render(req);
      if (req.status === "new" || req.status === "accepted") this.schedule();
    } catch (err) {
      if (err.code === "not_found") this.forget(false);
      else this.schedule();
    }
  }

  schedule() {
    clearTimeout(this.timer);
    this.timer = setTimeout(() => this.poll(), 5000);
  }

  async cancel() {
    if (!this.requestId) return;
    try {
      this.render(await this.app.apiPost(`/api/help/${encodeURIComponent(this.requestId)}/cancel`));
    } catch (err) {
      this.app.toast(err.message);
      this.poll();
    }
  }

  /** Drop the finished request; optionally go straight to a new one. */
  forget(showForm) {
    clearTimeout(this.timer);
    this.requestId = null;
    this.lastStatus = null;
    this.lastReq = null;
    localStorage.removeItem("gh_help_id");
    $("#help-fab-dot").classList.add("hidden");
    $("#help-fab").classList.remove("active");
    this.reason = null;
    $$("#help-reasons .help-reason").forEach((b) => b.classList.remove("active"));
    $("#help-emergency").classList.add("hidden");
    $("#help-send").disabled = true;
    if (showForm) this.showForm();
  }
}

window.addEventListener("DOMContentLoaded", () => {
  const app = new GatewayHubWebApp();
  app.init();
  new HelpWidget(app);
});
