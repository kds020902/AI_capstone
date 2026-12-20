// 색감 6종 — 프로필에서 고름
(function (root) {
  "use strict";

  const THEMES = {
    ivory: { name: "아이보리", note: "따뜻한 종이색과 브라운", dark: false,
      bg: "#F9F8F6", surface: "#FFFFFF", tile: "#F0EDE6", ink: "#1C1A17", muted: "#6A655D", line: "#E3DFD8",
      accent: "#7A5A3C", onAccent: "#FFFFFF", soft: "#F1EADF", good: "#2B6B45", warn: "#7F5200", bad: "#A3302A" },
    forest: { name: "포레스트", note: "아이보리와 짙은 초록", dark: false,
      bg: "#F8F6F0", surface: "#FFFFFF", tile: "#EDECE5", ink: "#153C33", muted: "#52675F", line: "#DEDCD2",
      accent: "#194D40", onAccent: "#FFFFFF", soft: "#E4ECE6", good: "#1F6A45", warn: "#7A5200", bad: "#9E2F2A" },
    cobalt: { name: "코발트", note: "기존 앱의 파란색을 이어받음", dark: false,
      bg: "#F7F8FB", surface: "#FFFFFF", tile: "#ECEFF5", ink: "#16181F", muted: "#5A6070", line: "#E1E5EC",
      accent: "#2F5BD3", onAccent: "#FFFFFF", soft: "#E9EEFC", good: "#256B48", warn: "#7C5300", bad: "#A82F2F" },
    mono: { name: "모노", note: "흑백. 옷 색이 가장 먼저 보임", dark: false,
      bg: "#FFFFFF", surface: "#FFFFFF", tile: "#F2F2F2", ink: "#161616", muted: "#5E5E5E", line: "#E2E2E2",
      accent: "#161616", onAccent: "#FFFFFF", soft: "#EFEFEF", good: "#236B45", warn: "#7A5200", bad: "#A32E2E" },
    boutique: { name: "부티크", note: "크림색과 테라코타", dark: false,
      bg: "#FBF8F3", surface: "#FFFFFF", tile: "#F5EFE6", ink: "#22201D", muted: "#6B655D", line: "#E6DDD1",
      accent: "#A64B2A", onAccent: "#FFFFFF", soft: "#F6E7DD", good: "#2D6B48", warn: "#7C5000", bad: "#A12D2D" },
    midnight: { name: "미드나이트", note: "어두운 화면", dark: true,
      bg: "#14161A", surface: "#1D2026", tile: "#2A2E37", ink: "#ECEDEF", muted: "#A3A9B5", line: "#343944",
      accent: "#A9BFFF", onAccent: "#10131A", soft: "#262C3D", good: "#7CD49B", warn: "#F0C469", bad: "#FF9A93" },
  };

  const VARS = { bg: "--bg", surface: "--surface", tile: "--tile", ink: "--ink", muted: "--muted", line: "--line",
    accent: "--accent", onAccent: "--on-accent", soft: "--soft", good: "--good", warn: "--warn", bad: "--bad" };

  // WCAG 명암비
  function contrast(a, b) {
    const L = (h) => {
      const c = [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16) / 255).map((v) => (v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4));
      return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2];
    };
    const x = L(a), y = L(b);
    return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05);
  }

  const api = { THEMES, VARS, contrast };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.Themes = api;
})(typeof self !== "undefined" ? self : this);
