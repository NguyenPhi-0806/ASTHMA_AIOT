import { initializeApp } from "https://www.gstatic.com/firebasejs/11.0.2/firebase-app.js";
import { getAuth, onAuthStateChanged, signInWithEmailAndPassword, signOut }
  from "https://www.gstatic.com/firebasejs/11.0.2/firebase-auth.js";
import { getFirestore, collection, doc, limit, onSnapshot, orderBy, query,
         serverTimestamp, setDoc } from "https://www.gstatic.com/firebasejs/11.0.2/firebase-firestore.js";
import { getMessaging, getToken, onMessage } from "https://www.gstatic.com/firebasejs/11.0.2/firebase-messaging.js";
import { firebaseConfig } from "./firebase-config.js";

const { vapidKey, ...appConfig } = firebaseConfig;
const app = initializeApp(appConfig);
const auth = getAuth(app);
const db = getFirestore(app);

const $ = (id) => document.getElementById(id);
const KIND_LABEL = { wheeze: "Kho khe", cough: "Ho", spo2: "SpO2 thap" };
const ENV_STALE_MS = 10 * 60 * 1000;  // env gui 2 phut/lan -> qua 10 phut la mat ket noi
const FIELD_STALE_MS = 5 * 60 * 1000; // qua 5 phut gan nhan (cu) nhung giu gia tri hop le cuoi
let unsubs = [];
let latestEnv = null;
let stickyEnv = {};     // field -> { value, tsMs } (giu gia tri hop le cuoi qua ban tin mask=0)
let stickyVitals = {};  // hr/spo2/gps -> { value, tsMs }
let latestSessions = [];

function isValidNumber(v) {
  return typeof v === "number" && Number.isFinite(v);
}

function isValidGps(lat, lon) {
  if (!isValidNumber(lat) || !isValidNumber(lon)) return false;
  if (lat < -90 || lat > 90 || lon < -180 || lon > 180) return false;
  return !(Math.abs(lat) < 1e-6 && Math.abs(lon) < 1e-6);
}

function tsToMs(ts) {
  return ts && typeof ts.toDate === "function" ? ts.toDate().getTime() : 0;
}

function fmtSticky(entry, fmtFn) {
  if (!entry || entry.value == null) return "-";
  const ageMs = entry.tsMs ? Math.max(0, Date.now() - entry.tsMs) : 0;
  const stale = entry.tsMs > 0 && ageMs > FIELD_STALE_MS;
  const suffix = stale ? ` (cu ${Math.round(ageMs / 60000)}p)` : (entry.carried ? " (cu)" : "");
  return `${fmtFn(entry.value)}${suffix}`;
}

function updateStickyVitals(docs) {
  // Duyet tu cu -> moi de gia tri hop le gan nhat thang
  for (let i = docs.length - 1; i >= 0; i--) {
    const e = docs[i];
    const t = tsToMs(e.server_ts);
    if (isValidNumber(e.hr) && e.hr > 0 && e.hr <= 300) {
      stickyVitals.hr = { value: e.hr, tsMs: t };
    }
    if (isValidNumber(e.spo2) && e.spo2 > 0 && e.spo2 <= 10000) {
      stickyVitals.spo2 = { value: e.spo2, tsMs: t };
    }
    if (isValidGps(e.lat, e.lon)) {
      stickyVitals.gps = { value: { lat: e.lat, lon: e.lon }, tsMs: t };
    }
  }
}

function updateStickyEnv(e) {
  if (!e) return;
  const t = tsToMs(e.server_ts);
  for (const k of ["temp_c", "hum_rh", "press_hpa", "pm25"]) {
    if (isValidNumber(e[k])) {
      stickyEnv[k] = { value: e[k], tsMs: t };
    }
  }
}

function say(text) {
  $("msg").textContent = text || "";
}

function fmtTs(ts) {
  return ts && typeof ts.toDate === "function"
    ? ts.toDate().toLocaleString("vi-VN")
    : "-";
}

function row(label, value) {
  const div = document.createElement("div");
  div.className = "row";
  const k = document.createElement("span");
  k.className = "muted";
  k.textContent = label;
  const v = document.createElement("span");
  v.textContent = value;
  div.append(k, v);
  return div;
}

function render(host, records, toRows) {
  host.replaceChildren();
  if (!records.length) {
    const p = document.createElement("span");
    p.className = "muted";
    p.textContent = "Chua co du lieu";
    host.append(p);
    return;
  }
  records.forEach((r) => host.append(...toRows(r)));
}

function eventRows(e, useSticky = false) {
  const hrEntry = isValidNumber(e.hr) && e.hr > 0
    ? { value: e.hr, tsMs: tsToMs(e.server_ts), carried: false }
    : (useSticky && stickyVitals.hr ? { ...stickyVitals.hr, carried: true } : null);
  const spo2Entry = isValidNumber(e.spo2) && e.spo2 > 0
    ? { value: e.spo2, tsMs: tsToMs(e.server_ts), carried: false }
    : (useSticky && stickyVitals.spo2 ? { ...stickyVitals.spo2, carried: true } : null);
  const gpsEntry = isValidGps(e.lat, e.lon)
    ? { value: { lat: e.lat, lon: e.lon }, tsMs: tsToMs(e.server_ts), carried: false }
    : (useSticky && stickyVitals.gps ? { ...stickyVitals.gps, carried: true } : null);
  const rows = [
    row("Nhan", `${e.label || "-"} (${e.conf != null ? e.conf : "-"}%)`),
    row("HR", fmtSticky(hrEntry, (v) => `${v} bpm`)),
    row("SpO2", fmtSticky(spo2Entry, (v) => `${(v / 100).toFixed(0)}%`)),
    row("Nhiet do", isValidNumber(e.temp_c) ? `${e.temp_c}°C` : "-"),
  ];
  if (gpsEntry) {
    rows.push(row("GPS", fmtSticky(gpsEntry, (g) => `${g.lat.toFixed(5)}, ${g.lon.toFixed(5)}`)));
  }
  rows.push(row("Thoi gian", fmtTs(e.server_ts)));
  return rows;
}

function alertRows(a) {
  return [
    row("Loai", KIND_LABEL[a.kind] || a.kind || "-"),
    row("Muc", a.level || "-"),
    row("Chi tiet", a.kind === "spo2"
      ? `${Math.round((a.spo2 || 0) / 100)}%`
      : `do tin cay ${a.conf ?? "-"}%`),
    row("Thoi gian", fmtTs(a.server_ts)),
  ];
}

function sessionCard(s) {
  const box = document.createElement("div");
  box.className = "session-box";

  const head = document.createElement("div");
  head.className = "session-head";
  const mins = Math.max(1, Math.round((s.window_sec || 900) / 60));
  const title = document.createElement("strong");
  title.textContent = `Phien ${mins} phut (${fmtTs(s.server_ts)})`;
  const pill = document.createElement("span");
  const risk = s.risk || "insufficient";
  pill.className = `badge badge-${risk}`;
  pill.textContent = s.risk_label || risk;
  head.append(title, pill);
  box.append(head);

  box.append(
    row("Ty le kho khe (Wheeze Burden)", `${s.wheeze_burden_pct ?? 0}%`),
    row("So lan su kien", `Kho khe: ${s.n_wheeze ?? 0} | Nghi ngo: ${s.n_suspected ?? 0} | Ho: ${s.n_cough ?? 0} | Binh thuong: ${s.n_normal ?? 0}`),
    row("Chat luong am thanh", `${s.audio_quality_pct ?? 0}% (${s.n_valid ?? 0}/${s.n_total ?? 0} mau hop le)`),
    row("Nhip tim / SpO2", `HR TB: ${s.hr_avg ?? "-"} | SpO2 min: ${s.spo2_min != null ? s.spo2_min + "%" : "-"}`),
  );

  if (s.env_pm25 != null || s.env_temp_c != null || s.env_hum_rh != null) {
    box.append(row(
      "Moi truong phien",
      `PM2.5: ${s.env_pm25 ?? "-"} µg/m³ | ${s.env_temp_c ?? "-"}°C | Am: ${s.env_hum_rh ?? "-"}%`,
    ));
  }
  if (s.env_note) {
    const en = document.createElement("div");
    en.className = "env-note";
    en.textContent = s.env_note;
    box.append(en);
  }
  if (s.advice) {
    const adv = document.createElement("p");
    adv.className = "advice";
    adv.textContent = s.advice;
    box.append(adv);
  }
  if (s.disclaimer) {
    const dis = document.createElement("div");
    dis.className = "disclaimer";
    dis.textContent = s.disclaimer;
    box.append(dis);
  }
  return [box];
}

function renderTrend(sessions) {
  const host = $("trend");
  host.replaceChildren();
  if (!sessions.length) {
    const p = document.createElement("span");
    p.className = "muted";
    p.textContent = "Chua co du lieu xu huong";
    host.append(p);
    return;
  }
  const items = [...sessions].reverse(); // cu -> moi
  const W = 400, H = 120, padL = 28, padB = 22, padT = 12, padR = 10;
  const plotW = W - padL - padR, plotH = H - padT - padB;
  const maxVal = Math.max(25, ...items.map((s) => Number(s.wheeze_burden_pct || 0)));
  const colors = { low: "#1e8e3e", moderate: "#d97706", high: "#c0392b", insufficient: "#64748b" };
  const ns = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(ns, "svg");
  svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
  svg.setAttribute("class", "trend-svg");

  // Duong moc 15% (nguong canh bao cao)
  const y15 = padT + plotH * (1 - 15 / maxVal);
  const guide = document.createElementNS(ns, "line");
  guide.setAttribute("x1", padL); guide.setAttribute("x2", W - padR);
  guide.setAttribute("y1", y15); guide.setAttribute("y2", y15);
  guide.setAttribute("stroke", "#c0392b66"); guide.setAttribute("stroke-dasharray", "4 3");
  svg.append(guide);

  const step = plotW / items.length;
  const barW = Math.min(28, Math.max(8, step * 0.6));
  items.forEach((s, i) => {
    const val = Number(s.wheeze_burden_pct || 0);
    const bh = Math.max(2, plotH * (val / maxVal));
    const x = padL + i * step + (step - barW) / 2;
    const y = padT + plotH - bh;
    const rect = document.createElementNS(ns, "rect");
    rect.setAttribute("x", x); rect.setAttribute("y", y);
    rect.setAttribute("width", barW); rect.setAttribute("height", bh);
    rect.setAttribute("rx", "3");
    rect.setAttribute("fill", colors[s.risk] || colors.low);
    svg.append(rect);

    const lbl = document.createElementNS(ns, "text");
    lbl.setAttribute("x", x + barW / 2); lbl.setAttribute("y", H - 6);
    lbl.setAttribute("text-anchor", "middle"); lbl.setAttribute("font-size", "9");
    lbl.setAttribute("fill", "currentColor");
    lbl.textContent = `${val.toFixed(0)}%`;
    svg.append(lbl);
  });
  host.append(svg);
}

function exportSessionsCsv() {
  if (!latestSessions.length) { say("Chua co phien nao de xuat CSV."); return; }
  const cols = ["ended_epoch", "risk", "wheeze_burden_pct", "n_wheeze", "n_suspected", "n_cough",
                "n_normal", "audio_quality_pct", "hr_avg", "spo2_min", "env_pm25", "env_hum_rh", "advice"];
  const esc = (v) => `"${String(v ?? "").replace(/"/g, '""')}"`;
  const lines = [cols.join(","), ...latestSessions.map((s) => cols.map((c) => esc(s[c])).join(","))];
  const blob = new Blob(["\uFEFF" + lines.join("\n")], { type: "text/csv;charset=utf-8" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = `asthma_sessions_${new Date().toISOString().slice(0, 10)}.csv`;
  a.click();
  URL.revokeObjectURL(a.href);
}

function envRows(e) {
  const pick = (k) => isValidNumber(e[k])
    ? { value: e[k], tsMs: tsToMs(e.server_ts), carried: false }
    : (stickyEnv[k] ? { ...stickyEnv[k], carried: true } : null);
  return [
    row("Nhiet do", fmtSticky(pick("temp_c"), (v) => `${v}°C`)),
    row("Do am", fmtSticky(pick("hum_rh"), (v) => `${v}%`)),
    row("Ap suat", fmtSticky(pick("press_hpa"), (v) => `${v} hPa`)),
    row("PM2.5", fmtSticky(pick("pm25"), (v) => `${v} µg/m³`)),
    row("Cap nhat", fmtTs(e.server_ts)),
  ];
}

function renderEnv() {
  const host = $("env");
  host.replaceChildren();
  if (!latestEnv) {
    const p = document.createElement("span");
    p.className = "muted";
    p.textContent = "Chua co du lieu moi truong";
    host.append(p);
    return;
  }
  host.append(...envRows(latestEnv));
}

function updateBanner() {
  const ts = latestEnv && latestEnv.server_ts;
  const t = ts && typeof ts.toDate === "function" ? ts.toDate().getTime() : 0;
  $("offline-banner").classList.toggle("show",
    !t || Date.now() - t > ENV_STALE_MS);
}

function start(user) {
  let nodeSub = null;
  unsubs.push(() => { if (nodeSub) nodeSub(); nodeSub = null; });
  // Theo doi danh sach thiet bi de tu gan lai khi thiet bi dau tien xuat hien.
  unsubs.push(onSnapshot(collection(db, "devices"), (snap) => {
    if (nodeSub) { nodeSub(); nodeSub = null; }
    if (snap.empty) {
      render($("current"), [], () => []);
      return;
    }
    const nodeId = snap.docs[0].id;
    nodeSub = onSnapshot(
      query(collection(db, "devices", nodeId, "events"), orderBy("server_ts", "desc"), limit(20)),
      (qs) => {
        const docs = qs.docs.map((d) => d.data());
        updateStickyVitals(docs);
        render($("events"), docs, (e) => eventRows(e, false));
        render($("current"), docs.slice(0, 1), (e) => eventRows(e, true));
      },
      (err) => say(err.message),
    );
  }, (err) => say(err.message)));

  unsubs.push(onSnapshot(
    query(collection(db, "sessions"), orderBy("server_ts", "desc"), limit(10)),
    (qs) => {
      latestSessions = qs.docs.map((d) => d.data());
      render($("sessions"), latestSessions, sessionCard);
      renderTrend(latestSessions);
    },
    (err) => say(err.message),
  ));

  unsubs.push(onSnapshot(
    query(collection(db, "alerts"), orderBy("server_ts", "desc"), limit(10)),
    (qs) => render($("alerts"), qs.docs.map((d) => d.data()), alertRows),
    (err) => say(err.message),
  ));

  // Ban tin moi truong moi nhat + banner mat ket noi (env = nhip tim 2 phut).
  latestEnv = null;
  stickyEnv = {};
  stickyVitals = {};
  unsubs.push(onSnapshot(
    query(collection(db, "env"), orderBy("server_ts", "desc"), limit(1)),
    (qs) => {
      latestEnv = qs.empty ? null : qs.docs[0].data();
      updateStickyEnv(latestEnv);
      renderEnv();
      updateBanner();
    },
    (err) => say(err.message),
  ));
  const bannerTimer = setInterval(updateBanner, 30000);
  unsubs.push(() => clearInterval(bannerTimer));

  // Tab dang mo thi FCM giao cho trang, service worker khong chay -> hien trong #msg.
  try {
    unsubs.push(onMessage(getMessaging(app), (payload) => {
      const n = payload.notification || {};
      say(`${n.title || "Asthma AIoT"}: ${n.body || ""}`);
    }));
  } catch (err) {
    // Trinh duyet khong ho tro messaging: van xem du lieu binh thuong.
  }
}

async function enablePush(user) {
  if (!("Notification" in window)) throw new Error("Trinh duyet khong ho tro thong bao.");
  if ((await Notification.requestPermission()) !== "granted") {
    throw new Error("Ban da tu choi quyen thong bao.");
  }
  const registration = await navigator.serviceWorker.register("./firebase-messaging-sw.js");
  const token = await getToken(getMessaging(app), { vapidKey, serviceWorkerRegistration: registration });
  if (!token) throw new Error("Khong lay duoc token FCM.");
  const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(token));
  const hash = [...new Uint8Array(digest)].map((b) => b.toString(16).padStart(2, "0")).join("");
  await setDoc(doc(db, "users", user.uid, "tokens", hash), {
    token,
    platform: navigator.platform,
    created_at: serverTimestamp(),
    updated_at: serverTimestamp(),
  }, { merge: true });
  say("Da bat thong bao.");
}

$("login").addEventListener("submit", (ev) => {
  ev.preventDefault();
  say("");
  signInWithEmailAndPassword(auth, $("email").value.trim(), $("pass").value)
    .catch((err) => say(err.message));
});

$("logout").addEventListener("click", () => signOut(auth));

$("enable-push").addEventListener("click", () => {
  say("");
  enablePush(auth.currentUser).catch((err) => say(err.message));
});
$("print-report").addEventListener("click", () => window.print());
$("export-csv").addEventListener("click", exportSessionsCsv);

onAuthStateChanged(auth, (user) => {
  unsubs.forEach((u) => u());
  unsubs = [];
  $("login").classList.toggle("hidden", !!user);
  $("app").classList.toggle("hidden", !user);
  if (user) start(user);
});
