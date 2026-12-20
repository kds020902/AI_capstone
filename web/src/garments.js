// 옷 그림 — 사진이 없는 옷을 종류별 모양 + 실제 색으로 그림 (외부 이미지 없음)
(function (root) {
  "use strict";

  const BASE = { black: "#26272c", white: "#f8f7f3", gray: "#9a9ca3" };

  function create(palette, normalizeColor, canon) {
    const SW = Object.assign({}, BASE);
    for (const [k, [r, g, b]] of Object.entries(palette)) SW[k] = "#" + [r, g, b].map((v) => v.toString(16).padStart(2, "0")).join("");

    const rgb = (hex) => [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16));
    const hex = (c) => "#" + c.map((v) => Math.round(Math.min(255, Math.max(0, v))).toString(16).padStart(2, "0")).join("");
    const mix = (a, b, t) => hex(rgb(a).map((v, i) => v + (rgb(b)[i] - v) * t));
    const lum = (h) => { const [r, g, b] = rgb(h); return (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255; };

    // 옷 색 → 채움색. 사진 등록 옷은 hex 그대로, 이름이면 기준색
    function fillOf(color) {
      const s = String(color || "").trim();
      if (/^#[0-9a-fA-F]{6}$/.test(s)) return s.toLowerCase();
      return SW[normalizeColor(color)] || "#b9b6ae";
    }

    // ------------------------------------------------------------ 상의·겉옷 몸판
    function body(o) {
      const cx = 60, w = o.w || 25, L = cx - w, R = cx + w, hem = o.hem || 112, ny = 24, nw = o.nw || 11;
      const nl = cx - nw, nr = cx + nw;
      let d;
      if (o.sleeve === "none") {
        d = `M${nl} ${ny} L${L + 5} 29 Q${L + 9} 44 ${L} 58 L${L + (o.flare || 0) * -1} ${hem} H${R + (o.flare || 0)} L${R} 58 Q${R - 9} 44 ${R - 5} 29 L${nr} ${ny}`;
      } else {
        const long = o.sleeve === "long";
        const ox = long ? L - 21 : L - 19, oy = long ? Math.min(hem - 12, 104) : 53;
        const ix = long ? L - 9 : L - 8, iy = long ? oy + 5 : 61;
        d = `M${nl} ${ny} L${L - 2} 30 L${ox} ${oy} L${ix} ${iy} L${L} 54 L${L} ${hem} H${R} L${R} 54 L${120 - ix} ${iy} L${120 - ox} ${oy} L${R + 2} 30 L${nr} ${ny}`;
        if (long) o.cuff = [ox, oy, ix, iy];
      }
      d += o.neck === "v" ? ` L${cx} ${ny + (o.vdepth || 20)} Z` : ` Q${cx} ${ny + (o.scoop || 11)} ${nl} ${ny} Z`;
      return { d, L, R, hem, ny, nl, nr, cx, cuff: o.cuff || null };
    }

    const rib = (y, L, R) => `M${L} ${y} H${R}`;

    const TOPS = {
      "반팔 티셔츠": (p) => { const b = body({ sleeve: "short" }); p.shape(b.d); p.line(`M${b.nl - 1} 25 Q60 39 ${b.nr + 1} 25`); },
      "긴팔 티셔츠": (p) => { const b = body({ sleeve: "long" }); p.shape(b.d); p.line(`M${b.nl - 1} 25 Q60 39 ${b.nr + 1} 25`); p.cuffs(b); },
      "기능성 티셔츠": (p) => { const b = body({ sleeve: "short", w: 24 }); p.shape(b.d); p.line(`M${b.nl - 1} 25 Q60 39 ${b.nr + 1} 25 M36 40 L40 108 M84 40 L80 108`); },
      "민소매": (p) => { const b = body({ sleeve: "none", w: 22, scoop: 18, nw: 12 }); p.shape(b.d); p.line(`M47 25 Q60 46 73 25`); },
      "셔츠": (p) => { const b = body({ sleeve: "long", neck: "v", vdepth: 14 }); p.shape(b.d); p.collar(); p.line(`M60 38 V112`); p.buttons(60, [50, 64, 78, 92]); p.cuffs(b); p.line(`M68 56 h10 v9 h-10 z`); },
      "블라우스": (p) => { const b = body({ sleeve: "long", neck: "v", vdepth: 16, w: 26 }); p.shape(b.d); p.line(`M49 24 Q52 34 60 40 Q68 34 71 24 M60 40 V112 M60 44 q-6 6 -4 14 M60 44 q6 6 4 14`); p.cuffs(b); },
      "폴로": (p) => { const b = body({ sleeve: "short", neck: "v", vdepth: 12 }); p.shape(b.d); p.collar(); p.line(`M57 36 V56 H63 V36`); p.buttons(60, [42, 50]); },
      "맨투맨": (p) => { const b = body({ sleeve: "long", w: 27, hem: 110 }); p.shape(b.d); p.line(`M${b.nl - 1} 25 Q60 40 ${b.nr + 1} 25 M54 33 L60 41 L66 33`); p.cuffs(b, 5); p.line(rib(104, b.L, b.R)); },
      "후드티": (p) => { const b = body({ sleeve: "long", w: 27, hem: 110 }); p.hood(); p.shape(b.d); p.line(`M${b.nl - 1} 25 Q60 42 ${b.nr + 1} 25 M56 38 V56 M64 38 V56 M44 84 L48 74 H72 L76 84 V98 H44 Z`); p.cuffs(b, 5); p.line(rib(104, b.L, b.R)); },
      "니트": (p) => { const b = body({ sleeve: "long", w: 26, hem: 110 }); p.shape(b.d); p.line(`M${b.nl - 1} 25 Q60 40 ${b.nr + 1} 25`); p.knit(b); p.cuffs(b, 6); p.line(rib(103, b.L, b.R)); },
      "터틀넥": (p) => { const b = body({ sleeve: "long", w: 24, scoop: 2 }); p.shape(`M48 26 V13 Q60 9 72 13 V26 Z`); p.shape(b.d); p.line(`M48 19 Q60 15 72 19`); p.knit(b); p.cuffs(b, 6); },
    };

    const OUTERS = {
      "가디건": (p) => { const b = body({ sleeve: "long", neck: "v", vdepth: 30, w: 26, hem: 114 }); p.shape(b.d); p.line(`M60 54 V114 M49 25 L57 54 M71 25 L63 54`); p.buttons(60, [62, 76, 90, 104]); p.cuffs(b, 6); p.line(rib(108, b.L, b.R)); },
      "데님재킷": (p) => { const b = body({ sleeve: "long", neck: "v", vdepth: 12, w: 27, hem: 104 }); p.shape(b.d); p.collar(); p.line(`M60 36 V104 M38 62 h14 v10 h-14 z M68 62 h14 v10 h-14 z M38 66 h14 M68 66 h14 M45 72 V98 M75 72 V98`); p.buttons(60, [46, 60, 74, 88]); p.cuffs(b, 5); p.line(rib(98, b.L, b.R)); },
      "봄버재킷": (p) => { const b = body({ sleeve: "long", w: 28, hem: 104, scoop: 6 }); p.shape(b.d); p.trim(`M${b.nl - 2} 23 Q60 33 ${b.nr + 2} 23 L${b.nr} 28 Q60 38 ${b.nl} 28 Z`); p.line(`M60 33 V98`); p.trim(`M${b.L} 98 H${b.R} V104 H${b.L} Z`); p.cuffs(b, 6); p.line(`M40 74 l8 14 M80 74 l-8 14`); },
      "바람막이": (p) => { const b = body({ sleeve: "long", w: 27, hem: 110, scoop: 4 }); p.hood(); p.shape(b.d); p.line(`M60 28 V110 M48 26 L60 34 L72 26 M33 62 H87 M42 84 l7 12 M78 84 l-7 12`); p.cuffs(b, 4); },
      "야상·필드재킷": (p) => { const b = body({ sleeve: "long", neck: "v", vdepth: 12, w: 28, hem: 118 }); p.shape(b.d); p.collar(); p.line(`M60 36 V118 M36 50 h14 v12 h-14 z M70 50 h14 v12 h-14 z M36 84 h15 v16 h-15 z M69 84 h15 v16 h-15 z M32 76 H88`); p.buttons(60, [46, 68, 108]); p.cuffs(b, 5); },
      "블레이저": (p) => { const b = body({ sleeve: "long", neck: "v", vdepth: 34, w: 26, hem: 116 }); p.shape(b.d); p.trim(`M49 24 L60 58 L52 50 L46 40 Z M71 24 L60 58 L68 50 L74 40 Z`); p.line(`M60 58 V116 M38 86 h12 M70 86 h12 M66 62 h9`); p.buttons(60, [70, 84]); p.cuffs(b, 3); },
      "코트": (p) => { const b = body({ sleeve: "long", neck: "v", vdepth: 32, w: 27, hem: 140 }); p.shape(b.d); p.trim(`M49 24 L60 56 L51 48 L45 38 Z M71 24 L60 56 L69 48 L75 38 Z`); p.line(`M60 56 V140 M36 94 l12 3 M84 94 l-12 3`); p.buttons(54, [68, 88]); p.buttons(66, [68, 88]); p.cuffs(b, 4); },
      "패딩": (p) => { const b = body({ sleeve: "long", w: 29, hem: 114, scoop: 3 }); p.shape(`M46 26 Q46 12 60 12 Q74 12 74 26 Z`); p.shape(b.d); p.line(`M60 24 V114 M31 52 H89 M31 70 H89 M31 86 H89 M31 101 H89 M46 20 Q60 16 74 20`); p.line(`M24 62 l9 4 M96 62 l-9 4 M18 80 l10 4 M102 80 l-10 4`); },
      "후드집업": (p) => { const b = body({ sleeve: "long", w: 27, hem: 110, scoop: 6 }); p.hood(); p.shape(b.d); p.line(`M60 30 V110 M54 34 V52 M66 34 V52 M40 80 l8 -6 v22 h-8 z M80 80 l-8 -6 v22 h8 z`); p.cuffs(b, 5); p.line(rib(104, b.L, b.R)); },
      "플리스": (p) => { const b = body({ sleeve: "long", w: 28, hem: 110, scoop: 2 }); p.shape(`M48 26 V15 Q60 12 72 15 V26 Z`); p.shape(b.d); p.line(`M60 15 V110 M32 46 H88 M66 58 h12 v10 h-12 z`); p.fuzz(b); p.cuffs(b, 4); },
    };

    // ------------------------------------------------------------ 하의
    function legs(o) {
      const cx = 60, wy = 20, tw = o.tw || 22, hem = o.hem || 134, out = o.out || 26, lw = o.lw || 17, cr = o.crotch || 54;
      const d = `M${cx - tw} ${wy} H${cx + tw} L${cx + out} ${hem} H${cx + out - lw} L${cx} ${cr} L${cx - out + lw} ${hem} H${cx - out} Z`;
      return { d, tw, hem, out, lw, wy, cx };
    }
    const waist = (g) => `M${g.cx - g.tw - 0.4} ${g.wy + 7} H${g.cx + g.tw + 0.4}`;

    const BOTTOMS = {
      "청바지": (p) => { const g = legs({}); p.shape(g.d); p.line(waist(g) + ` M60 27 V46 M40 28 Q42 40 51 39 M80 28 Q78 40 69 39 M63 29 q1 12 -3 16`); p.line(`M35 128 H51 M69 128 H85`); p.dot(60, 23.5); },
      "슬랙스": (p) => { const g = legs({ out: 24, lw: 15 }); p.shape(g.d); p.line(waist(g) + ` M60 27 V44 M40 28 l6 10 M80 28 l-6 10 M45 30 L43 133 M75 30 L77 133`); },
      "치노팬츠": (p) => { const g = legs({ out: 27, lw: 18 }); p.shape(g.d); p.line(waist(g) + ` M60 27 V46 M39 28 l8 12 M81 28 l-8 12`); p.dot(60, 23.5); },
      "카고팬츠": (p) => { const g = legs({ out: 28, lw: 19 }); p.shape(g.d); p.line(waist(g) + ` M60 27 V46 M40 28 Q42 38 50 38 M80 28 Q78 38 70 38 M33 70 h13 v20 h-13 z M74 70 h13 v20 h-13 z M33 76 h13 M74 76 h13`); },
      "조거팬츠": (p) => { const g = legs({ out: 22, lw: 12, hem: 128 }); p.shape(g.d); p.trim(`M38 128 h12 v7 h-12 z M70 128 h12 v7 h-12 z`); p.line(waist(g) + ` M56 27 v12 M64 27 v10 M41 30 l5 9 M79 30 l-5 9`); },
      "레깅스": (p) => { const g = legs({ tw: 19, out: 19, lw: 10, hem: 134 }); p.shape(g.d); p.line(`M41 26 H79 M47 40 L44 132 M73 40 L76 132`); },
      "반바지": (p) => { const g = legs({ hem: 76, out: 27, lw: 22, crotch: 52 }); p.shape(g.d); p.line(waist(g) + ` M60 27 V44 M40 28 Q42 38 50 38 M80 28 Q78 38 70 38 M34 71 H54 M66 71 H86`); },
      "스커트": (p) => { p.shape(`M41 20 H79 L93 104 Q60 114 27 104 Z`); p.line(`M41 27 H79 M52 27 L46 108 M68 27 L74 108 M60 27 V110`); },
    };

    // ------------------------------------------------------------ 원피스
    const DRESSES = {
      "원피스": (p) => { p.shape(`M49 22 L38 27 L29 44 L39 50 L43 43 L45 66 L27 134 Q60 144 93 134 L75 66 L77 43 L81 50 L91 44 L82 27 L71 22 Q60 34 49 22 Z`); p.line(`M45 66 Q60 71 75 66 M52 70 L44 138 M68 70 L76 138`); },
      "셔츠원피스": (p) => { p.shape(`M49 24 L36 29 L27 52 L37 58 L42 46 L43 72 L31 136 H89 L77 72 L78 46 L83 58 L93 52 L84 29 L71 24 L60 38 Z`); p.collar(); p.line(`M60 38 V136`); p.buttons(60, [48, 60, 86, 100, 114]); p.trim(`M43 68 H77 V75 H43 Z`); },
      "니트원피스": (p) => { const b = body({ sleeve: "long", w: 23, hem: 138, scoop: 9 }); p.shape(b.d); p.line(`M${b.nl - 1} 25 Q60 38 ${b.nr + 1} 25`); p.knit(b); p.cuffs(b, 6); p.line(rib(131, b.L, b.R)); },
    };

    // ------------------------------------------------------------ 신발 (옆모습, 앞코가 오른쪽)
    const SHOES = {
      "스니커즈": (p) => { p.shape(`M22 96 V74 Q23 64 33 64 H46 Q52 72 64 78 L88 84 Q100 87 100 96 Z`); p.sole(`M20 96 H102 Q104 106 97 106 H25 Q18 106 20 96 Z`); p.line(`M84 96 Q84 88 96 88 M48 68 l8 -5 M54 73 l8 -5 M60 77 l8 -5 M22 78 H34`); },
      "러닝화": (p) => { p.shape(`M22 94 L20 72 Q28 62 38 66 L46 66 Q54 74 66 78 L90 84 Q102 87 102 95 Z`); p.sole(`M18 94 H103 Q106 100 100 106 H30 Q16 106 18 94 Z`); p.line(`M30 92 Q46 78 62 90 M38 92 Q52 82 66 92 M50 70 l7 -4 M56 74 l7 -4 M20 100 H102`); },
      "캔버스화": (p) => { p.shape(`M24 96 V58 H46 Q50 70 62 78 L86 84 Q98 87 98 96 Z`); p.sole(`M22 96 H100 Q102 106 96 106 H26 Q20 106 22 96 Z`); p.capShape(`M80 96 Q80 86 92 85 Q99 88 98 96 Z`); p.line(`M22 101 H100 M44 62 l8 -3 M47 68 l8 -3 M52 73 l8 -3 M58 78 l8 -4`); p.dotAt(33, 70, 4); },
      "로퍼": (p) => { p.shape(`M24 96 V80 Q26 72 38 74 Q54 76 64 82 L90 88 Q100 90 100 96 Z`); p.sole(`M22 96 H102 V101 H44 V106 H22 Z`); p.line(`M58 80 Q62 88 74 88 M56 84 l14 4 M24 84 Q32 80 40 84`); },
      "부츠": (p) => { p.shape(`M30 96 V40 H56 V72 Q66 80 88 84 Q100 87 100 96 Z`); p.sole(`M28 96 H102 V101 H48 V107 H28 Z`); p.line(`M30 48 H56 M56 72 Q46 76 44 96 M36 40 V34 Q43 30 50 34 V40`); },
      "샌들": (p) => { p.sole(`M18 92 H102 Q104 102 97 102 H24 Q16 102 18 92 Z`); p.strap(`M30 92 Q30 66 40 66 Q46 78 46 92 M66 92 Q74 78 88 92 M40 66 L74 82`); },
      "슬리퍼": (p) => { p.sole(`M18 92 H102 Q104 103 97 103 H24 Q16 103 18 92 Z`); p.shape(`M56 92 Q58 72 78 74 Q92 78 96 92 Z`); p.line(`M62 86 Q74 78 90 86`); },
      "구두": (p) => { p.shape(`M24 96 V78 Q26 68 38 70 Q52 72 62 80 L92 88 Q102 90 102 96 Z`); p.sole(`M22 96 H104 V100 H46 V107 H22 Z`); p.line(`M52 74 Q58 86 76 88 M54 77 l8 -4 M59 81 l8 -4 M84 96 Q86 90 98 90`); },
      "힐": (p) => { p.shape(`M24 70 Q30 80 50 84 L88 92 Q101 94 101 100 H70 Q52 92 36 90 L32 108 H26 Z`); p.line(`M30 78 Q44 86 62 88`); },
      "플랫슈즈": (p) => { p.shape(`M22 96 Q22 82 32 82 Q44 92 70 90 Q92 88 100 94 Q102 98 96 100 H28 Q22 100 22 96 Z`); p.line(`M36 86 Q52 96 78 92`); p.dotAt(82, 90, 2.5); },
    };

    const DRAW = Object.assign({}, TOPS, OUTERS, BOTTOMS, DRESSES, SHOES);
    const FALLBACK = { 상의: "긴팔 티셔츠", 하의: "치노팬츠", 원피스: "원피스", 아우터: "가디건", 신발: "스니커즈" };

    function svg(item, cls) {
      const fill = fillOf(item.color), dark = lum(fill) < 0.32;
      const edge = dark ? mix(fill, "#ffffff", 0.34) : mix(fill, "#1a1814", 0.42);
      const detail = dark ? mix(fill, "#ffffff", 0.3) : mix(fill, "#1a1814", 0.3);
      const trim = dark ? mix(fill, "#ffffff", 0.14) : mix(fill, "#1a1814", 0.12);
      const soleFill = dark ? "#e9e6df" : mix(fill, "#ffffff", 0.55);
      const parts = [];
      const shapeAttr = `fill="${fill}" stroke="${edge}" stroke-width="1.6" stroke-linejoin="round"`;
      const lineAttr = `fill="none" stroke="${detail}" stroke-width="1.15" stroke-linecap="round" stroke-linejoin="round"`;
      const p = {
        shape: (d) => parts.push(`<path d="${d}" ${shapeAttr}/>`),
        trim: (d) => parts.push(`<path d="${d}" fill="${trim}" stroke="${edge}" stroke-width="1.2" stroke-linejoin="round"/>`),
        line: (d) => parts.push(`<path d="${d}" ${lineAttr}/>`),
        sole: (d) => parts.push(`<path d="${d}" fill="${soleFill}" stroke="${edge}" stroke-width="1.4" stroke-linejoin="round"/>`),
        capShape: (d) => parts.push(`<path d="${d}" fill="${soleFill}" stroke="${edge}" stroke-width="1.2" stroke-linejoin="round"/>`),
        strap: (d) => parts.push(`<path d="${d}" fill="none" stroke="${edge}" stroke-width="7.5" stroke-linecap="round" stroke-linejoin="round"/><path d="${d}" fill="none" stroke="${fill}" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/>`),
        dot: (x, y) => parts.push(`<circle cx="${x}" cy="${y}" r="1.5" fill="${detail}"/>`),
        dotAt: (x, y, r) => parts.push(`<circle cx="${x}" cy="${y}" r="${r}" fill="none" stroke="${detail}" stroke-width="1.15"/>`),
        buttons: (x, ys) => ys.forEach((y) => parts.push(`<circle cx="${x}" cy="${y}" r="1.45" fill="${detail}"/>`)),
        collar: () => parts.push(`<path d="M49 24 L45 35 L57 41 L60 38 L63 41 L75 35 L71 24 L60 38 Z" fill="${trim}" stroke="${edge}" stroke-width="1.2" stroke-linejoin="round"/>`),
        hood: () => parts.push(`<path d="M43 30 Q40 6 60 6 Q80 6 77 30 Z" fill="${trim}" stroke="${edge}" stroke-width="1.5" stroke-linejoin="round"/>`),
        cuffs: (b, h) => {  // 소매 끝단 선: 소매 방향으로 h만큼 올려 그음
          if (!b || !b.cuff) return;
          const [ox, oy, ix, iy] = b.cuff, mx = (ox + ix) / 2, my = (oy + iy) / 2;
          const dx = b.L - 1 - mx, dy = 42 - my, n = Math.hypot(dx, dy), ux = dx / n * (h || 4), uy = dy / n * (h || 4);
          const f = (v) => v.toFixed(1);
          parts.push(`<path d="M${f(ox + ux)} ${f(oy + uy)} L${f(ix + ux)} ${f(iy + uy)} M${f(120 - ox - ux)} ${f(oy + uy)} L${f(120 - ix - ux)} ${f(iy + uy)}" ${lineAttr}/>`);
        },
        knit: (b) => { let d = ""; for (let x = b.L + 6; x < b.R - 2; x += 6) d += `M${x} 46 V${b.hem - 10} `; parts.push(`<path d="${d}" ${lineAttr} opacity=".55"/>`); },
        fuzz: (b) => { let d = ""; for (let y = 56; y < b.hem - 6; y += 12) for (let x = b.L + 6 + ((y / 12) % 2) * 5; x < b.R - 3; x += 10) d += `M${x} ${y} q2 -3 4 0 `; parts.push(`<path d="${d}" ${lineAttr} opacity=".5"/>`); },
      };
      const key = canon(item.subcategory);
      (DRAW[key] || DRAW[FALLBACK[item.category]] || DRAW["긴팔 티셔츠"])(p);
      const shoe = item.category === "신발";
      return `<svg class="${cls || "garment"}" viewBox="${shoe ? "8 26 104 94" : "0 0 120 150"}" role="img" aria-hidden="true" focusable="false">${parts.join("")}</svg>`;
    }

    return { svg, fillOf, kinds: Object.keys(DRAW) };
  }

  const api = { create };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.Garments = api;
})(typeof self !== "undefined" ? self : this);
