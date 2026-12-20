// 옷장 화면 계산 — 점수·추천은 전부 저장소의 추천 엔진(web/src/closet.js)을 그대로 부름
(function (root) {
  "use strict";

  function create(C) {
    const D = C.D;
    const INCOMP = new Set(D.INCOMPATIBLE_PAIRS.map((p) => p.slice().sort().join("|")));
    const canon = (s) => (s && D.LEGACY_RENAMES[s]) || s;
    const WEAK = 0.7;  // 빈틈 진단에서 '약함'으로 보는 점수

    // 날씨·체질 → 엔진 인자
    function args(w, thermal) {
      const [, cold, heat] = D.THERMAL_TYPES[thermal];
      return { temperature: w.t, apparent: w.a, rain: !!w.rain, purpose: w.purpose, cold, heat,
        later: w.late ? { temperature: w.l, apparent: w.l, label: "저녁" } : null };
    }

    const pairBad = (x, y) => INCOMP.has([canon(x.subcategory), canon(y.subcategory)].sort().join("|"));
    const eun = (w) => C.josa(w, "은", "는");

    // 고른 옷이 왜 안 되는지 설명
    function explain(fixed, ctx, warnings) {
      const why = [], t = Math.round(ctx.t_filter);
      for (const p of fixed) {
        const f = C.itemFlags(p, ctx);
        if (f === null) why.push(`${p.name}${eun(p.name)} '${ctx.purpose}'에는 추천하지 않는 옷이에요.`);
        else if (f[1]) why.push(`${p.name}${eun(p.name)} 추천 기준 ${t}℃에는 맞지 않는 옷이에요.`);
      }
      for (let i = 0; i < fixed.length; i++)
        for (let j = i + 1; j < fixed.length; j++)
          if (pairBad(fixed[i], fixed[j]))
            why.push(`${fixed[i].name}${C.josa(fixed[i].name, "과", "와")} ${fixed[j].name}${eun(fixed[j].name)} 함께 입기 어색한 조합이에요.`);
      if (!why.length) why.push(...(warnings || []).filter((w) => w !== D.NO_COMBO));
      if (!why.length) why.push("이 조합으로는 코디를 완성하지 못했어요. 다른 옷을 골라 보세요.");
      return why;
    }

    // 완성된 코디에 붙이는 주의 문구.
    // 엔진의 경고는 '넘겨받은 옷 목록'을 옷장 전체로 보고 쓰는 말이라, 여기서는 고른 옷 기준으로 다시 씀
    function notes(pieces, ctx) {
      const out = [], t = Math.round(ctx.t_filter), outer = pieces.find((p) => p.category === "아우터");
      if (!outer && ctx.t_filter <= D.OUTER_REQUIRED_AT) out.push(`추천 기준 ${t}℃라 겉옷이 필요해요. 겉옷 칸을 채워 보세요.`);
      else if (outer && ctx.t_filter <= D.THICK_OUTER_AT && Math.round(+outer.warmth) < D.THICK_LEVEL)
        out.push(`추천 기준 ${t}℃에는 코트·패딩처럼 두꺼운 겉옷이 더 좋아요.`);
      for (const p of pieces) {
        const f = C.itemFlags(p, ctx);
        if (!f) continue;
        if (f[1]) out.push(`${p.name}${eun(p.name)} 추천 기준 ${t}℃에는 맞지 않는 옷이에요.`);
        else if (f[0]) out.push(`${p.name}${eun(p.name)} '${ctx.purpose}'에 딱 맞는 옷은 아니에요.`);
      }
      for (let i = 0; i < pieces.length; i++)
        for (let j = i + 1; j < pieces.length; j++)
          if (pairBad(pieces[i], pieces[j])) out.push(`${pieces[i].name}${C.josa(pieces[i].name, "과", "와")} ${pieces[j].name}${eun(pieces[j].name)} 평소엔 피하는 조합이에요.`);
      return out;
    }

    // 고른 옷은 그대로 두고 빈 부위를 엔진이 채움.
    // 고른 종류에는 고른 옷만 남겨 엔진에 넘김 → 점수·순위는 엔진 계산 그대로
    function complete(items, fixed, a) {
      const cats = new Set(fixed.map((p) => p.category));
      const hasDress = cats.has("원피스"), hasSep = cats.has("상의") || cats.has("하의");
      const ids = fixed.map((p) => +p.id);
      const pool = items.filter((x) => {
        if (ids.includes(+x.id)) return true;
        if (cats.has(x.category)) return false;
        if (hasDress && (x.category === "상의" || x.category === "하의")) return false;
        if (hasSep && x.category === "원피스") return false;
        return true;
      });
      const out = C.recommend(pool, { ...a, all: true });
      const maxTops = Math.max(1, fixed.filter((p) => p.category === "상의").length);  // 보드에는 상의 칸이 하나라 새로 겹쳐 입히지는 않음
      const hit = out.results.find((r) => ids.every((id) => r.pieces.some((p) => +p.id === id))
        && r.pieces.filter((p) => p.category === "상의").length <= maxTops);
      if (hit) return { ok: true, result: hit, warnings: notes(hit.pieces, out.context), context: out.context };
      return { ok: false, why: explain(fixed, out.context, out.warnings), context: out.context };
    }

    // 직접 고른 코디의 점수 — 고른 옷만 엔진에 넘김
    function evaluate(pieces, a) {
      const cats = new Set(pieces.map((p) => p.category));
      const done = cats.has("신발") && (cats.has("원피스") || (cats.has("상의") && cats.has("하의")));
      if (!done) return { ok: false, incomplete: true };
      return complete(pieces, pieces, a);
    }

    // 계절 × 외출 목적별로 지금 옷장의 최고 점수
    function gaps(items, thermal) {
      const [, cold, heat] = D.THERMAL_TYPES[thermal];
      const base = C.baseline(items, { cold, heat }), cells = [];
      for (const season of D.SEASONS) for (const purpose of D.PURPOSES) {
        let best = null;
        for (const t of D.SEASON_TEMPS[season]) {
          const b = base.get(`${t}|${purpose}`).best;
          if (b !== null) best = best === null ? b : Math.max(best, b);
        }
        cells.push({ season, purpose, best, level: best === null ? "none" : best < WEAK ? "weak" : "ok" });
      }
      return cells;
    }

    // 착용 기록 모음: 옷 id → { n, last }
    function wearStats(wears) {
      const m = new Map();
      for (const w of wears) for (const id of w.ids) {
        const s = m.get(id) || { n: 0, last: "" };
        s.n++; if (w.date > s.last) s.last = w.date;
        m.set(id, s);
      }
      return m;
    }

    const pieceIds = (pieces) => pieces.map((p) => +p.id).sort((x, y) => x - y);

    return { args, complete, evaluate, gaps, wearStats, pieceIds, WEAK };
  }

  const api = { create };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.Wardrobe = api;
})(typeof self !== "undefined" ? self : this);
