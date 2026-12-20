// FIt 사이버 옷장 — 옷장이 첫 화면, 추천·조합·기록은 옷장 안에서 이어짐
(function () {
  "use strict";
  const DATA = JSON.parse(document.getElementById("closet-data").textContent);
  const C = Closet.create(DATA);
  const L = Wardrobe.create(C);
  const canon = (s) => (s && DATA.LEGACY_RENAMES[s]) || s;
  const G = Garments.create(DATA.PALETTE, C.normalizeColor, canon);
  const { THEMES, VARS } = Themes;
  const $ = (id) => document.getElementById(id);
  const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

  const STORE = "fit-cyber-closet-v1";
  const CAT_KO = { 상의: "상의", 하의: "하의", 원피스: "원피스", 아우터: "겉옷", 신발: "신발" };
  const SLOTS = ["아우터", "상의", "하의", "신발"];
  const VIEWS = [["closet", "내 옷장", "closet"], ["board", "코디 보드", "board"], ["lookbook", "룩북·기록", "book"], ["add", "옷 추가", "plus"], ["profile", "프로필", "user"]];
  const PRESETS = [
    { label: "한겨울", t: -5, a: -9, rain: false }, { label: "쌀쌀한 날", t: 12, a: 11, rain: false }, { label: "봄비", t: 14, a: 12, rain: true },
    { label: "일교차 큰 날", t: 21, a: 21, rain: false, late: true, l: 9 }, { label: "초여름", t: 23, a: 24, rain: false }, { label: "한여름", t: 31, a: 34, rain: false },
  ];
  const WARMTH_KO = ["", "아주 얇음", "얇음", "보통", "두꺼움", "아주 두꺼움"];
  const COLORS = Object.keys(C.COLOR_KO);

  const ICON = {
    closet: '<path d="M12 7.2a2 2 0 1 0-2-2"/><path d="M12 7.2v2l8 5.6a1.6 1.6 0 0 1-.9 2.9H4.9a1.6 1.6 0 0 1-.9-2.9l8-5.6"/>',
    board: '<rect x="3.5" y="3.5" width="7" height="7" rx="1.5"/><rect x="13.5" y="3.5" width="7" height="7" rx="1.5"/><rect x="3.5" y="13.5" width="7" height="7" rx="1.5"/><rect x="13.5" y="13.5" width="7" height="7" rx="1.5"/>',
    book: '<path d="M5 4.5h11a3 3 0 0 1 3 3v12H8a3 3 0 0 1-3-3z"/><path d="M5 16.5a3 3 0 0 1 3-3h11"/>',
    plus: '<path d="M12 5v14M5 12h14"/>',
    user: '<circle cx="12" cy="8.5" r="3.5"/><path d="M5 20a7 7 0 0 1 14 0"/>',
    sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2.5V5M12 19v2.5M2.5 12H5M19 12h2.5M5.3 5.3l1.8 1.8M16.9 16.9l1.8 1.8M5.3 18.7l1.8-1.8M16.9 7.1l1.8-1.8"/>',
    rain: '<path d="M7 15a4.5 4.5 0 1 1 1.2-8.8A5.5 5.5 0 0 1 19 8.5 3.3 3.3 0 0 1 18 15z"/><path d="M9 18l-1 2.5M13 18l-1 2.5M17 18l-1 2.5"/>',
    chev: '<path d="M6 9l6 6 6-6"/>', x: '<path d="M6 6l12 12M18 6L6 18"/>', check: '<path d="M5 12.5l4.5 4.5L19 7.5"/>',
    left: '<path d="M15 5l-7 7 7 7"/>', right: '<path d="M9 5l7 7-7 7"/>',
  };
  const icon = (n, cls) => `<svg ${cls ? `class="${cls}" ` : ""}viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICON[n]}</svg>`;

  // ---------------------------------------------------------------- 날짜
  const pad = (n) => String(n).padStart(2, "0");
  const ymd = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
  const NOW = new Date(), TODAY = ymd(NOW);
  const daysAgo = (n) => { const d = new Date(NOW); d.setDate(d.getDate() - n); return ymd(d); };
  const DOW = ["일", "월", "화", "수", "목", "금", "토"];
  const dateKo = (s) => { const [, m, d] = s.split("-").map(Number); return `${m}월 ${d}일`; };
  const fmtT = (v) => (Math.round(v * 10) / 10).toString();

  // ---------------------------------------------------------------- 상태
  const starter = (g) => DATA.STARTER[g].map((r, i) => ({ id: i + 1, name: r[0], category: r[1], subcategory: r[2], color: r[3],
    warmth: r[4], rain_ok: !!r[5], material: r[6], active: true, starter: true }));

  function fresh(g, keep) {
    const s = { v: 1, name: (keep && keep.name) || "", gender: g, thermal: keep ? keep.thermal : 2, theme: (keep && keep.theme) || "ivory",
      items: starter(g), nextId: 1000, lookSeq: 1, looks: [], wears: [],
      weather: { t: 12, a: 11, rain: false, purpose: "등교", late: false, l: 5, preset: 1 },
      board: { 아우터: null, 상의: null, 하의: null, 신발: null } };
    return s;
  }
  function load() {
    try {
      const s = JSON.parse(localStorage.getItem(STORE) || "null");
      if (s && s.v === 1 && Array.isArray(s.items) && s.weather && DATA.STARTER[s.gender] && THEMES[s.theme]) return s;
      const old = JSON.parse(localStorage.getItem("ai-closet-trial-v1") || "null");
      if (!s && old && Array.isArray(old.items) && DATA.STARTER[old.gender]) {
        const next = fresh(old.gender);
        next.items = old.items.map(({thumb, ...item}) => ({...item, photo: thumb || null}));
        next.nextId = Math.max(1000, old.nextId || 0, ...next.items.map(it => it.id + 1));
        next.thermal = old.thermal ?? 2;
        Object.assign(next.weather, old.weather);
        next.disliked = old.disliked || [];
        return next;
      }
    } catch {
      $("storage-warning").hidden = false;
    }
    return fresh("male");
  }
  let state = load();
  let memo = {};
  function save() {
    memo = {};
    try {
      localStorage.setItem(STORE, JSON.stringify(state));
      $("storage-warning").hidden = true;
      return true;
    } catch {
      $("storage-warning").hidden = false;
      return false;
    }
  }
  const cached = (k, fn) => (k in memo ? memo[k] : (memo[k] = fn()));

  const ui = { view: "closet", cat: "전체", q: "", sort: "type", only: "", slot: "상의", boardMsg: null, tryon: false,
    sheet: null, wxOpen: false, cal: { y: NOW.getFullYear(), m: NOW.getMonth() }, calDay: null, add: null };

  // ---------------------------------------------------------------- 자주 쓰는 계산
  const byId = (id) => state.items.find((x) => +x.id === +id) || null;
  const active = () => state.items.filter((x) => x.active);
  const weatherArgs = () => { const w = state.weather; return L.args({ t: w.t, a: w.a, rain: w.rain, purpose: w.purpose, late: w.late, l: w.l }, state.thermal); };
  const ctx = () => cached("ctx", () => { const a = weatherArgs(); return C.temperatureContext(a.temperature, a.apparent, a.rain, a.purpose, a.cold, a.heat); });
  const stats = () => cached("stats", () => L.wearStats(state.wears));
  const top3 = () => cached("top3", () => C.recommend(active(), { ...weatherArgs(), topK: 3, excludeKeys: state.disliked || [] }));
  const gaps = () => cached("gaps", () => L.gaps(active(), state.thermal));
  const colorKo = (c) => C.COLOR_KO[C.normalizeColor(c)] || "색 미상";
  const wxLine = () => { const w = state.weather; return `체감 ${fmtT(w.a)}℃ · ${w.rain ? "비" : "맑음"} · ${w.purpose}${w.late ? ` · 저녁 ${fmtT(w.l)}℃` : ""}`; };
  const thumb = (it) => (it.photo ? `<img src="${esc(it.photo)}" alt="">` : G.svg(it));

  // 오늘 날씨·목적에 이 옷이 맞는지
  function fit(it) {
    const f = C.itemFlags(it, ctx());
    return f === null ? "blocked" : f[1] ? "temp" : f[0] ? "soft" : "ok";
  }
  // 고르는 목록용 짧은 표시
  const FIT_SHORT = { ok: '<span class="tag good">오늘 좋아요</span>', soft: '<span class="tag">목적엔 무난</span>',
    temp: '<span class="tag warn">기온 안 맞음</span>', blocked: '<span class="tag bad">목적 비추천</span>' };
  const FIT_TAG = {
    ok: () => `<span class="tag good">오늘 입기 좋아요</span>`,
    soft: () => `<span class="tag">'${esc(state.weather.purpose)}'에는 무난해요</span>`,
    temp: () => `<span class="tag warn">오늘 기온과 안 맞아요</span>`,
    blocked: () => `<span class="tag bad">'${esc(state.weather.purpose)}'에는 비추천</span>`,
  };

  // ---------------------------------------------------------------- 알림
  let toastTimer;
  function toast(msg, undo) {
    const t = $("toast");
    t.innerHTML = `<span>${esc(msg)}</span>` + (undo ? '<button type="button">되돌리기</button>' : "");
    t.hidden = false;
    if (undo) t.querySelector("button").onclick = () => { undo(); t.hidden = true; save(); render(); };
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => { t.hidden = true; }, 4500);
  }

  // ---------------------------------------------------------------- 옷 카드·코디 묶음
  function card(it, opt) {
    opt = opt || {};
    const s = stats().get(it.id), inBoard = Object.values(state.board).some((id) => +id === +it.id);
    const badge = !it.active ? '<span class="badge">보관 중</span>'
      : it.added && it.added >= daysAgo(7) ? '<span class="badge acc">새 옷</span>'
      : s ? `<span class="badge">착용 ${s.n}회</span>` : "";
    const meta = opt.meta || `<i class="dot" style="background:${G.fillOf(it.color)}"></i>${esc(colorKo(it.color))} · ${esc(canon(it.subcategory))}`;
    return `<button type="button" class="card${it.active ? "" : " off"}${opt.on ? " on" : ""}" ${opt.attr || `data-item="${it.id}"`}
      aria-label="${esc(it.name)}, ${esc(colorKo(it.color))} ${esc(canon(it.subcategory))}${s ? `, 착용 ${s.n}회` : ""}"${opt.on !== undefined ? ` aria-pressed="${!!opt.on}"` : ""}>
      <span class="tile">${thumb(it)}${opt.plain ? "" : badge}${inBoard && !opt.plain ? `<span class="pin" title="코디 보드에 올린 옷">${icon("check")}</span>` : ""}</span>
      <span class="card-name">${esc(it.name)}</span><span class="card-meta">${meta}</span></button>`;
  }
  // 보드 순서: 겉옷 → 상의(원피스) → 하의 → 신발
  const ORDER = { 아우터: 0, 상의: 1, 원피스: 1, 하의: 2, 신발: 3 };
  const sorted = (pieces) => pieces.slice().sort((x, y) => ORDER[x.category] - ORDER[y.category]);
  function collage(pieces, tag) {
    const ps = sorted(pieces).slice(0, 5), t = tag || "div";
    return `<${t} class="collage n${ps.length}">${ps.map((p) => `<span>${thumb(p)}</span>`).join("")}</${t}>`;
  }
  const tempRange = (r) => `${r.min_temp <= -15 ? "한겨울" : `${r.min_temp}℃`} ~ ${r.max_temp >= 35 ? "한여름" : `${r.max_temp}℃`}`;
  const idsAttr = (pieces) => L.pieceIds(pieces).join(",");
  const btns = (acts, ids) => acts.map(([label, act, cls]) => `<button type="button" class="btn sm ${cls || ""}" data-act="${act}" data-ids="${ids}">${label}</button>`).join("");
  function lookCard(r, acts, extra) {
    const names = sorted(r.pieces).map((p) => esc(p.name)).join(" · ");
    return `<article class="look">${collage(r.pieces)}<div class="look-body">
      <div class="look-top"><span class="score">${Math.round(r.score * 100)}<small>점</small></span>${extra || ""}</div>
      <p class="look-names">${names}</p>
      ${r.reasons && r.reasons.length ? `<p class="look-why">${esc(r.carryNote || r.reasons[0])}</p>` : ""}
      <div class="look-act">${btns(acts, idsAttr(r.pieces))}</div></div></article>`;
  }

  // ---------------------------------------------------------------- 머리: 메뉴·날씨
  function renderNav() {
    $("nav").innerHTML = VIEWS.map(([k, label, ic]) =>
      `<button type="button" data-go="${k}"${ui.view === k ? ' aria-current="page"' : ""}>${icon(ic)}<span>${label}</span></button>`).join("");
  }
  function renderWxBtn() {
    const b = $("wx-btn");
    b.innerHTML = `${icon(state.weather.rain ? "rain" : "sun")}<span>${esc(wxLine())}</span>${icon("chev", "chev")}`;
    b.setAttribute("aria-expanded", ui.wxOpen);
    b.setAttribute("aria-label", `오늘 조건 ${wxLine()}. 눌러서 바꾸기`);
  }
  function renderWxPanel() {
    const p = $("wx-panel"), w = state.weather;
    p.hidden = !ui.wxOpen;
    if (!ui.wxOpen) return;
    p.innerHTML = `<div class="wx-in">
      <div class="wx-row"><span class="lab">예시 날씨</span><div class="chips">${PRESETS.map((x, i) =>
        `<button type="button" class="chip tone" data-act="preset" data-i="${i}" aria-pressed="${w.preset === i}">${x.label}</button>`).join("")}</div></div>
      <div class="wx-row"><label class="lab" for="wx-t">기온</label><div class="range"><input type="range" id="wx-t" min="-20" max="40" step="1" value="${w.t}"><output id="wx-t-out">${fmtT(w.t)}℃</output></div></div>
      <div class="wx-row"><label class="lab" for="wx-a">체감온도</label><div class="range"><input type="range" id="wx-a" min="-20" max="40" step="1" value="${w.a}"><output id="wx-a-out">${fmtT(w.a)}℃</output></div>
        <label class="switch"><input type="checkbox" id="wx-rain"${w.rain ? " checked" : ""}> 비가 와요</label></div>
      <div class="wx-row"><span class="lab">외출 목적</span><div class="seg" role="group" aria-label="외출 목적">${DATA.PURPOSES.map((v) =>
        `<button type="button" data-act="purpose" data-v="${v}" aria-pressed="${w.purpose === v}">${v}</button>`).join("")}</div>
        <label class="switch"><input type="checkbox" id="wx-late"${w.late ? " checked" : ""}> 저녁 늦게까지 밖에 있어요</label></div>
      <div class="wx-row" id="wx-late-row"${w.late ? "" : " hidden"}><label class="lab" for="wx-l">저녁 체감</label><div class="range"><input type="range" id="wx-l" min="-20" max="40" step="1" value="${w.l}"><output id="wx-l-out">${fmtT(w.l)}℃</output></div></div>
      <p class="small muted">현재 기온과 체감온도를 따로 조정할 수 있어요.</p></div>`;
  }

  // ---------------------------------------------------------------- 화면 1: 내 옷장
  function filtered() {
    const st = stats(), q = ui.q.trim().toLowerCase();
    let list = state.items.filter((x) => (ui.only === "off" ? !x.active : x.active));
    if (ui.cat !== "전체") list = list.filter((x) => x.category === ui.cat);
    if (q) list = list.filter((x) => `${x.name} ${colorKo(x.color)} ${canon(x.subcategory)} ${CAT_KO[x.category]}`.toLowerCase().includes(q));
    if (ui.only === "today") list = list.filter((x) => fit(x) === "ok");
    if (ui.only === "sleep") list = list.filter((x) => !st.get(x.id));
    const n = (x) => (st.get(x.id) || { n: 0 }).n, catIdx = (x) => DATA.MAIN_CATEGORIES.indexOf(x.category);
    const by = { type: (x, y) => catIdx(x) - catIdx(y) || x.id - y.id, most: (x, y) => n(y) - n(x) || x.id - y.id,
      least: (x, y) => n(x) - n(y) || x.id - y.id, recent: (x, y) => (y.added || "").localeCompare(x.added || "") || y.id - x.id };
    return list.sort(by[ui.sort]);
  }
  function renderGrid() {
    const pool = state.items.filter((x) => (ui.only === "off" ? !x.active : x.active));
    const cats = ["전체", ...DATA.MAIN_CATEGORIES.filter((c) => pool.some((x) => x.category === c))];
    if (!cats.includes(ui.cat)) ui.cat = "전체";
    $("cat-chips").innerHTML = cats.map((c) => `<button type="button" class="chip" data-act="cat" data-v="${c}" aria-pressed="${ui.cat === c}">${c === "전체" ? "전체" : CAT_KO[c]}<span class="n">${c === "전체" ? pool.length : pool.filter((x) => x.category === c).length}</span></button>`).join("");
    const list = filtered();
    $("count").textContent = `${list.length}벌`;
    $("grid").innerHTML = list.length ? list.map((x) => card(x)).join("")
      : `<div class="empty" style="grid-column:1/-1">조건에 맞는 옷이 없어요.<br><button type="button" class="btn sm" data-act="reset-filter">조건 지우기</button></div>`;
  }
  function railToday() {
    const out = top3(), warn = out.warnings.map((w) => `<p class="note warn" style="margin-top:10px">${esc(w)}</p>`).join("");
    if (!out.results.length)
      return `<section class="panel"><div class="panel-head"><h2>오늘 입을 코디</h2></div><p class="muted">지금 옷장으로는 오늘 조건에 맞는 코디를 만들지 못했어요.</p>${warn}
        <button type="button" class="btn sm" style="margin-top:12px" data-go="add">옷 추가하기</button></section>`;
    const [first, ...rest] = out.results;
    return `<section class="panel"><div class="panel-head"><h2>오늘 입을 코디</h2><span class="small muted">${esc(wxLine())}</span></div>
      ${lookCard(first, [["보드에서 고치기", "load", "primary"], ["오늘 입었어요", "wear"]])}
      ${rest.length ? `<div class="mini-looks">${rest.map((r) => `<button type="button" class="look" style="padding:0;text-align:left" data-act="load" data-ids="${idsAttr(r.pieces)}" aria-label="다른 코디 ${Math.round(r.score * 100)}점, 보드에 올리기">${collage(r.pieces, "span")}<span class="look-body" style="display:block"><span class="score">${Math.round(r.score * 100)}<small>점</small></span></span></button>`).join("")}</div>` : ""}
      ${warn}</section>`;
  }
  function railInsight() {
    const act = active(), cats = DATA.MAIN_CATEGORIES.map((c) => [c, act.filter((x) => x.category === c).length]).filter((x) => x[1]);
    const col = new Map();
    for (const x of act) { const k = C.normalizeColor(x.color) || "etc"; col.set(k, (col.get(k) || 0) + 1); }
    const cols = [...col].sort((x, y) => y[1] - x[1]);
    const g = gaps(), lv = { ok: "충분", weak: "약함", none: "없음" };
    const bad = g.filter((c) => c.level !== "ok");
    const rows = DATA.SEASONS.map((s) => `<tr><th scope="row">${s}</th>${DATA.PURPOSES.map((p) => { const c = g.find((x) => x.season === s && x.purpose === p);
      return `<td class="${c.level}" title="${c.best === null ? "입을 코디 없음" : `가장 좋은 코디 ${Math.round(c.best * 100)}점`}">${lv[c.level]}</td>`; }).join("")}</tr>`).join("");
    return `<section class="panel"><div class="panel-head"><h2>옷장 한눈에</h2><span class="small muted">입는 옷 ${act.length}벌</span></div>
      <div class="insight"><h3>종류</h3><div class="bar cat">${cats.map(([, n]) => `<i style="flex:${n}"></i>`).join("")}</div>
        <div class="legend">${cats.map(([c, n]) => `<span>${CAT_KO[c]} <b>${n}</b></span>`).join("")}</div></div>
      <div class="insight"><h3>색</h3><div class="bar col">${cols.map(([k, n]) => `<i style="flex:${n};background:${G.fillOf(k)}" title="${C.COLOR_KO[k] || "기타"} ${n}벌"></i>`).join("")}</div>
        <div class="legend">${cols.slice(0, 5).map(([k, n]) => `<span><i class="dot" style="background:${G.fillOf(k)}"></i> ${C.COLOR_KO[k] || "기타"} <b>${n}</b></span>`).join("")}</div></div>
      <div class="insight"><h3>코디 빈틈</h3>
        <table class="gap"><thead><tr><td></td>${DATA.PURPOSES.map((p) => `<th scope="col">${p}</th>`).join("")}</tr></thead><tbody>${rows}</tbody></table>
        <p class="small muted" style="margin-top:8px">${bad.length ? `${bad.slice(0, 3).map((c) => `${c.season} ${c.purpose}`).join(", ")} 코디가 부족해요. 옷을 추가하면 채울 수 있어요.` : "모든 계절·목적에 입을 코디가 충분해요."}
          <span title="계절 대표 기온에서 가장 좋은 코디의 점수가 ${Math.round(L.WEAK * 100)}점 미만이면 '약함', 만들 수 없으면 '없음'">(기준 ${Math.round(L.WEAK * 100)}점)</span></p></div></section>`;
  }
  function viewCloset() {
    const act = active(), off = state.items.length - act.length;
    const monthWears = state.wears.filter((w) => w.date.slice(0, 7) === TODAY.slice(0, 7)).length;
    const toggles = [["today", "오늘 입기 좋은 옷"], ["sleep", "안 입은 옷"], ...(off || ui.only === "off" ? [["off", "보관 중"]] : [])];
    $("main").innerHTML = `
      <section class="hero"><div><p class="eyebrow">${NOW.getFullYear()}년 ${NOW.getMonth() + 1}월 ${NOW.getDate()}일 ${DOW[NOW.getDay()]}요일</p>
        <h1>${state.name ? `${esc(state.name)}의 옷장` : "내 옷장"}</h1>
        <p class="muted">입는 옷 ${act.length}벌${off ? ` · 보관 ${off}벌` : ""} · 이번 달 착용 기록 ${monthWears}회</p></div>
        <div class="chips"><button type="button" class="btn" data-go="board">코디 보드 열기</button><button type="button" class="btn primary" data-go="add">${icon("plus")}옷 추가</button></div></section>
      <div class="closet"><div>
        <div class="toolbar">
          <div class="row chips" role="group" aria-label="종류로 보기" id="cat-chips"></div>
          <div class="row"><input class="search" id="q" type="search" placeholder="이름·색·종류로 찾기" aria-label="옷 찾기" value="${esc(ui.q)}">
            <select class="sel" id="sort" aria-label="정렬">${[["type", "종류순"], ["most", "많이 입은 순"], ["least", "적게 입은 순"], ["recent", "최근 추가순"]].map(([v, t]) => `<option value="${v}"${ui.sort === v ? " selected" : ""}>${t}</option>`).join("")}</select>
            ${toggles.map(([v, t]) => `<button type="button" class="chip tone" data-act="only" data-v="${v}" aria-pressed="${ui.only === v}">${t}</button>`).join("")}
            <span class="count" id="count" aria-live="polite"></span></div>
        </div>
        <div class="grid" id="grid"></div></div>
        <aside class="rail" aria-label="오늘의 코디와 옷장 요약">${railToday()}${railInsight()}</aside></div>`;
    renderGrid();
  }

  // ---------------------------------------------------------------- 화면 2: 코디 보드
  function boardItems() {
    const b = {};
    for (const s of SLOTS) { const it = state.board[s] === null ? null : byId(state.board[s]); b[s] = it && it.active ? it : null; }
    if (b.상의 && b.상의.category === "원피스") b.하의 = null;
    const inner = byId(state.board.이너);
    if (inner?.active && b.상의?.category === "상의" && inner.id !== b.상의.id) b.이너 = inner;
    return b;
  }
  const boardPieces = (b) => [b.이너, b.상의, b.하의, b.아우터, b.신발].filter(Boolean);
  function setBoard(pieces) {
    const b = { 아우터: null, 상의: null, 하의: null, 신발: null }, roles = C.roles(pieces);
    pieces.forEach((p, i) => {
      const s = p.category === "원피스" ? "상의" : p.category;
      if (roles[i] === "이너") b.이너 = p.id;
      else if (s in b && b[s] === null) b[s] = p.id;
    });
    state.board = b; ui.boardMsg = null; ui.tryon = false;
  }
  function slotHtml(s, b) {
    const it = b[s], dress = b.상의 && b.상의.category === "원피스";
    const label = s === "상의" ? (dress ? "원피스" : "상의·원피스") : CAT_KO[s];
    if (s === "하의" && dress)
      return `<div class="slot-wrap"><div class="slot dim"><span class="slot-lab">하의</span><span class="slot-add">원피스라 하의는 필요 없어요</span></div></div>`;
    if (!it)
      return `<div class="slot-wrap"><button type="button" class="slot" data-act="slot" data-slot="${s}" aria-pressed="${ui.slot === s}" aria-label="${label} 칸 비어 있음. 눌러서 고르기">
        <span class="slot-lab">${label}</span><span class="slot-add">${icon("plus")}${s === "아우터" ? "겉옷 고르기 (선택)" : `${CAT_KO[s]} 고르기`}</span></button></div>`;
    return `<div class="slot-wrap"><button type="button" class="slot filled" data-act="slot" data-slot="${s}" aria-pressed="${ui.slot === s}" aria-label="${label} 칸: ${esc(it.name)}. 눌러서 바꾸기">
      <span class="slot-lab">${label}</span>${thumb(it)}<span class="slot-name">${esc(it.name)}</span></button>
      <button type="button" class="slot-x" data-act="clear-slot" data-slot="${s}" aria-label="${label} 칸 비우기">${icon("x")}</button></div>`;
  }
  function verdictHtml(ev, ps, b) {
    const msg = ui.boardMsg ? `<div class="note bad" style="margin-bottom:12px">${ui.boardMsg.map(esc).join("<br>")}</div>` : "";
    if (!ps.length) return `${msg}<h3>아직 고른 옷이 없어요</h3><p class="muted" style="margin-top:4px">옷을 직접 고르거나, '빈 칸 채우기'를 누르면 오늘 날씨에 맞는 코디로 시작해요.</p>`;
    if (ev.incomplete) {
      const dress = b.상의 && b.상의.category === "원피스";
      const need = [!b.상의 && "상의(또는 원피스)", !dress && !b.하의 && "하의", !b.신발 && "신발"].filter(Boolean);
      return `${msg}<h3>코디를 완성해 보세요</h3><p class="muted" style="margin-top:4px">${need.join(", ")} 칸이 비어 있어요. 직접 고르거나 '빈 칸 채우기'를 눌러 보세요.</p>`;
    }
    if (!ev.ok) return `${msg}<h3>이 조합은 오늘 조건에 맞지 않아요</h3><div class="note bad" style="margin-top:10px">${ev.why.map(esc).join("<br>")}</div>`;
    const r = ev.result, pct = Math.round(r.score * 100);
    const head = r.score >= 0.85 ? "오늘 날씨에 잘 맞아요" : r.score >= L.WEAK ? "무난하게 입을 수 있어요" : "오늘 날씨와는 조금 안 맞아요";
    const meter = C.breakdown(r.components).map((m) => `<div><span>${m.label} <span class="muted small">${m.weight === null ? "동점일 때" : `${Math.round(m.weight * 100)}%`}</span></span>
      <span class="track"><i style="width:${Math.round(m.score * 100)}%"></i></span><b>${Math.round(m.score * 100)}</b></div>`).join("");
    return `${msg}<div class="verdict-top"><span class="score" aria-label="코디 점수 ${pct}점">${pct}<small>점</small></span><div><h3>${head}</h3><p class="small muted">${esc(wxLine())} 기준</p></div></div>
      <div class="meter">${meter}</div>
      <ul class="why">${r.reasons.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>
      ${ev.warnings.map((w) => `<p class="note warn" style="margin-top:10px">${esc(w)}</p>`).join("")}
      ${r.carry ? `<p class="note" style="margin-top:10px">챙길 겉옷: <b>${esc(r.carry.name)}</b></p>` : ""}`;
  }
  function pickerHtml(b) {
    const s = ui.slot, sel = b[s];
    const pool = active().filter((x) => (s === "상의" ? x.category === "상의" || x.category === "원피스" : x.category === s));
    const rank = { ok: 0, soft: 1, temp: 2, blocked: 3 };
    pool.sort((x, y) => rank[fit(x)] - rank[fit(y)] || x.id - y.id);
    return `<div class="panel-head"><h2>${s === "상의" ? "상의·원피스" : CAT_KO[s]} 고르기</h2><span class="small muted">${pool.length}벌 · 오늘 입기 좋은 순</span></div>
      <div class="chips" role="group" aria-label="고를 칸" style="margin-bottom:14px">${SLOTS.map((k) =>
        `<button type="button" class="chip" data-act="slot" data-slot="${k}" data-from="chip" aria-pressed="${s === k}">${k === "상의" ? "상의·원피스" : CAT_KO[k]}</button>`).join("")}</div>
      ${pool.length ? `<div class="grid">${pool.map((x) => card(x, { attr: `data-act="pick" data-id="${x.id}"`, on: !!sel && sel.id === x.id, plain: true, meta: FIT_SHORT[fit(x)] })).join("")}</div>`
        : `<div class="empty">이 종류의 옷이 옷장에 없어요.<br><button type="button" class="btn sm" data-go="add">옷 추가하기</button></div>`}`;
  }
  function viewBoard() {
    const b = boardItems(), ps = boardPieces(b);
    const ev = ps.length ? L.evaluate(ps, weatherArgs()) : { ok: false, incomplete: true };
    const dress = b.상의 && b.상의.category === "원피스";
    const hasEmpty = !b.아우터 || !b.상의 || (!dress && !b.하의) || !b.신발;
    const full = !ev.incomplete, out = top3();
    $("main").innerHTML = `
      <section class="hero"><div><p class="eyebrow">직접 조합하기</p><h1>코디 보드</h1>
        <p class="muted">칸을 눌러 내 옷을 올려 보세요. 비워 둔 칸은 오늘 날씨에 맞춰 채워 드려요.</p></div></section>
      <div class="board"><div>
        <div class="slots">${SLOTS.map((s) => slotHtml(s, b)).join("")}</div>
        ${b.이너 ? `<div class="row">이너 · ${esc(b.이너.name)} <button type="button" class="btn sm" data-act="remove-inner">이너 빼기</button></div>` : ""}
        <div class="panel verdict" aria-live="polite">${verdictHtml(ev, ps, b)}</div>
        <div class="board-act">
          <button type="button" class="btn ${full ? "" : "primary"}" data-act="fill"${hasEmpty ? "" : " disabled"}>빈 칸 채우기</button>
          <button type="button" class="btn ${full ? "primary" : ""}" data-act="save-board"${full ? "" : " disabled"}>룩북에 저장</button>
          <button type="button" class="btn" data-act="wear-board"${full ? "" : " disabled"}>오늘 입었어요</button>
          <button type="button" class="btn" data-act="tryon"${full ? "" : " disabled"}>가상 착용</button>
          <button type="button" class="btn ghost" data-act="clear-board"${ps.length ? "" : " disabled"}>비우기</button></div>
        ${ui.tryon ? `<p class="note" style="margin-top:12px"><a href="https://aicapstone44587.streamlit.app/" target="_blank" rel="noopener">본 앱에서 가상 착용 열기</a> · 옷 사진은 본 앱에서 다시 선택해 주세요.</p>` : ""}</div>
        <section class="panel picker" aria-label="옷 고르기">${pickerHtml(b)}</section></div>
      <section class="section"><div class="panel-head"><h2>오늘 날씨에 맞는 추천</h2><span class="small muted">보드에 올려서 마음대로 고쳐 보세요</span></div>
        ${out.results.length ? `<div class="looks three">${out.results.map((r) => lookCard(r, [["보드에 올리기", "load", "primary"], ["룩북에 저장", "save-look"], ["별로예요", "dislike"]])).join("")}</div>`
          : `<div class="empty">오늘 조건에 맞는 추천이 없어요. ${out.warnings.map(esc).join(" ")}</div>`}</section>`;
  }

  // ---------------------------------------------------------------- 화면 3: 룩북·기록
  const piecesOf = (ids) => ids.map(byId).filter(Boolean);
  function viewLookbook() {
    const st = stats(), act = active();
    const looks = state.looks.slice().reverse().map((k) => {
      const ps = piecesOf(k.ids), gone = k.ids.length - ps.length;
      return `<article class="look">${ps.length ? collage(ps) : '<div class="collage n2"><span></span><span></span></div>'}<div class="look-body">
        <div class="look-top"><span class="score">${Math.round(k.score * 100)}<small>점</small></span><span class="small muted">${dateKo(k.date)} · 체감 ${fmtT(k.t)}℃ · ${esc(k.purpose)}${k.rain ? " · 비" : ""}</span></div>
        <p class="look-names">${sorted(ps).map((p) => esc(p.name)).join(" · ")}${gone ? ` <span class="tag warn">옷 ${gone}벌 삭제됨</span>` : ""}</p>
        <div class="look-act">${gone ? "" : btns([["보드에서 열기", "load", "primary"], ["오늘 입었어요", "wear"]], k.ids.join(","))}
          <button type="button" class="btn sm ghost danger" data-act="del-look" data-look="${k.id}">삭제</button></div></div></article>`;
    }).join("");

    // 달력
    const { y, m } = ui.cal, first = new Date(y, m, 1), days = new Date(y, m + 1, 0).getDate();
    const worn = new Set(state.wears.map((w) => w.date));
    const monthKey = `${y}-${pad(m + 1)}`;
    if (!ui.calDay || ui.calDay.slice(0, 7) !== monthKey) {
      const inMonth = [...worn].filter((d) => d.slice(0, 7) === monthKey).sort();
      ui.calDay = inMonth.length ? inMonth[inMonth.length - 1] : null;
    }
    let cells = DOW.map((d) => `<span class="dow">${d}</span>`).join("") + "<span></span>".repeat(first.getDay());
    for (let d = 1; d <= days; d++) {
      const key = `${monthKey}-${pad(d)}`, today = key === TODAY ? " today" : "";
      cells += worn.has(key) ? `<button type="button" class="${today.trim()}" data-act="cal-day" data-date="${key}" aria-pressed="${ui.calDay === key}" aria-label="${m + 1}월 ${d}일, 착용 기록 있음">${d}</button>`
        : `<span class="day${today}">${d}</span>`;
    }
    const dayWears = state.wears.filter((w) => w.date === ui.calDay);
    const dayHtml = ui.calDay && dayWears.length ? dayWears.map((w) => { const ps = piecesOf(w.ids);
      return `<article class="look" style="margin-top:10px"><div style="display:grid;grid-template-columns:120px 1fr">${ps.length ? collage(ps) : "<div></div>"}<div class="look-body">
        <p class="small muted">체감 ${fmtT(w.t)}℃ · ${esc(w.purpose)}</p><p class="look-names" style="color:var(--ink)">${sorted(ps).map((p) => esc(p.name)).join(" · ") || "옷이 삭제됐어요"}</p>
        <div class="look-act">${ps.length === w.ids.length ? btns([["보드에서 열기", "load"]], w.ids.join(",")) : ""}<button type="button" class="btn sm ghost danger" data-act="del-wear" data-date="${w.date}" data-ids="${w.ids.join(",")}">기록 지우기</button></div></div></div></article>`; }).join("")
      : `<div class="empty" style="margin-top:10px">이 달에는 착용 기록이 없어요.<br>코디 보드에서 '오늘 입었어요'를 누르면 여기에 쌓여요.</div>`;

    const ranked = act.filter((x) => st.get(x.id)).sort((x, y) => st.get(y.id).n - st.get(x.id).n || x.id - y.id).slice(0, 5);
    const max = ranked.length ? st.get(ranked[0].id).n : 1;
    const sleep = act.filter((x) => !st.get(x.id));
    $("main").innerHTML = `
      <section class="hero"><div><p class="eyebrow">내 옷을 얼마나 입고 있을까</p><h1>룩북·착용 기록</h1>
        <p class="muted">저장한 코디 ${state.looks.length}개 · 착용 기록 ${state.wears.length}회</p></div>
        <button type="button" class="btn primary" data-go="board">새 코디 만들기</button></section>
      <section><div class="panel-head"><h2>저장한 코디</h2></div>
        ${looks ? `<div class="looks">${looks}</div>` : `<div class="empty">아직 저장한 코디가 없어요.<br><button type="button" class="btn sm" data-go="board">코디 보드로 가기</button></div>`}</section>
      <section class="section two">
        <div class="panel"><div class="cal-head"><h2>${y}년 ${m + 1}월</h2><div>
          <button type="button" class="btn sm ghost" data-act="cal-move" data-d="-1" aria-label="이전 달">${icon("left")}</button>
          <button type="button" class="btn sm ghost" data-act="cal-move" data-d="1" aria-label="다음 달">${icon("right")}</button></div></div>
          <div class="cal">${cells}</div></div>
        <div class="panel"><div class="panel-head"><h2>${ui.calDay ? `${dateKo(ui.calDay)}에 입은 옷` : "입은 옷"}</h2></div>${dayHtml}</div></section>
      <section class="section two">
        <div class="panel"><div class="panel-head"><h2>자주 입은 옷</h2></div>
          ${ranked.length ? `<div class="rank">${ranked.map((x) => `<button type="button" data-item="${x.id}" aria-label="${esc(x.name)}, 착용 ${st.get(x.id).n}회">
            <span class="thumb">${thumb(x)}</span><span><b style="font-size:14px">${esc(x.name)}</b><span class="track"><i style="width:${Math.round(st.get(x.id).n / max * 100)}%"></i></span></span>
            <b class="num">${st.get(x.id).n}회</b></button>`).join("")}</div>` : `<p class="muted">착용 기록이 쌓이면 보여 드려요.</p>`}</div>
        <div class="panel"><div class="panel-head"><h2>잠자는 옷</h2><span class="small muted">기록이 없는 옷 ${sleep.length}벌</span></div>
          ${sleep.length ? `<div class="thumbs">${sleep.slice(0, 14).map((x) => `<button type="button" data-item="${x.id}" aria-label="${esc(x.name)}"><span class="thumb">${thumb(x)}</span></button>`).join("")}</div>
            <p class="small muted" style="margin-top:12px">옷을 누르면 '이 옷으로 코디 추천'을 받을 수 있어요.</p>` : `<p class="muted">모든 옷을 한 번 이상 입었어요.</p>`}</div></section>`;
  }

  // ---------------------------------------------------------------- 화면 4: 옷 추가
  function addDraft() {
    if (!ui.add) { const sub = DATA.SUBCATEGORIES[0], r = DATA.RULES[sub];
      ui.add = { sub, name: "", color: "white", warmth: r.default_warmth, rain: r.default_rain_ok, photo: null, guessed: false }; }
    return ui.add;
  }
  function draftItem() {
    const d = addDraft(), r = DATA.RULES[d.sub];
    return { id: -999, name: d.name.trim() || `${C.COLOR_KO[d.color]} ${d.sub}`, category: r.main_category, subcategory: d.sub, color: d.color,
      warmth: d.warmth, rain_ok: d.rain, material: "other", active: true, photo: d.photo, added: TODAY };
  }
  function previewHtml() {
    const it = draftItem(), r = DATA.RULES[it.subcategory];
    return `<h2 style="margin-bottom:12px">미리 보기</h2>${card(it, { attr: "tabindex=\"-1\"", plain: true })}
      <div class="facts" style="margin-top:14px"><span class="tag">${C.seasonLabel(C.seasonsFor(it.subcategory))}</span>
        <span class="tag">착용 기온 ${tempRange(r)}</span>
        <span class="tag">두께 ${it.warmth} · ${WARMTH_KO[it.warmth]}</span><span class="tag">${it.rain_ok ? "비 와도 괜찮음" : "비에 약함"}</span></div>
      <p style="margin-top:10px">${FIT_TAG[fit(it)]()}</p>`;
  }
  function viewAdd() {
    const d = addDraft();
    const groups = DATA.MAIN_CATEGORIES.map((mc) => `<optgroup label="${CAT_KO[mc]}">${DATA.SUBCATEGORIES.filter((s) => DATA.RULES[s].main_category === mc)
      .map((s) => `<option value="${s}"${d.sub === s ? " selected" : ""}>${s}</option>`).join("")}</optgroup>`).join("");
    $("main").innerHTML = `
      <section class="hero"><div><p class="eyebrow">옷장 채우기</p><h1>옷 추가</h1><p class="muted">종류만 고르면 두께·계절·비 적합이 규칙표에서 자동으로 채워져요.</p></div></section>
      <div class="form"><div>
        <div class="field"><span class="lab">사진 (선택)</span>
          <label class="drop" for="add-file">${d.photo ? "다른 사진으로 바꾸기" : "옷 사진을 눌러서 고르세요"}<br><span class="small">사진은 이 기기 밖으로 보내지 않아요</span></label>
          <input type="file" id="add-file" accept="image/*" hidden>
          ${d.photo ? `<button type="button" class="btn sm ghost" data-act="add-nophoto" style="justify-self:start">사진 지우기</button>` : ""}
          <div class="help" aria-live="polite" id="prediction">${prediction(d)}</div></div>
        <div class="field"><label for="add-sub">종류</label><select class="input" id="add-sub">${groups}</select></div>
        <div class="field"><span class="lab" id="add-color-lab">색</span><div class="swatches" role="radiogroup" aria-labelledby="add-color-lab">${COLORS.map((k) =>
          `<label title="${C.COLOR_KO[k]}"><input type="radio" name="add-color" value="${k}"${d.color === k ? " checked" : ""} aria-label="${C.COLOR_KO[k]}"><span style="background:${G.fillOf(k)}"></span></label>`).join("")}</div></div>
        <div class="field"><label for="add-name">이름</label><input class="input" id="add-name" type="text" maxlength="30" value="${esc(d.name)}" placeholder="${esc(`${C.COLOR_KO[d.color]} ${d.sub}`)}" autocomplete="off">
          <p class="help">비워 두면 색과 종류로 이름을 지어요.</p></div>
        <div class="field"><span class="lab">두께</span><div class="seg" role="group" aria-label="두께">${[1, 2, 3, 4, 5].map((n) =>
          `<button type="button" data-act="add-warmth" data-v="${n}" aria-pressed="${d.warmth === n}">${n} · ${WARMTH_KO[n]}</button>`).join("")}</div></div>
        <div class="field"><label class="switch"><input type="checkbox" id="add-rain"${d.rain ? " checked" : ""}> 비 오는 날에도 입을 수 있어요</label></div>
        <button type="button" class="btn" data-act="compare">사기 전에 맞춰보기</button>
        <div id="comparison" role="status"></div>
        <button type="button" class="btn primary" data-act="add-save" style="min-height:48px;padding:0 26px">옷장에 넣기</button></div>
        <aside class="panel preview" id="add-preview" aria-label="미리 보기" aria-live="polite">${previewHtml()}</aside></div>`;
  }
  // 사진: 작게 줄여 저장하고 가운데 평균색으로 색을 추정
  let photoJob = 0, worker;
  function prediction(d) {
    if (!d.photo) return "사진을 올리면 AI가 종류를 제안해요. 직접 고를 수도 있어요.";
    if (d.pending) return "사진에서 옷 종류를 찾고 있어요…";
    if (!d.suggestions) return "분류 모델을 불러오지 못했어요. 종류를 직접 골라 주세요.";
    const prompt = d.suggestions[0][1] >= DATA.SURE_CONFIDENCE ? "AI 추천 · 종류와 색을 확인해 주세요." : "확신이 낮아요. 종류를 확인해 주세요.";
    return prompt + '<div class="chips">' + d.suggestions.map(([name, score]) =>
      `<button type="button" class="chip" data-act="suggestion" data-v="${esc(name)}" aria-pressed="${name === d.sub}">${esc(name)} ${Math.round(score * 100)}%</button>`
    ).join("") + "</div>";
  }

  function classify(img, draft, job) {
    if (location.protocol === "file:") return;
    draft.pending = true;
    const done = (suggestions) => {
      if (job !== photoJob || ui.add !== draft) return;
      draft.pending = false;
      draft.suggestions = suggestions;
      if (suggestions && !draft.manual) {
        const [name] = suggestions[0], rule = DATA.RULES[name];
        if (rule) Object.assign(draft, {sub: name, warmth: rule.default_warmth, rain: rule.default_rain_ok});
      }
      if (ui.view === "add") render();
    };
    try {
      const cv = document.createElement("canvas");
      cv.width = cv.height = 224;
      const g = cv.getContext("2d");
      g.imageSmoothingQuality = "high";
      g.drawImage(img, 0, 0, 224, 224);
      worker = new Worker("src/classify-worker.js");
      worker.onmessage = e => done(e.data);
      worker.onerror = () => done(null);
      worker.postMessage(g.getImageData(0, 0, 224, 224).data);
    } catch { done(null); }
  }

  function readPhoto(file) {
    if (!file || !/^image\//.test(file.type)) return;
    const job = ++photoJob, draft = addDraft();
    if (worker) worker.terminate();
    draft.pending = false;
    const fr = new FileReader();
    const failed = () => { if (job === photoJob) toast("사진을 열 수 없어요. 다른 파일을 골라 주세요."); };
    fr.onerror = failed;
    fr.onload = () => { const img = new Image();
      img.onerror = failed;
      img.onload = () => {
        if (job !== photoJob || ui.add !== draft) return;
        const k = Math.min(1, 420 / Math.max(img.width, img.height)), w = Math.round(img.width * k), h = Math.round(img.height * k);
        const cv = document.createElement("canvas"); cv.width = w; cv.height = h;
        const g = cv.getContext("2d"); g.drawImage(img, 0, 0, w, h);
        const d = g.getImageData(Math.round(w * 0.3), Math.round(h * 0.3), Math.max(1, Math.round(w * 0.4)), Math.max(1, Math.round(h * 0.4))).data;
        let r = 0, gr = 0, b = 0; const n = d.length / 4;
        for (let i = 0; i < d.length; i += 4) { r += d[i]; gr += d[i + 1]; b += d[i + 2]; }
        const hex = "#" + [r, gr, b].map((v) => Math.round(v / n).toString(16).padStart(2, "0")).join("");
        const a = addDraft(); a.photo = cv.toDataURL("image/jpeg", 0.82); a.color = C.hexToName(hex) || a.color; a.guessed = true;
        a.suggestions = null;
        a.manual = false;
        classify(img, a, job);
        render();
      };
      img.src = fr.result; };
    fr.readAsDataURL(file);
  }

  // ---------------------------------------------------------------- 화면 5: 프로필
  function viewProfile() {
    $("main").innerHTML = `
      <section class="hero"><div><p class="eyebrow">내 설정</p><h1>프로필</h1><p class="muted">체질과 색감은 바로 전 화면에 적용돼요.</p></div></section>
      <div class="panel"><div class="panel-head"><h2>화면 색감</h2><span class="small muted">내 옷장 분위기를 골라 보세요</span></div>
        <div class="themes" role="group" aria-label="화면 색감">${Object.entries(THEMES).map(([k, t]) => `<button type="button" class="theme" data-act="theme" data-v="${k}" aria-pressed="${state.theme === k}">
          <span class="pv" style="background:${t.bg}"><i style="background:${t.tile}"></i><i style="background:${t.tile}"></i><i style="background:${t.tile}"></i><b style="background:${t.accent}"></b></span>
          <span class="tx" style="display:block"><b>${t.name}${state.theme === k ? icon("check") : ""}</b><span>${t.note}</span></span></button>`).join("")}</div></div>
      <div class="panel"><div class="panel-head"><h2>나에 대해</h2></div>
        <div class="field" style="max-width:320px"><label for="pf-name">이름</label><input class="input" id="pf-name" type="text" maxlength="12" value="${esc(state.name)}" placeholder="옷장 이름에 쓰여요" autocomplete="off"></div>
        <div class="field"><span class="lab">추위·더위</span><div class="seg" role="group" aria-label="추위·더위를 타는 정도">${DATA.THERMAL_TYPES.map((t, i) =>
          `<button type="button" data-act="thermal" data-v="${i}" aria-pressed="${state.thermal === i}">${t[0]}</button>`).join("")}</div>
          <p class="help">추천 기준 기온을 체질에 맞게 조금 올리거나 내려요.</p></div>
        <div class="field" style="margin-bottom:0"><span class="lab">처음 옷장</span><div class="seg" role="group" aria-label="처음 옷장">${[["male", "남성 기본 30벌"], ["female", "여성 기본 30벌"]].map(([v, t]) =>
          `<button type="button" data-act="gender" data-v="${v}" aria-pressed="${state.gender === v}">${t}</button>`).join("")}</div>
          <p class="help">바꾸면 옷장과 기록이 처음 상태로 돌아가요.</p></div></div>
      <div class="panel"><div class="panel-head"><h2>웹 옷장 안내</h2></div>
        <ul class="why" style="margin-top:0">
          <li>코디 추천·점수·빈틈 진단은 저장소의 추천 엔진과 규칙표를 그대로 써요.</li>
          <li>옷 사진은 이 기기에서 분석해요. 이전 버전의 옷장은 처음 한 번 복사하고 이후 따로 저장해요.</li>
          <li>옷 그림은 종류와 색에 맞춰 그린 그림이에요. 사진을 올린 옷은 사진으로 보여요.</li></ul>
        <div class="board-act">
          <button type="button" class="btn ghost danger" data-act="reset">처음 상태로 되돌리기</button></div></div>`;
  }

  // ---------------------------------------------------------------- 옷 상세
  let sheetFrom = null;
  function renderSheet() {
    const it = ui.sheet === null ? null : byId(ui.sheet), sh = $("sheet");
    $("sheet-back").hidden = sh.hidden = !it;
    document.body.style.overflow = it ? "hidden" : "";
    if (!it) return;
    const s = stats().get(it.id), r = C.ruleFor(it.subcategory);
    const mate = it.active ? L.complete(active(), [it], weatherArgs()) : null;
    const partners = mate && mate.ok ? mate.result.pieces.filter((p) => +p.id !== +it.id) : [];
    sh.innerHTML = `<div class="sheet-in">
      <div class="sheet-bar"><span class="small muted">${CAT_KO[it.category]}</span><button type="button" class="btn sm ghost" id="sheet-close" data-act="close-sheet" aria-label="닫기">${icon("x")}</button></div>
      <div class="tile">${thumb(it)}</div>
      <h2 id="sheet-title">${esc(it.name)}</h2>
      <div class="facts"><span class="tag"><i class="dot" style="background:${G.fillOf(it.color)}"></i>${esc(colorKo(it.color))}</span><span class="tag">${esc(canon(it.subcategory))}</span>
        <span class="tag">두께 ${it.warmth} · ${WARMTH_KO[it.warmth] || ""}</span><span class="tag">${C.seasonLabel(C.itemSeasons(it))}</span><span class="tag">${it.rain_ok ? "비 와도 괜찮음" : "비에 약함"}</span></div>
      <p style="margin-top:12px">${it.active ? FIT_TAG[fit(it)]() : '<span class="tag">보관 중인 옷</span>'}
        <span class="small muted" style="margin-left:6px">${s ? `착용 ${s.n}회 · 마지막 ${dateKo(s.last)}` : "아직 입은 기록이 없어요"}</span></p>
      ${it.active ? `<div class="sheet-act"><button type="button" class="btn primary" data-act="rec-with" data-id="${it.id}">이 옷으로 코디 추천</button>
        <button type="button" class="btn" data-act="put" data-id="${it.id}">코디 보드에 올리기</button></div>` : ""}
      ${it.active ? `<div class="sheet-sub"><h3>오늘 함께 입기 좋은 옷</h3>${partners.length
        ? `<div class="thumbs">${sorted(partners).map((p) => `<button type="button" data-item="${p.id}" aria-label="${esc(p.name)}" title="${esc(p.name)}"><span class="thumb">${thumb(p)}</span></button>`).join("")}</div>
           <p class="small muted" style="margin-top:8px">${esc(wxLine())} 기준 ${Math.round(mate.result.score * 100)}점 코디예요.</p>`
        : `<p class="small muted">${mate && mate.why ? mate.why.map(esc).join(" ") : ""}</p>`}</div>` : ""}
      <div class="sheet-sub"><details class="manage"><summary>옷 정보 관리</summary>
        <div class="field" style="margin:10px 0 0"><label for="sheet-name">이름</label><input class="input" id="sheet-name" type="text" maxlength="30" value="${esc(it.name)}" autocomplete="off"></div>
        <div class="row"><button type="button" class="btn sm" data-act="rename" data-id="${it.id}">이름 저장</button>
          <button type="button" class="btn sm" data-act="toggle-active" data-id="${it.id}">${it.active ? "보관하기 (추천에서 빼기)" : "다시 꺼내기"}</button>
          <button type="button" class="btn sm ghost danger" data-act="delete" data-id="${it.id}">삭제</button></div>
        ${r ? `<p class="small muted" style="margin-top:10px">규칙표 기준 착용 기온 ${tempRange(r)}</p>` : ""}</details></div></div>`;
  }
  function openSheet(id, from) {
    if (ui.sheet === null) sheetFrom = from || null;
    ui.sheet = +id; renderSheet();
    $("sheet").scrollTop = 0; $("sheet-close").focus();
  }
  function closeSheet() {
    if (ui.sheet === null) return;
    ui.sheet = null; renderSheet();
    const back = sheetFrom && document.querySelector(sheetFrom);
    if (back) back.focus({ preventScroll: true });
    sheetFrom = null;
  }

  // ---------------------------------------------------------------- 그리기
  function applyTheme() {
    const t = THEMES[state.theme] || THEMES.ivory, root = document.documentElement;
    for (const [k, v] of Object.entries(VARS)) root.style.setProperty(v, t[k]);
    root.style.colorScheme = t.dark ? "dark" : "light";
    root.dataset.theme = state.theme;
  }
  // 다시 그린 뒤에도 키보드 위치가 유지되게 누른 버튼을 찾아 둠
  function keyOf(el) {
    if (!el || el === document.body || !el.dataset) return null;
    if (el.id) return "#" + CSS.escape(el.id);
    const d = Object.entries(el.dataset);
    if (!d.length) return null;
    return el.tagName.toLowerCase() + d.map(([k, v]) => `[data-${k.replace(/[A-Z]/g, (c) => "-" + c.toLowerCase())}="${CSS.escape(v)}"]`).join("");
  }
  const VIEW_FN = { closet: viewCloset, board: viewBoard, lookbook: viewLookbook, add: viewAdd, profile: viewProfile };
  function render() {
    const key = keyOf(document.activeElement);
    applyTheme(); renderNav(); renderWxBtn(); renderWxPanel();
    VIEW_FN[ui.view]();
    if (ui.sheet !== null) renderSheet();
    const el = key && document.querySelector(key);
    if (el && el !== document.activeElement) el.focus({ preventScroll: true });
  }
  function go(view) {
    if (!Object.hasOwn(VIEW_FN, view)) view = "closet";
    if (location.hash.slice(1) !== view) { location.hash = view; return; }
    ui.view = view; ui.wxOpen = false; ui.sheet = null; renderSheet();
    render(); window.scrollTo(0, 0);
  }
  window.addEventListener("hashchange", () => {
    const v = location.hash.slice(1).split("?")[0];
    ui.view = Object.hasOwn(VIEW_FN, v) ? v : "closet"; ui.wxOpen = false; ui.sheet = null; renderSheet();
    render(); window.scrollTo(0, 0);
  });

  // ---------------------------------------------------------------- 동작
  const idsOf = (el) => el.dataset.ids.split(",").map(Number);
  function wear(ids) {
    const key = ids.slice().sort((x, y) => x - y).join(",");
    if (state.wears.some((w) => w.date === TODAY && w.ids.join(",") === key)) return toast("오늘 이미 기록한 코디예요.");
    const rec = { date: TODAY, ids: key.split(",").map(Number), t: state.weather.a, purpose: state.weather.purpose };
    state.wears.push(rec);
    if (!save()) { state.wears.pop(); return; }
    render();
    toast("오늘 입은 코디로 기록했어요.", () => { state.wears = state.wears.filter((w) => w !== rec); });
  }
  function saveLook(ids) {
    const key = ids.slice().sort((x, y) => x - y).join(",");
    if (state.looks.some((k) => k.ids.join(",") === key)) return toast("이미 룩북에 있는 코디예요.");
    const ev = L.evaluate(piecesOf(ids), weatherArgs());
    if (!ev.ok) return toast("완성된 코디만 저장할 수 있어요.");
    const w = state.weather, look = { id: state.lookSeq++, ids: key.split(",").map(Number), date: TODAY, t: w.a, purpose: w.purpose, rain: w.rain, score: ev.result.score };
    state.looks.push(look);
    if (!save()) { state.looks.pop(); state.lookSeq--; return; }
    render();
    toast("룩북에 저장했어요.", () => { state.looks = state.looks.filter((k) => k !== look); });
  }
  function fill() {
    const b = boardItems(), fixed = boardPieces(b);
    if (!fixed.length) {
      const out = top3();
      if (!out.results.length) { ui.boardMsg = out.warnings.length ? out.warnings : ["오늘 조건에 맞는 코디를 만들지 못했어요."]; return render(); }
      setBoard(out.results[0].pieces); save(); render();
      return toast("오늘 날씨에 가장 잘 맞는 코디로 채웠어요.");
    }
    const r = L.complete(active(), fixed, weatherArgs());
    if (!r.ok) { ui.boardMsg = r.why; return render(); }
    const added = r.result.pieces.length - fixed.length;
    setBoard(r.result.pieces); save(); render();
    toast(added > 0 ? `고른 옷은 그대로 두고 ${added}칸을 채웠어요.` : "오늘은 겉옷 없이도 충분해서 그대로 뒀어요.");
  }
  function pick(id) {
    const it = byId(id), b = state.board;
    if (!it) return;
    const s = it.category === "원피스" ? "상의" : it.category;
    if (s === "상의") b.이너 = null;
    if (+b[s] === +it.id) b[s] = null;
    else {
      b[s] = it.id;
      if (it.category === "원피스") b.하의 = null;
      if (s === "하의" && b.상의 !== null && (byId(b.상의) || {}).category === "원피스") b.상의 = null;
      const bi = boardItems(), dress = bi.상의 && bi.상의.category === "원피스";
      const next = ["상의", "하의", "신발", "아우터"].find((k) => !bi[k] && !(k === "하의" && dress));
      if (next && ui.slot === s) ui.slot = next;
    }
    ui.boardMsg = null; ui.tryon = false; save(); render();
  }
  function removeItem(id) {
    const it = byId(id), idx = state.items.indexOf(it), board = { ...state.board };
    state.items.splice(idx, 1);
    for (const s of SLOTS) if (+state.board[s] === +id) state.board[s] = null;
    ui.sheet = null; renderSheet(); save(); render();
    toast(`${it.name}${C.josa(it.name, "을", "를")} 삭제했어요.`, () => { state.items.splice(idx, 0, it); state.board = board; });
  }

  const ACT = {
    suggestion: (el) => {
      $("add-sub").value = el.dataset.v;
      $("add-sub").dispatchEvent(new Event("change", { bubbles: true }));
    },
    dislike: (el) => {
      const key = C.outfitKey(piecesOf(idsOf(el)));
      state.disliked ||= [];
      state.disliked.push(key);
      save(); render();
      toast("추천에서 제외했어요.", () => { state.disliked = state.disliked.filter(k => k !== key); });
    },
    compare: () => {
      const [,cold,heat] = DATA.THERMAL_TYPES[state.thermal];
      const r = C.candidateReport(draftItem(), active(), {cold, heat});
      const labels = {dup: "비슷한 옷 있음", none: "맞춰 입을 옷 없음", gap: "옷장 빈 곳을 채움", fit: "잘 어울림"};
      const names = r.partners.map(id => byId(id)?.name).filter(Boolean);
      $("comparison").textContent = labels[r.verdict[0]] + " · " + r.verdict[1] +
        (names.length ? " · 함께 입을 옷 " + names.slice(0, 5).join(", ") : "");
    },
    cat: (el) => { ui.cat = el.dataset.v; renderGrid(); refocus(el); },
    only: (el) => { ui.only = ui.only === el.dataset.v ? "" : el.dataset.v; render(); },
    "reset-filter": () => { ui.cat = "전체"; ui.q = ""; ui.only = ""; render(); },
    preset: (el) => { const p = PRESETS[+el.dataset.i]; Object.assign(state.weather, { t: p.t, a: p.a, rain: p.rain, late: !!p.late, l: p.late ? p.l : p.a - 6, preset: +el.dataset.i }); save(); render(); },
    purpose: (el) => { state.weather.purpose = el.dataset.v; ui.boardMsg = null; save(); render(); },
    slot: (el) => { ui.slot = el.dataset.slot; render(); },
    "remove-inner": () => { state.board.이너 = null; save(); render(); },
    "clear-slot": (el) => { if (el.dataset.slot === "상의") state.board.이너 = null; state.board[el.dataset.slot] = null; ui.slot = el.dataset.slot; ui.boardMsg = null; ui.tryon = false; save(); render(); },
    "clear-board": () => { setBoard([]); ui.slot = "상의"; save(); render(); },
    pick: (el) => pick(+el.dataset.id),
    fill,
    tryon: () => { ui.tryon = !ui.tryon; render(); },
    load: (el) => { const ps = piecesOf(idsOf(el)); setBoard(ps); save();
      if (ui.view === "board") { render(); window.scrollTo({ top: 0, behavior: "smooth" }); } else go("board"); },
    wear: (el) => wear(idsOf(el)),
    "save-look": (el) => saveLook(idsOf(el)),
    "wear-board": () => wear(L.pieceIds(boardPieces(boardItems()))),
    "save-board": () => saveLook(L.pieceIds(boardPieces(boardItems()))),
    "del-look": (el) => { const k = state.looks.find((x) => x.id === +el.dataset.look), i = state.looks.indexOf(k);
      state.looks.splice(i, 1); save(); render(); toast("룩북에서 삭제했어요.", () => { state.looks.splice(i, 0, k); }); },
    "del-wear": (el) => { const w = state.wears.find((x) => x.date === el.dataset.date && x.ids.join(",") === el.dataset.ids), i = state.wears.indexOf(w);
      state.wears.splice(i, 1); save(); render(); toast("착용 기록을 지웠어요.", () => { state.wears.splice(i, 0, w); }); },
    "cal-day": (el) => { ui.calDay = el.dataset.date; render(); },
    "cal-move": (el) => { const d = new Date(ui.cal.y, ui.cal.m + +el.dataset.d, 1); ui.cal = { y: d.getFullYear(), m: d.getMonth() }; ui.calDay = null; render(); },
    "add-warmth": (el) => { addDraft().manual = true; addDraft().warmth = +el.dataset.v; render(); },
    "add-nophoto": () => { const a = addDraft(); photoJob++; if (worker) worker.terminate(); a.photo = null; a.guessed = false; render(); },
    "add-save": () => { const it = draftItem(); it.id = state.nextId++; state.items.push(it);
      if (!save()) { state.items.pop(); state.nextId--; return; }
      ui.add = null; ui.cat = "전체"; ui.only = ""; ui.q = ""; ui.sort = "recent";
      go("closet"); toast(`${it.name}${C.josa(it.name, "을", "를")} 옷장에 넣었어요.`, () => { state.items = state.items.filter((x) => x !== it); }); },
    theme: (el) => { state.theme = el.dataset.v; save(); render(); },
    thermal: (el) => { state.thermal = +el.dataset.v; save(); render(); },
    gender: (el) => { if (state.gender === el.dataset.v || !confirm("등록한 옷과 룩북, 착용 기록을 지우고 기본 옷장으로 바꿀까요?")) return; const prev = state; state = fresh(el.dataset.v, prev); save(); render();
      toast("옷장을 새 기본 30벌로 바꿨어요.", () => { state = prev; }); },
    reset: () => { if (!confirm("옷장과 모든 기록을 초기화할까요?")) return; const prev = state; state = fresh(prev.gender); ui.add = null; save(); render(); toast("처음 상태로 되돌렸어요.", () => { state = prev; }); },
    "close-sheet": closeSheet,
    "rec-with": (el) => { const it = byId(+el.dataset.id), r = L.complete(active(), [it], weatherArgs());
      if (r.ok) setBoard(r.result.pieces); else { setBoard([it]); ui.boardMsg = r.why; }
      ui.slot = it.category === "원피스" ? "상의" : it.category; save(); go("board");
      if (r.ok) toast(`${it.name}에 맞춰 나머지를 채웠어요.`); },
    put: (el) => { const it = byId(+el.dataset.id), s = it.category === "원피스" ? "상의" : it.category;
      if (+state.board[s] !== +it.id) { ui.slot = s; pick(it.id); } ui.slot = s; go("board"); },
    rename: (el) => { const v = $("sheet-name").value.trim(); if (!v) return toast("이름을 입력해 주세요."); byId(+el.dataset.id).name = v; save(); render(); toast("이름을 바꿨어요."); },
    "toggle-active": (el) => { const it = byId(+el.dataset.id); it.active = !it.active; save(); render(); toast(it.active ? "다시 옷장에 꺼냈어요." : "보관했어요. 추천에서 빠져요."); },
    delete: (el) => removeItem(+el.dataset.id),
  };
  function refocus(el) { const k = keyOf(el), n = k && document.querySelector(k); if (n) n.focus({ preventScroll: true }); }

  document.addEventListener("click", (e) => {
    const t = e.target.closest("[data-act],[data-go],[data-item]");
    if (e.target.id === "sheet-back") return closeSheet();
    if (ui.wxOpen && !e.target.closest("#wx-panel,#wx-btn")) { ui.wxOpen = false; renderWxBtn(); renderWxPanel(); }  // 바깥을 누르면 날씨 칸 닫기
    if (!t || t.disabled) return;
    if (t.dataset.act) return ACT[t.dataset.act](t, e);
    if (t.dataset.go) return go(t.dataset.go);
    if (t.dataset.item) return openSheet(t.dataset.item, keyOf(t));
  });
  $("wx-btn").addEventListener("click", () => { ui.wxOpen = !ui.wxOpen; renderWxBtn(); renderWxPanel(); });

  // 입력 중인 칸은 다시 그리지 않음 (한글 조합이 끊기지 않게)
  document.addEventListener("input", (e) => {
    const el = e.target, w = state.weather;
    if (el.id === "q") { ui.q = el.value; renderGrid(); }
    else if (el.id === "wx-t") { w.t = +el.value; w.preset = -1; $("wx-t-out").textContent = `${fmtT(w.t)}℃`; ui.boardMsg = null; memo = {}; renderWxBtn(); VIEW_FN[ui.view](); }
    else if (el.id === "wx-a") { w.a = +el.value; w.preset = -1; $("wx-a-out").textContent = `${fmtT(w.a)}℃`; ui.boardMsg = null; memo = {}; renderWxBtn(); VIEW_FN[ui.view](); }
    else if (el.id === "wx-l") { w.l = +el.value; w.preset = -1; $("wx-l-out").textContent = `${fmtT(w.l)}℃`; memo = {}; renderWxBtn(); VIEW_FN[ui.view](); }
    else if (el.id === "add-name") { addDraft().name = el.value; $("add-preview").innerHTML = previewHtml(); }
    else if (el.id === "pf-name") { state.name = el.value.trim(); save(); }
  });
  document.addEventListener("change", (e) => {
    const el = e.target, w = state.weather;
    if (el.id === "sort") { ui.sort = el.value; renderGrid(); }
    else if (el.id === "wx-t" || el.id === "wx-a" || el.id === "wx-l") save();
    else if (el.id === "wx-rain") { w.rain = el.checked; w.preset = -1; save(); render(); }
    else if (el.id === "wx-late") { w.late = el.checked; w.preset = -1; save(); render(); }
    else if (el.id === "add-sub") { const a = addDraft(), r = DATA.RULES[el.value]; a.manual = true; a.sub = el.value; a.warmth = r.default_warmth; a.rain = r.default_rain_ok; render(); }
    else if (el.name === "add-color") { const a = addDraft(); a.color = el.value; a.guessed = false;
      $("add-preview").innerHTML = previewHtml(); $("add-name").placeholder = `${C.COLOR_KO[a.color]} ${a.sub}`; }
    else if (el.id === "add-rain") { addDraft().manual = true; addDraft().rain = el.checked; $("add-preview").innerHTML = previewHtml(); }
    else if (el.id === "add-file") readPhoto(el.files[0]);
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      if (ui.sheet !== null) closeSheet();
      else if (ui.wxOpen) { ui.wxOpen = false; renderWxBtn(); renderWxPanel(); $("wx-btn").focus(); }
    }
    if (e.key === "Tab" && ui.sheet !== null) {  // 옷 상세가 열려 있으면 그 안에서만 이동
      const f = [...$("sheet").querySelectorAll("button,input,summary")].filter((x) => x.offsetParent !== null);
      if (!f.length) return;
      const first = f[0], last = f[f.length - 1];
      if (!$("sheet").contains(document.activeElement)) { e.preventDefault(); first.focus(); }
      else if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
      else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
    }
  });

  // ---------------------------------------------------------------- 시작
  const q = new URLSearchParams(location.hash.split("?")[1] || "");
  const v0 = location.hash.slice(1).split("?")[0];
  if (["shop", "photo", "rec", "settings"].includes(v0)) { location.replace("classic.html#" + v0); return; }
  ui.view = Object.hasOwn(VIEW_FN, v0) ? v0 : "closet";
  if (Object.hasOwn(THEMES, q.get("theme"))) state.theme = q.get("theme");   // 주소로 색감 미리 보기 (#closet?theme=forest)
  render();
})();
