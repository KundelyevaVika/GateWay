/* Gateway web client. Talks only to /api; holds no airport logic of its own. */
"use strict";

const STATUS = {
  on_time: "По расписанию", delayed: "Задержан", boarding: "Посадка", gate_closed: "Выход закрыт",
  departed: "Вылетел", cancelled: "Отменён", landed: "Приземлился", approaching: "Заходит на посадку",
};
const CONNECTOR = { elevator: "на лифте", stairs_or_escalator: "по лестнице / эскалатору" };
const SUGGESTIONS = [
  "Где мой гейт и когда посадка?",
  "Есть ли в аэропорту аптека?",
  "Мой рейс отменили, я на коляске. Что делать?",
  "Можно ли пронести воду через досмотр?",
  "Как добраться до центра города?",
];

const $ = (sel) => document.querySelector(sel);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const hhmm = (iso) => iso ? new Date(iso).toLocaleTimeString("ru-RU", { hour: "2-digit", minute: "2-digit", timeZone: "Europe/Bratislava" }) : "—";

/* ---------------------------------------------------------------- API client */
class Api {
  async get(path) { return this._send(path); }
  async post(path, body) {
    return this._send(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body ?? {}) });
  }
  async _send(path, options) {
    const res = await fetch(path, options);
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      const detail = data.detail || {};
      const err = new Error(detail.message || (typeof detail === "string" ? detail : `HTTP ${res.status}`));
      err.code = detail.code; err.status = res.status;
      throw err;
    }
    return data;
  }
}

/* ------------------------------------------------- passenger state (per device) */
class Store {
  constructor() {
    this.state = { flightId: null, location: { placeId: "f1:33_counter_e" }, wheelchair: false };
    try { Object.assign(this.state, JSON.parse(localStorage.getItem("gateway") || "{}")); } catch (_) { /* storage off */ }
    this.listeners = [];
  }
  set(patch) {
    Object.assign(this.state, patch);
    try { localStorage.setItem("gateway", JSON.stringify(this.state)); } catch (_) { /* ignore */ }
    this.listeners.forEach((fn) => fn(this.state));
  }
  onChange(fn) { this.listeners.push(fn); }
  /** Context the assistant receives with each message. */
  context() {
    const s = this.state, ctx = { needs: s.wheelchair ? ["wheelchair"] : [] };
    if (s.flightId) ctx.flight_id = s.flightId;
    if (s.location.placeId) ctx.location_place_id = s.location.placeId;
    else if (s.location.floor) Object.assign(ctx, { floor_id: s.location.floor, x: s.location.x, y: s.location.y });
    return ctx;
  }
  routeStart() {
    const l = this.state.location;
    return l.placeId ? { from_place: l.placeId } : { floor: l.floor, x: l.x, y: l.y };
  }
}

/* ------------------------------------------------------------------- map view */
class MapView {
  constructor(app) {
    this.app = app; this.floors = []; this.floor = null; this.route = null; this.scale = 0.5; this.picking = false;
    $("#zoom-in").onclick = () => this.zoom(1.3);
    $("#zoom-out").onclick = () => this.zoom(1 / 1.3);
    $("#pick-here").onclick = () => this.togglePick();
    $("#map-canvas").addEventListener("click", (e) => this.onMapClick(e));
    $("#route-form").addEventListener("submit", (e) => { e.preventDefault(); this.buildFromForm(); });
  }
  init(floors, places) {
    this.floors = floors.sort((a, b) => a.level_index - b.level_index);
    $("#floor-tabs").innerHTML = this.floors.map((f) => `<button data-floor="${f.id}">Этаж ${f.level_index + 1}</button>`).join("");
    $("#floor-tabs").onclick = (e) => { const b = e.target.closest("button"); if (b) this.show(b.dataset.floor); };
    const options = places.filter((p) => p.routable && !["elevator", "stairs_or_escalator"].includes(p.category))
      .sort((a, b) => a.floor_id.localeCompare(b.floor_id) || a.name.localeCompare(b.name, "ru"));
    $("#route-to").innerHTML = this.groupOptions(options);
    this.show(this.floors[0].id);
  }
  groupOptions(places) {
    const byFloor = {};
    places.forEach((p) => (byFloor[p.floor_id] ||= []).push(p));
    return Object.entries(byFloor).map(([floor, list]) =>
      `<optgroup label="${esc(this.floorName(floor))}">${list.map((p) => `<option value="${esc(p.id)}">${esc(p.name)}</option>`).join("")}</optgroup>`).join("");
  }
  floorName(id) { const f = this.floors.find((x) => x.id === id); return f ? f.name : id; }
  floorShort(id) { const f = this.floors.find((x) => x.id === id); return f ? `этаж ${f.level_index + 1}` : id; }

  show(floorId) {
    this.floor = this.floors.find((f) => f.id === floorId);
    document.querySelectorAll("#floor-tabs button").forEach((b) => {
      b.classList.toggle("on", b.dataset.floor === floorId);
      b.classList.toggle("has-route", !!this.route && this.route.floors.includes(b.dataset.floor));
    });
    $("#map-image").src = this.floor.image_url;
    $("#map-overlay").setAttribute("viewBox", `0 0 ${this.floor.width_px} ${this.floor.height_px}`);
    this.applyScale(); this.draw();
    const leg = this.route && this.route.legs.find((l) => l.floor_id === floorId);
    if (leg) requestAnimationFrame(() => this.scrollTo(leg.points[Math.floor(leg.points.length / 2)]));
  }
  zoom(k) { this.scale = Math.min(1.5, Math.max(0.25, this.scale * k)); this.applyScale(); }
  applyScale() {
    const fit = 260 / this.floor.height_px;
    const s = Math.max(this.scale, fit);
    $("#map-canvas").style.width = `${this.floor.width_px * s}px`;
    $("#map-canvas").style.height = `${this.floor.height_px * s}px`;
    this.currentScale = s;
  }
  togglePick() {
    this.picking = !this.picking;
    $("#pick-here").classList.toggle("on", this.picking);
    $("#map-canvas").classList.toggle("picking", this.picking);
  }
  onMapClick(e) {
    if (!this.picking) return;
    const rect = $("#map-canvas").getBoundingClientRect();
    const x = Math.round((e.clientX - rect.left) / this.currentScale), y = Math.round((e.clientY - rect.top) / this.currentScale);
    this.app.store.set({ location: { floor: this.floor.id, x, y } });
    this.togglePick(); this.draw();
  }
  draw() {
    if (!this.floor) return;
    const svg = $("#map-overlay"); let html = "";
    const r = Math.max(10, this.floor.height_px / 40);
    if (this.route) {
      this.route.legs.filter((l) => l.floor_id === this.floor.id).forEach((leg) => {
        html += `<polyline points="${leg.points.map((p) => p.join(",")).join(" ")}" fill="none" stroke="var(--route)" stroke-width="${r * 0.7}" stroke-linecap="round" stroke-linejoin="round" opacity=".9"/>`;
        const [sx, sy] = leg.points[0], [ex, ey] = leg.points[leg.points.length - 1];
        html += `<circle cx="${sx}" cy="${sy}" r="${r}" fill="#fff" stroke="var(--route)" stroke-width="${r / 2}"/>`;
        html += `<circle cx="${ex}" cy="${ey}" r="${r * 1.2}" fill="var(--route)"/>`;
      });
    }
    const loc = this.app.store.state.location;
    if (loc.floor === this.floor.id) html += `<circle cx="${loc.x}" cy="${loc.y}" r="${r}" fill="#1d6fe8" stroke="#fff" stroke-width="${r / 3}"/>`;
    svg.innerHTML = html;
  }
  async buildFromForm() {
    const via = [...document.querySelectorAll(".via input:checked")].map((i) => i.value);
    await this.buildRoute($("#route-to").value, via);
  }
  async buildRoute(toPlaceId, via = []) {
    const params = new URLSearchParams({ to: toPlaceId, via: via.join(","), accessible: this.app.store.state.wheelchair, ...this.app.store.routeStart() });
    $("#route-info").innerHTML = `<p class="fineprint">Строю маршрут…</p>`;
    try {
      this.showRoute(await this.app.api.get(`/api/route?${params}`));
    } catch (err) {
      this.route = null; this.draw();
      $("#route-info").innerHTML = `<div class="card err">${esc(err.message)}</div>`;
    }
  }
  showRoute(route) {
    this.route = route;
    $("#route-to").value = route.place_id;
    const steps = route.legs.map((leg) => `<li>${esc(this.stepText(leg))}</li>`).join("");
    const visited = route.visited_places.length ? `<p class="fineprint">По пути: ${route.visited_places.map((p) => esc(p.name)).join(", ")}</p>` : "";
    $("#route-info").innerHTML = `<div class="card"><b>Маршрут: ${esc(route.destination.name)}</b>${visited}
      <ol class="steps">${steps}</ol>
      <p class="fineprint">Время в пути не указано: у карты нет масштаба.</p>
      ${route.warnings.length ? `<details class="warn"><summary>Маршрут приблизительный (${route.warnings.length})</summary><ul>${route.warnings.map((w) => `<li>${esc(w)}</li>`).join("")}</ul></details>` : ""}
      <p class="fineprint">Источник: ${route.sources.map((s) => esc(s.title)).join(", ")}</p></div>`;
    this.app.go("map");
    this.show(route.legs[0].floor_id);
  }
  stepText(leg) {
    const ins = leg.instruction, level = (id) => (this.floors.find((f) => f.id === id) || {}).level_index;
    if (ins.arrive_by) return `${this.floorShort(leg.floor_id)}: выйдите у «${ins.from_connector}» и идите к «${ins.target}»`;
    if (ins.then_floor) {
      const verb = level(ins.then_floor) > level(leg.floor_id) ? "поднимитесь" : "спуститесь";
      return `Идите к «${ins.target}», затем ${verb} ${CONNECTOR[ins.connector] || ""} на ${this.floorShort(ins.then_floor)}`;
    }
    return `Идите к «${ins.target}»`;
  }
  scrollTo([x, y]) {
    const wrap = $("#map-wrap");
    wrap.scrollLeft = x * this.currentScale - wrap.clientWidth / 2;
    wrap.scrollTop = y * this.currentScale - wrap.clientHeight / 2;
  }
}

/* ---------------------------------------------------------------- flight view */
class FlightView {
  constructor(app) {
    this.app = app;
    $("#flight-search").addEventListener("input", () => this.search());
    $("#flight-results").addEventListener("click", (e) => {
      const row = e.target.closest("[data-id]"); if (row) this.app.selectFlight(row.dataset.id);
    });
  }
  async render() {
    const id = this.app.store.state.flightId;
    $("#flight-picker").style.display = id ? "none" : "block";
    if (!id) { $("#flight-card").innerHTML = `<p class="fineprint">Найдите свой рейс — тогда помощник будет знать ваш гейт и время посадки.</p>`; this.search(); return; }
    try {
      const f = await this.app.api.get(`/api/flights/${encodeURIComponent(id)}`);
      $("#flight-card").innerHTML = this.card(f);
      $("#fc-route-btn")?.addEventListener("click", () => this.app.map.buildRoute(f.gate_place_id || f.belt_place_id));
      $("#fc-change").addEventListener("click", () => this.app.selectFlight(null));
    } catch (err) {
      $("#flight-card").innerHTML = `<div class="card err">${esc(err.message)}</div>`;
      this.app.store.set({ flightId: null });
    }
  }
  card(f) {
    const dep = f.type === "departure", t = f.timing || {};
    let timing = "";
    if (dep && t.boarding_state === "not_started") timing = `Посадка начнётся через ${t.minutes_to_boarding_start} мин (в ${hhmm(f.boarding_start)})`;
    else if (dep && t.boarding_state === "open") timing = `Идёт посадка — выход закроется через ${t.minutes_to_boarding_end} мин`;
    else if (dep && t.boarding_state === "closed") timing = "Посадка закончилась";
    else if (t.boarding_state === "cancelled") timing = "Рейс отменён — спросите помощника, что делать";
    const place = dep ? f.gate : f.belt;
    return `<div class="card">
      <div class="fc-head"><div><div class="fc-id">${esc(f.flight_id)}</div><div class="fc-airline">${esc(f.airline)}</div></div>
        <span class="badge ${f.status}">${STATUS[f.status] || f.status}</span></div>
      <div class="fc-route">${esc(f.origin)} <span class="arrow">→</span> ${esc(f.destination)}</div>
      <div class="fc-grid">
        <div class="fc-cell"><div class="k">${dep ? "Вылет" : "Прилёт"} по расписанию</div><div class="v">${hhmm(f.scheduled)}</div></div>
        <div class="fc-cell"><div class="k">Ожидается</div><div class="v">${hhmm(f.expected)}${f.delay_minutes ? ` <small>+${f.delay_minutes}</small>` : ""}</div></div>
        <div class="fc-cell gate"><div class="k">${dep ? "Выход" : "Лента багажа"}</div><div class="v">${esc(place || "—")}</div></div>
        <div class="fc-cell"><div class="k">${dep ? "Посадка" : "Страна"}</div><div class="v">${dep ? `${hhmm(f.boarding_start)}–${hhmm(f.boarding_end)}` : esc(f.country)}</div></div>
      </div>
      ${timing ? `<div class="fc-timing ${t.highlight_red ? "red" : ""}">${esc(timing)}</div>` : ""}
      <div class="fc-buttons">
        ${place && f.status !== "cancelled" ? `<button class="primary" id="fc-route-btn">Маршрут ${dep ? "до выхода" : "к ленте"}</button>` : ""}
        <button class="ghost" id="fc-change">Другой рейс</button>
      </div>
      <p class="fineprint">Рейс и время — OpenSky (вчерашний день, перенесён на сегодня). Выход, задержка и посадка — демо-данные.</p>
    </div>`;
  }
  async search() {
    const q = $("#flight-search").value.trim();
    const list = await this.app.api.get(`/api/flights?${new URLSearchParams(q ? { q } : { type: "departure" })}`);
    const upcoming = list.filter((f) => q || !["departed", "landed"].includes(f.status)).slice(0, 30);
    $("#flight-results").innerHTML = upcoming.map((f) => this.app.board.row(f)).join("") || `<p class="fineprint">Ничего не найдено</p>`;
  }
}

/* ----------------------------------------------------------------- board view */
class BoardView {
  constructor(app) {
    this.app = app; this.type = "departure"; this.showPast = false;
    document.querySelectorAll(".seg button").forEach((b) => b.addEventListener("click", () => {
      this.type = b.dataset.type;
      document.querySelectorAll(".seg button").forEach((x) => x.classList.toggle("on", x === b));
      this.render();
    }));
    $("#board-search").addEventListener("input", () => this.render());
    $("#board-list").addEventListener("click", (e) => {
      if (e.target.id === "show-past") { this.showPast = !this.showPast; this.render(); return; }
      const row = e.target.closest("[data-id]"); if (row) this.app.selectFlight(row.dataset.id);
    });
  }
  row(f) {
    const dep = f.type === "departure";
    return `<div class="row" data-id="${esc(f.flight_id)}">
      <div class="t">${hhmm(f.expected)}</div>
      <div class="main"><div><b>${esc(dep ? f.destination : f.origin)}</b></div>
        <div class="sub">${esc(f.flight_id)} · ${esc(f.airline)}${dep && f.gate ? ` · ${esc(f.gate)}` : ""}</div></div>
      <span class="badge ${f.status}">${STATUS[f.status] || f.status}</span></div>`;
  }
  async render() {
    const q = $("#board-search").value.trim();
    const list = await this.app.api.get(`/api/flights?${new URLSearchParams({ type: this.type, ...(q ? { q } : {}) })}`);
    const past = list.filter((f) => ["departed", "landed"].includes(f.status));
    const shown = q || this.showPast ? list : list.filter((f) => !past.includes(f));
    const toggle = past.length && !q ? `<button class="ghost" id="show-past">${this.showPast ? "Скрыть" : "Показать"} прошедшие (${past.length})</button>` : "";
    $("#board-list").innerHTML = toggle + (shown.map((f) => this.row(f)).join("") || `<p class="fineprint">Нет рейсов</p>`);
    const stats = await this.app.api.get("/api/flights/stats");
    $("#board-meta").textContent = `Источник: ${stats.source || "—"}; обновлено ${stats.generated_at ? new Date(stats.generated_at).toLocaleString("ru-RU") : "—"}. Выходы, задержки и отмены — демо-данные.`;
  }
}

/* ------------------------------------------------------------------ chat view */
class ChatView {
  constructor(app) {
    this.app = app;
    $("#chat-form").addEventListener("submit", (e) => { e.preventDefault(); this.send($("#chat-input").value); });
    $("#suggestions").innerHTML = SUGGESTIONS.map((s) => `<button>${esc(s)}</button>`).join("");
    $("#suggestions").addEventListener("click", (e) => { if (e.target.tagName === "BUTTON") this.send(e.target.textContent); });
    this.add("bot", "Здравствуйте! Я помощник аэропорта Братиславы. Спросите про рейс, услуги, правила досмотра или как пройти — отвечу и покажу источник.");
  }
  add(kind, html, extraClass = "") {
    const el = document.createElement("div");
    el.className = `msg ${kind} ${extraClass}`;
    el.innerHTML = html;
    $("#chat-log").appendChild(el);
    $("#chat-log").scrollTop = $("#chat-log").scrollHeight;
    return el;
  }
  async send(text) {
    text = text.trim(); if (!text) return;
    $("#chat-input").value = "";
    this.add("user", esc(text));
    const pending = this.add("bot", "Думаю…", "typing");
    try {
      const reply = await this.app.api.post("/api/chat", { message: text, context: this.app.store.context() });
      pending.remove();
      this.renderReply(reply);
    } catch (err) {
      pending.remove();
      const msg = err.code === "llm_unavailable"
        ? "ИИ сейчас недоступен (не запущена Ollama). Табло, карточка рейса и маршруты работают и без него."
        : `Не получилось ответить: ${err.message}`;
      this.add("bot", esc(msg), "error");
    }
  }
  renderReply(r) {
    let html = esc(r.reply_text);
    if (r.demo_data) html += `<br><span class="demo">⚠ Выход, задержка и посадка — демо-данные</span>`;
    const buttons = [];
    if (r.flight) buttons.push(`<button data-act="flight" data-id="${esc(r.flight.flight_id)}">🎫 Рейс ${esc(r.flight.flight_id)}</button>`);
    if (r.routes.length) buttons.push(`<button data-act="route">🗺️ Показать маршрут</button>`);
    if (buttons.length) html += `<div class="actions">${buttons.join("")}</div>`;
    if (r.sources.length) {
      html += `<div class="sources">Источники: ${r.sources.map((s) => s.url
        ? `<a href="${esc(s.url)}" target="_blank" rel="noopener">${esc(s.title)}</a>`
        : esc(s.title)).join(" · ")}${r.sources.some((s) => s.checked) ? ` <br>проверено ${esc(r.sources.find((s) => s.checked).checked)}` : ""}</div>`;
    }
    const el = this.add("bot", html);
    el.querySelector('[data-act="route"]')?.addEventListener("click", () =>
      this.app.map.showRoute({ ...r.routes[r.routes.length - 1], sources: r.sources.filter((s) => s.id === "bts-terminal-map-2018") }));
    el.querySelector('[data-act="flight"]')?.addEventListener("click", (e) => this.app.selectFlight(e.target.dataset.id));
  }
}

/* ------------------------------------------------------------------------ app */
class App {
  constructor() {
    this.api = new Api(); this.store = new Store();
    this.map = new MapView(this); this.flight = new FlightView(this);
    this.board = new BoardView(this); this.chat = new ChatView(this);
    document.querySelector(".tabs").addEventListener("click", (e) => {
      const b = e.target.closest("button"); if (b) this.go(b.dataset.view);
    });
    $("#needs-chip").onclick = () => this.store.set({ wheelchair: !this.store.state.wheelchair });
    $("#flight-chip").onclick = () => this.go("flight");
    $("#location-select").onchange = (e) => this.store.set({ location: { placeId: e.target.value } });
    this.store.onChange(() => this.syncContext());
  }
  async start() {
    const [airport, places] = await Promise.all([this.api.get("/api/airport"), this.api.get("/api/places?routable=true")]);
    this.map.init(airport.floors, places);
    const starts = places.filter((p) => !["elevator", "stairs_or_escalator"].includes(p.category));
    $("#location-select").innerHTML = `<option value="" hidden>Точка на карте</option>` + this.map.groupOptions(starts);
    this.syncContext();
  }
  syncContext() {
    const s = this.store.state;
    $("#needs-chip").classList.toggle("on", s.wheelchair);
    $("#flight-chip").textContent = s.flightId ? `✈ ${s.flightId}` : "Выбрать рейс";
    $("#location-select").value = s.location.placeId || "";
    this.map.draw?.();
  }
  selectFlight(id) {
    this.store.set({ flightId: id });
    $("#flight-search").value = "";
    this.go("flight");
  }
  go(view) {
    document.querySelectorAll(".view").forEach((v) => v.classList.toggle("active", v.id === `view-${view}`));
    document.querySelectorAll(".tabs button").forEach((b) => b.classList.toggle("on", b.dataset.view === view));
    if (view === "flight") this.flight.render();
    if (view === "board") this.board.render();
  }
}

new App().start().catch((err) => {
  document.body.insertAdjacentHTML("afterbegin", `<p class="err" style="padding:12px">Сервер недоступен: ${esc(err.message)}</p>`);
});
