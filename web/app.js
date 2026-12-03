// AIニュースコンシェルジュの画面。data フォルダのJSONファイルを読んで表示する。
// 自分のパソコン（localhost）で開いたときだけ、「更新する」でAIを動かす。
//
// アドレスの # のあとで表示する画面が決まる:
//   #2026-12-03      … その日の毎日のニュース（なしなら最新の日）
//   #week-2026-W49   … その週のまとめ（#week だけなら最新の週）

const CATEGORIES = [
  ["must_know", "今日絶対知るべきニュース", "🔥"],
  ["students", "学生向け重要ニュース", "🎓"],
  ["job_hunting", "就活生向け重要ニュース", "💼"],
];
const IS_LOCAL = ["localhost", "127.0.0.1"].includes(location.hostname);

const $ = (id) => document.getElementById(id);
let dates = [];       // 保存されている日付（新しい順）
let currentDay = null;
let weeks = null;     // 保存されている週（新しい順）。まだ読んでいなければ null
let currentWeek = null;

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
function fmtShort(day) {  // "2026-12-03" → "12/3"
  const [, m, d] = day.split("-");
  return `${Number(m)}/${Number(d)}`;
}
async function getJSON(path) {
  const res = await fetch(path, { cache: "no-store" });
  if (!res.ok) throw new Error(`${path} を読めませんでした（${res.status}）`);
  return res.json();
}
function notice(msg) { $("notice").replaceChildren(msg ? el("p", { class: "notice", text: msg }) : ""); }
function setHash(h) { if (location.hash !== h) history.replaceState(null, "", h); }
function extLink(href, text) { return el("a", { href: safeUrl(href), target: "_blank", rel: "noopener", text }); }

// ================= あなたの設定（この端末の localStorage にだけ保存。外部には送らない） =================
const SETTINGS_KEY = "ainews.settings.v1";
let TAGS = { grades: [], industries: [], hobbies: [] };
const EMPTY_SETTINGS = { grade: "", industries: [], hobbies: [] };

function loadSettings() {
  try {
    const s = JSON.parse(localStorage.getItem(SETTINGS_KEY) || "null");
    if (!s) return { ...EMPTY_SETTINGS };
    return {  // 一覧にない値は捨てる
      grade: TAGS.grades.includes(s.grade) ? s.grade : "",
      industries: (s.industries || []).filter((x) => TAGS.industries.includes(x)),
      hobbies: (s.hobbies || []).filter((x) => TAGS.hobbies.includes(x)),
    };
  } catch { return { ...EMPTY_SETTINGS }; }
}
function saveSettings(s) {
  try { localStorage.setItem(SETTINGS_KEY, JSON.stringify(s)); return true; }
  catch { return false; }  // プライベートモードなどで保存できないとき
}
function clearSettings() { try { localStorage.removeItem(SETTINGS_KEY); } catch { /* 何もしない */ } }

function buildSettingsForm() {
  const s = loadSettings();
  const choice = (type, name, value, checked, label) => {
    const input = el("input", { type, name, value });
    input.checked = checked;
    return el("label", {}, [input, label ?? value]);
  };
  $("choices-grade").replaceChildren(
    choice("radio", "grade", "", !s.grade, "選ばない"),
    ...TAGS.grades.map((g) => choice("radio", "grade", g, s.grade === g)));
  $("choices-industries").replaceChildren(
    ...TAGS.industries.map((t) => choice("checkbox", "industries", t, s.industries.includes(t))));
  $("choices-hobbies").replaceChildren(
    ...TAGS.hobbies.map((t) => choice("checkbox", "hobbies", t, s.hobbies.includes(t))));
}
function openSettings() {
  buildSettingsForm();
  $("settings").hidden = false;
  $("settings").scrollIntoView({ behavior: "smooth", block: "start" });
}
function closeSettings() { $("settings").hidden = true; }

// その日のニュースから、設定のタグに合うものを最大5件選ぶ
function recommend(data, s) {
  const want = new Set([...s.industries, ...s.hobbies]);
  if (!want.size) return null;  // 業界も趣味も選んでいない人には出さない
  const upper = ["3年生", "4年生", "大学院生"].includes(s.grade);
  const lower = ["1年生", "2年生"].includes(s.grade);
  const pool = [];
  for (const [key] of CATEGORIES) for (const n of (data.categories || {})[key] || []) pool.push({ n, cat: key });
  for (const n of data.extra || []) pool.push({ n, cat: "extra" });
  return pool
    .map(({ n, cat }) => {
      const t = n.tags || {};
      const matched = [...(t.industries || []), ...(t.hobbies || [])].filter((x) => want.has(x));
      let score = matched.length * 10;          // 一致したタグが多いほど上に
      if (upper && cat === "job_hunting") score += 3;  // 3・4年生と院生は就活の記事を少し優先
      if (lower && cat === "students") score += 3;     // 1・2年生は学生向けの記事を少し優先
      if (cat === "must_know") score += 1;
      return { n, matched, score };
    })
    .filter((r) => r.matched.length)
    .sort((a, b) => b.score - a.score)
    .slice(0, 5);
}

function recSection(data) {
  const s = loadSettings();
  const recs = recommend(data, s);
  if (recs === null) return null;
  const who = [s.grade, ...s.industries, ...s.hobbies].filter(Boolean).join("・");
  return el("section", { class: "recs" }, [
    el("h2", { text: "✨ あなたへのおすすめ" }),
    el("p", { class: "hint", text: `設定（${who}）に合うニュース` }),
    ...(recs.length
      ? recs.map((r) => {
          const c = card(r.n);
          c.prepend(el("div", { class: "match" }, r.matched.map((m) => el("span", { class: "chip", text: m }))));
          return c;
        })
      : [el("p", { class: "empty", text: "この日は、あなたの設定に合うニュースはありませんでした。" })]),
  ]);
}

// ---- 画面の切り替え（毎日 / 今週） ----
function showMode(mode) {
  const weekly = mode === "weekly";
  $("tab-daily").setAttribute("aria-selected", String(!weekly));
  $("tab-weekly").setAttribute("aria-selected", String(weekly));
  $("daily-controls").hidden = weekly;
  $("daily").hidden = weekly;
  $("weekly-controls").hidden = !weekly;
  $("weekly").hidden = !weekly;
  notice("");
}

// ================= 毎日のニュース =================
function card(n) {
  return el("article", {}, [
    el("h3", {}, extLink(n.link, n.title)),
    el("p", { class: "summary", text: n.summary }),
    el("p", { class: "why" }, [el("strong", { text: "なぜ重要？ " }), n.why_important]),
    el("p", { class: "source" }, [`${n.source} ・ ${fmtTime(n.published)} ・ `, extLink(n.link, "元記事を読む")]),
  ]);
}

async function showDay(day) {
  showMode("daily");
  currentDay = day;
  $("date-select").value = day;
  const i = dates.indexOf(day);
  $("prev").disabled = i >= dates.length - 1;  // これより古い日がない
  $("next").disabled = i <= 0;                 // これより新しい日がない
  setHash(`#${day}`);

  let data;
  try { data = await getJSON(`data/${day}.json`); }
  catch (e) { notice(e.message); $("daily").replaceChildren(); return; }

  $("meta").textContent = `${fmtDate(day)}のニュース ・ ${fmtTime(data.generated_at)} 作成 ・ ${data.article_count}件からAIが厳選`;
  const parts = [];
  if (data.model === "dummy") parts.push(el("p", { class: "notice", text: "この日は練習モードの表示です（AIは使っていません）。" }));
  const recs = recSection(data);  // 設定がある人だけ、いちばん上におすすめ
  if (recs) parts.push(recs);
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

async function loadDates() {
  try { dates = (await getJSON("data/index.json")).dates || []; }
  catch { dates = []; }
  $("date-select").replaceChildren(...dates.map((d, i) =>
    el("option", { value: d, text: fmtDate(d) + (i === 0 ? "（最新）" : "") })));
  document.querySelector("#daily-controls .datenav").hidden = !dates.length;
}

async function openDaily(day) {
  if (!dates.length) {
    showMode("daily");
    $("meta").textContent = "";
    $("daily").replaceChildren(el("p", { class: "empty",
      text: "まだニュースがありません。" + (IS_LOCAL ? "「更新する」を押してください。" : "") }));
    return;
  }
  await showDay(dates.includes(day) ? day : dates[0]);
}

// ---- 「更新する」ボタン ----
async function refresh() {
  const btn = $("refresh");
  if (!IS_LOCAL) {  // 公開版: AIは動かさず、保存済みの最新を読み直すだけ
    await loadDates();
    await openDaily(dates[0]);
    return;
  }
  btn.disabled = true;
  btn.textContent = "更新中…（1分ほどかかります）";
  try {
    const res = await fetch("/refresh", { method: "POST" });
    const body = await res.json();
    if (body.ok) { await loadDates(); await openDaily(dates[0]); }
    notice(body.message);
  } catch (e) {
    notice("更新に失敗しました: " + e.message);
  } finally {
    btn.disabled = false;
    btn.textContent = "更新する";
  }
}

// ================= 今週のまとめ =================
function articleLinks(articles) {
  if (!articles || !articles.length) return null;
  return el("ul", { class: "refs" }, articles.map((a) =>
    el("li", {}, [extLink(a.link, a.title), el("span", { class: "source", text: ` ${a.source} ・ ${fmtShort(a.date)}` })])));
}

function trendSection(icon, label, t) {
  return el("section", {}, [
    el("h2", { text: `${icon} ${label}` }),
    el("article", {}, [
      el("p", { class: "summary", text: t.overview }),
      el("ul", { class: "points" }, (t.points || []).map((p) => el("li", { text: p }))),
      articleLinks(t.articles) && el("p", { class: "refs-label", text: "もとになった記事" }),
      articleLinks(t.articles),
    ]),
  ]);
}

async function showWeek(id) {
  showMode("weekly");
  currentWeek = id;
  $("week-select").value = id;
  const ids = weeks.map((w) => w.id);
  const i = ids.indexOf(id);
  $("prev-week").disabled = i >= ids.length - 1;
  $("next-week").disabled = i <= 0;
  setHash(`#week-${id}`);

  let w;
  try { w = await getJSON(`data/weekly/${id}.json`); }
  catch (e) { notice(e.message); $("weekly").replaceChildren(); return; }

  $("week-meta").textContent = `${fmtDate(w.start)}〜${fmtDate(w.end)} ・ ${w.days_used.length}日分のニュースから作成`;
  const parts = [];
  if (w.model === "dummy") parts.push(el("p", { class: "notice", text: "この週は練習モードの表示です（AIは使っていません）。" }));
  parts.push(el("section", {}, [
    el("h2", { text: "⭐ 今週の重要トピック5" }),
    ...w.top_topics.map((t, n) => el("article", {}, [
      el("h3", { text: `${n + 1}. ${t.title}` }),
      el("p", { class: "summary", text: t.summary }),
      el("p", { class: "why" }, [el("strong", { text: "なぜ重要？ " }), t.why_important]),
      articleLinks(t.articles),
    ])),
  ]));
  parts.push(trendSection("🎓", "学生向けの今週の動き", w.students));
  parts.push(trendSection("💼", "就活生が押さえるべき今週の動き", w.job_hunting));
  $("weekly").replaceChildren(...parts);
}

async function openWeekly(id) {
  if (weeks === null) {
    try { weeks = (await getJSON("data/weekly/index.json")).weeks || []; }
    catch { weeks = []; }
    $("week-select").replaceChildren(...weeks.map((w, i) =>
      el("option", { value: w.id, text: `${fmtShort(w.start)}〜${fmtShort(w.end)} の週` + (i === 0 ? "（最新）" : "") })));
  }
  if (!weeks.length) {
    showMode("weekly");
    $("week-meta").textContent = "";
    document.querySelector("#weekly-controls .datenav").hidden = true;
    $("weekly").replaceChildren(el("p", { class: "empty",
      text: "まだ今週のまとめはありません。毎週日曜の夜9時ごろに作られます。" }));
    return;
  }
  document.querySelector("#weekly-controls .datenav").hidden = false;
  const ids = weeks.map((w) => w.id);
  await showWeek(ids.includes(id) ? id : ids[0]);
}

// ================= 画面の準備 =================
function route() {
  const h = decodeURIComponent(location.hash.slice(1));
  if (h.startsWith("week")) return openWeekly(h.replace(/^week-?/, ""));
  return openDaily(h);
}

$("refresh-note").textContent = IS_LOCAL
  ? "（自分のパソコン用：押すとAIで作り直します）"
  : "ニュースは毎朝6時ごろ自動で新しくなります。";
$("refresh").addEventListener("click", refresh);
$("prev").addEventListener("click", () => showDay(dates[dates.indexOf(currentDay) + 1]));
$("next").addEventListener("click", () => showDay(dates[dates.indexOf(currentDay) - 1]));
$("date-select").addEventListener("change", (e) => showDay(e.target.value));
$("prev-week").addEventListener("click", () => showWeek(weeks[weeks.findIndex((w) => w.id === currentWeek) + 1].id));
$("next-week").addEventListener("click", () => showWeek(weeks[weeks.findIndex((w) => w.id === currentWeek) - 1].id));
$("week-select").addEventListener("change", (e) => showWeek(e.target.value));
$("tab-daily").addEventListener("click", () => openDaily(currentDay));
$("tab-weekly").addEventListener("click", () => openWeekly(currentWeek));
window.addEventListener("hashchange", route);

$("open-settings").addEventListener("click", () => ($("settings").hidden ? openSettings() : closeSettings()));
$("close-settings").addEventListener("click", closeSettings);
$("clear-settings").addEventListener("click", () => {
  clearSettings();
  buildSettingsForm();
  if (currentDay && !$("daily").hidden) showDay(currentDay);
  notice("設定を消しました。");
});
$("settings-form").addEventListener("submit", (e) => {
  e.preventDefault();
  const form = new FormData(e.target);
  const ok = saveSettings({
    grade: form.get("grade") || "",
    industries: form.getAll("industries"),
    hobbies: form.getAll("hobbies"),
  });
  closeSettings();
  if (currentDay) showDay(currentDay);  // おすすめを出すために毎日のニュースへ
  notice(ok ? "設定を保存しました（この端末の中だけ）。" : "このブラウザでは設定を保存できませんでした（プライベートモードなど）。");
  window.scrollTo({ top: 0, behavior: "smooth" });
});

getJSON("tags.json").then((t) => { TAGS = t; }).catch(() => {})
  .then(loadDates).then(route);
