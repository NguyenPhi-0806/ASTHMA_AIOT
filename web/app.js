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
let unsubs = [];
let latestEnv = null;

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

function eventRows(e) {
  return [
    row("Nhan", `${e.label || "-"} (${e.conf ?? "-"}%)`),
    row("HR", e.hr ?? "-"),
    row("SpO2", e.spo2 ? (e.spo2 / 100).toFixed(0) + "%" : "-"),
    row("Nhiet do", e.temp_c != null ? `${e.temp_c}°C` : "-"),
    row("Thoi gian", fmtTs(e.server_ts)),
  ];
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

function envRows(e) {
  return [
    row("Nhiet do", e.temp_c != null ? `${e.temp_c}°C` : "-"),
    row("Do am", e.hum_rh != null ? `${e.hum_rh}%` : "-"),
    row("Ap suat", e.press_hpa != null ? `${e.press_hpa} hPa` : "-"),
    row("PM2.5", e.pm25 != null ? `${e.pm25} µg/m³` : "-"),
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
        render($("events"), docs, eventRows);
        render($("current"), docs.slice(0, 1), eventRows);
      },
      (err) => say(err.message),
    );
  }, (err) => say(err.message)));

  unsubs.push(onSnapshot(
    query(collection(db, "alerts"), orderBy("server_ts", "desc"), limit(10)),
    (qs) => render($("alerts"), qs.docs.map((d) => d.data()), alertRows),
    (err) => say(err.message),
  ));

  // Ban tin moi truong moi nhat + banner mat ket noi (env = nhip tim 2 phut).
  latestEnv = null;
  unsubs.push(onSnapshot(
    query(collection(db, "env"), orderBy("server_ts", "desc"), limit(1)),
    (qs) => {
      latestEnv = qs.empty ? null : qs.docs[0].data();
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

onAuthStateChanged(auth, (user) => {
  unsubs.forEach((u) => u());
  unsubs = [];
  $("login").classList.toggle("hidden", !!user);
  $("app").classList.toggle("hidden", !user);
  if (user) start(user);
});
