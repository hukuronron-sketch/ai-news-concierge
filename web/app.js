// AIニュースコンシェルジュの画面。data フォルダのJSONファイルを読んで表示する。
// 自分のパソコン（localhost）で開いたときだけ、「更新する」でAIを動かす。

const CATEGORIES = [
  ["must_know", "今日絶対知るべきニュース", "🔥"],
  ["students", "学生向け重要ニュース", "🎓"],
  ["job_hunting", "就活生向け重要ニュース", "💼"],
];
const IS_LOCAL = ["localhost", "127.0.0.1"].includes(location.hostname);

const $ = (id) => document.getElementById(id);
let dates = [];      // 保存されている日付（新しい順）
let current = null;  // いま表示している日付

// ---- 小さな道具 ----
function el(tag, props = {}, children = []) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (k === "text") node.textContent = v;        // 文字は必ず textContent で入れる（安全のため）
    else if (k === "class") node.className = v;
    else node.setAttribute(k, v);
  }
  for (const c of [].concat(children)) if (c) node.append(c);
  return node;
}
function safeUrl(u) { return /^https?:\/\//.test(u || "") ? u : "#"; }
function fmtTime(iso) {
  if (!iso) return "";
  return new Intl.DateTimeFormat("ja-JP", { timeZone: "Asia/Tokyo", month: "2-digit", day: "2-digit",
    hour: "2-digit", minute: "2-digit" }).format(new Date(iso));
}
function fmtDate(day) {  // "2026-12-03" → "12月3日（木）"
  return new Intl.DateTimeFormat("ja-JP", { timeZone: "Asia/Tokyo", month: "long", day: "numeric",
    weekday: "short" }).format(new Date(day + "T12:00:00+09:00")).replace(/\((.)\)/, "（$1）");
}
async function getJSON(path) {
  const res = await fetch(path, { cache: "no-store" });
  if (!res.ok) throw new Error(`${path} を読めませんでした（${res.status}）`);
  return res.json();
}
function notice(msg) { $("notice").replaceChildren(msg ? el("p", { class: "notice", text: msg }) : ""); }

// ---- ニュース1件のカード ----
function card(n) {
  const link = safeUrl(n.link);
  return el("article", {}, [
    el("h3", {}, el("a", { href: link, target: "_blank", rel: "noopener", text: n.title })),
    el("p", { class: "summary", text: n.summary }),
    el("p", { class: "why" }, [el("strong", { text: "なぜ重要？ " }), n.why_important]),
    el("p", { class: "source" }, [`${n.source} ・ ${fmtTime(n.published)} ・ `,
      el("a", { href: link, target: "_blank", rel: "noopener", text: "元記事を読む" })]),
  ]);
}

// ---- 1日分を表示 ----
async function showDay(day) {
  current = day;
  $("date-select").value = day;
  const i = dates.indexOf(day);
  $("prev").disabled = i >= dates.length - 1;  // これより古い日がない
  $("next").disabled = i <= 0;                 // これより新しい日がない
  if (location.hash !== `#${day}`) history.replaceState(null, "", `#${day}`);

  let data;
  try { data = await getJSON(`data/${day}.json`); }
  catch (e) { notice(e.message); $("daily").replaceChildren(); return; }

  $("meta").textContent = `${fmtDate(day)}のニュース ・ ${fmtTime(data.generated_at)} 作成 ・ ${data.article_count}件からAIが厳選`;
  const parts = [];
  if (data.model === "dummy") parts.push(el("p", { class: "notice", text: "この日は練習モードの表示です（AIは使っていません）。" }));
  for (const [key, label, icon] of CATEGORIES) {
    const items = (data.categories || {})[key] || [];
    parts.push(el("section", {}, [
      el("h2", { text: `${icon} ${label}` }),
      ...(items.length ? items.map(card) : [el("p", { class: "empty", text: "該当するニュースはありませんでした。" })]),
    ]));
  }
  if ((data.failed_feeds || []).length) {
    parts.push(el("p", { class: "meta", text: `取得できなかった配信元: ${data.failed_feeds.join("、")}` }));
  }
  $("daily").replaceChildren(...parts);
}

// ---- 日付一覧を読み込む ----
async function loadIndex(preferLatest = false) {
  try {
    dates = (await getJSON("data/index.json")).dates || [];
  } catch {
    dates = [];
  }
  if (!dates.length) {
    $("daily").replaceChildren(el("p", { class: "empty", text: "まだニュースがありません。" + (IS_LOCAL ? "「更新する」を押してください。" : "") }));
    document.querySelector(".datenav").hidden = true;
    return;
  }
  document.querySelector(".datenav").hidden = false;
  $("date-select").replaceChildren(...dates.map((d, i) =>
    el("option", { value: d, text: fmtDate(d) + (i === 0 ? "（最新）" : "") })));
  const fromHash = decodeURIComponent(location.hash.slice(1));
  await showDay(!preferLatest && dates.includes(fromHash) ? fromHash : dates[0]);
}

// ---- 「更新する」ボタン ----
async function refresh() {
  const btn = $("refresh");
  if (!IS_LOCAL) {  // 公開版: AIは動かさず、保存済みの最新を読み直すだけ
    notice("");
    await loadIndex(true);
    return;
  }
  btn.disabled = true;
  btn.textContent = "更新中…（1分ほどかかります）";
  try {
    const res = await fetch("/refresh", { method: "POST" });
    const body = await res.json();
    notice(body.message);
    if (body.ok) await loadIndex(true);
  } catch (e) {
    notice("更新に失敗しました: " + e.message);
  } finally {
    btn.disabled = false;
    btn.textContent = "更新する";
  }
}

// ---- 画面の準備 ----
$("refresh-note").textContent = IS_LOCAL
  ? "（自分のパソコン用：押すとAIで作り直します）"
  : "ニュースは毎朝6時ごろ自動で新しくなります。";
$("refresh").addEventListener("click", refresh);
$("prev").addEventListener("click", () => showDay(dates[dates.indexOf(current) + 1]));
$("next").addEventListener("click", () => showDay(dates[dates.indexOf(current) - 1]));
$("date-select").addEventListener("change", (e) => showDay(e.target.value));
window.addEventListener("hashchange", () => {
  const d = decodeURIComponent(location.hash.slice(1));
  if (dates.includes(d) && d !== current) showDay(d);
});
loadIndex();
