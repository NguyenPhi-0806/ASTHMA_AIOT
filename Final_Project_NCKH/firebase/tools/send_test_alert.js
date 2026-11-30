#!/usr/bin/env node
// Gửi một sự kiện GIẢ LẬP vào Firestore, giống hệt firmware ESP32-S3 gửi
// (cùng commit: tạo devices/{D}/events/{id} + cập nhật lastEvent, lastSeen).
//
// Dùng quyền của tài khoản đang `firebase login` (IAM, bỏ qua security rules),
// nên không cần đăng nhập ẩn danh như thiết bị thật.
//
// Giống thiết bị: không có `test`, `fw` lấy từ devices/{D}, `seq` = seq lớn nhất + 1,
// xác suất 4 chữ số lẻ, không có hr/spo2 (trừ khi truyền --hr/--spo2).
// Khác duy nhất: id document là e<seq 10 số><8 hex> (firmware dùng e<seq 10 số>),
// để không chiếm id mà thiết bị sẽ dùng cho lần đo thật tiếp theo và để --cleanup
// nhận ra. App không hiển thị id document.
//
//   node tools/send_test_alert.js --list
//   node tools/send_test_alert.js                       # WHEEZE từ CHECK
//   node tools/send_test_alert.js --type SUSPECTED --source MONITOR
//   node tools/send_test_alert.js --pwheeze 0.91 --hr 104 --spo2 93
//   node tools/send_test_alert.js --test                # thêm cờ test -> app hiện [TEST]
//   node tools/send_test_alert.js --cleanup             # xoá mọi sự kiện giả lập
//
// Loại: WHEEZE (high) | SUSPECTED (watch) | NORMAL | COUGH | UNCERTAIN (info).

const { execSync } = require('child_process');
const crypto = require('crypto');

const PROJECT = process.env.FB_PROJECT || 'asthma-aiot-0806';
const BASE = `projects/${PROJECT}/databases/(default)/documents`;
const API = 'https://firestore.googleapis.com/v1/';
const SEVERITY = { WHEEZE: 'high', SUSPECTED: 'watch', NORMAL: 'info', COUGH: 'info', UNCERTAIN: 'info' };
const SIM_ID = /^(e\d{10}[0-9a-f]{8}|sim\d+)$/;

function args() {
  const a = process.argv.slice(2);
  const o = { type: 'WHEEZE', source: 'CHECK' };
  for (let i = 0; i < a.length; i++) {
    const k = a[i].replace(/^--/, '');
    if (['list', 'cleanup', 'test'].includes(k)) o[k] = true;
    else o[k] = a[++i];
  }
  o.type = o.type.toUpperCase();
  o.source = o.source.toUpperCase();
  if (!SEVERITY[o.type]) throw new Error(`--type phải là một trong: ${Object.keys(SEVERITY).join(', ')}`);
  if (!['CHECK', 'MONITOR'].includes(o.source)) throw new Error('--source phải là CHECK hoặc MONITOR');
  return o;
}

async function accessToken() {
  const lib = execSync('npm root -g').toString().trim() + '/firebase-tools/lib/';
  const auth = require(lib + 'auth');
  const scopes = require(lib + 'scopes');
  const acct = auth.getGlobalDefaultAccount();
  if (!acct) throw new Error('Chưa đăng nhập: chạy `firebase login` trước.');
  const t = await auth.getAccessToken(acct.tokens.refresh_token, [scopes.CLOUD_PLATFORM]);
  return t.access_token;
}

async function api(token, method, path, body) {
  const r = await fetch(API + path, {
    method,
    headers: { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' },
    body: body && JSON.stringify(body),
  });
  const j = await r.json();
  if (j.error) throw new Error(`${method} ${path}: ${j.error.status} ${j.error.message}`);
  return j;
}

const val = (v) => (v && Object.values(v)[0]);
const id = (doc) => doc.name.split('/').pop();
const docs = async (token, path) => (await api(token, 'GET', `${BASE}${path}?pageSize=300`)).documents || [];

// Mọi thiết bị đã được chủ xác nhận trong users/{uid}/devices.
async function linkedDevices(token) {
  const out = [];
  for (const d of await docs(token, '/devices')) {
    const owner = val(d.fields?.ownerUid);
    if (!owner) continue;
    try {
      const link = await api(token, 'GET', `${BASE}/users/${owner}/devices/${id(d)}`);
      out.push({
        deviceUid: id(d),
        ownerUid: owner,
        name: val(link.fields?.name) || val(d.fields?.name) || '',
        fw: val(d.fields?.fw),
      });
    } catch (_) { /* chưa liên kết -> app sẽ bỏ qua */ }
  }
  return out;
}

const rnd = (lo, hi) => +(lo + Math.random() * (hi - lo)).toFixed(4);

function probs(o) {
  const p = {
    WHEEZE: { w: rnd(0.80, 0.92), n: rnd(0.04, 0.10), c: rnd(0.02, 0.05) },
    SUSPECTED: { w: rnd(0.52, 0.66), n: rnd(0.22, 0.32), c: rnd(0.03, 0.07) },
    NORMAL: { w: rnd(0.01, 0.03), n: rnd(0.82, 0.90), c: rnd(0.03, 0.06) },
    COUGH: { w: rnd(0.02, 0.05), n: rnd(0.10, 0.20), c: rnd(0.68, 0.80) },
    UNCERTAIN: { w: rnd(0.25, 0.35), n: rnd(0.30, 0.40), c: rnd(0.15, 0.25) },
  }[o.type];
  if (o.pwheeze != null) p.w = Number(o.pwheeze);
  return p;
}

async function cleanup(token, links) {
  let n = 0;
  for (const l of links) {
    const real = [];
    for (const d of await docs(token, `/devices/${l.deviceUid}/events`)) {
      if (!SIM_ID.test(id(d))) { real.push(d); continue; }
      await api(token, 'DELETE', d.name);
      console.log(`Đã xoá ${val(d.fields.type)} ${val(d.fields.createdAt)}  (${id(d)})`);
      n++;
    }
    await restoreLastEvent(token, l.deviceUid, real);
  }
  console.log(n ? `Xoá ${n} sự kiện giả lập.` : 'Không có sự kiện giả lập nào.');
}

// lastEvent phải trỏ về sự kiện thật mới nhất (không phải sự kiện giả lập đã xoá).
async function restoreLastEvent(token, deviceUid, real) {
  const devPath = `${BASE}/devices/${deviceUid}`;
  const dev = await api(token, 'GET', devPath);
  const cur = dev.fields?.lastEvent?.mapValue?.fields;
  const latest = [...real]
    .sort((a, b) => val(b.fields.createdAt).localeCompare(val(a.fields.createdAt)))[0];
  const want = latest && val(latest.fields.createdAt);
  if (!cur || !want || Date.parse(val(cur.at)) === Date.parse(want)) return;
  const fields = { type: latest.fields.type, at: { timestampValue: want } };
  if (latest.fields.pWheeze) fields.pWheeze = latest.fields.pWheeze;
  await api(token, 'PATCH', `${devPath}?updateMask.fieldPaths=lastEvent`, {
    fields: { lastEvent: { mapValue: { fields } } },
  });
  console.log(`Khôi phục lastEvent = ${val(fields.type)} ${want}`);
}

(async () => {
  const o = args();
  const token = await accessToken();
  const links = await linkedDevices(token);

  if (o.list) {
    if (!links.length) console.log('Không có thiết bị nào đã liên kết.');
    for (const l of links) console.log(`${l.deviceUid}  owner=${l.ownerUid}  "${l.name}"  fw=${l.fw}`);
    return;
  }
  if (o.cleanup) return cleanup(token, links);

  const target = o.device ? links.find((l) => l.deviceUid === o.device) : links.length === 1 ? links[0] : null;
  if (!target) {
    throw new Error(o.device
      ? `Thiết bị ${o.device} chưa được liên kết (users/{uid}/devices) -> app sẽ không báo.`
      : `Có ${links.length} thiết bị đã liên kết, hãy chọn bằng --device (xem --list).`);
  }

  const events = await docs(token, `/devices/${target.deviceUid}/events`);
  const seq = o.seq != null ? Number(o.seq)
    : Math.max(0, ...events.map((d) => Number(val(d.fields.seq)) || 0)) + 1;
  const p = probs(o);
  const conf = Math.round(Math.max(p.w, p.n, p.c) * 100);

  const fields = {
    ownerUid: { stringValue: target.ownerUid },
    type: { stringValue: o.type },
    severity: { stringValue: SEVERITY[o.type] },
    source: { stringValue: o.source },
    pWheeze: { doubleValue: p.w },
    pNormal: { doubleValue: p.n },
    pCough: { doubleValue: p.c },
    conf: { integerValue: String(conf) },
    seq: { integerValue: String(seq) },
  };
  if (target.fw) fields.fw = { stringValue: target.fw };
  if (o.hr != null) fields.hr = { integerValue: String(Math.round(Number(o.hr))) };
  if (o.spo2 != null) fields.spo2 = { doubleValue: Number(o.spo2) };
  if (o.test) fields.test = { booleanValue: true };

  const eventId = `e${String(seq).padStart(10, '0')}${crypto.randomBytes(4).toString('hex')}`;
  const devPath = `${BASE}/devices/${target.deviceUid}`;
  await api(token, 'POST', `${BASE}:commit`, {
    writes: [
      {
        update: { name: `${devPath}/events/${eventId}`, fields },
        currentDocument: { exists: false },
        updateTransforms: [{ fieldPath: 'createdAt', setToServerValue: 'REQUEST_TIME' }],
      },
      {
        update: {
          name: devPath,
          fields: { lastEvent: { mapValue: { fields: { type: fields.type, pWheeze: fields.pWheeze } } } },
        },
        updateMask: { fieldPaths: ['lastEvent.type', 'lastEvent.pWheeze'] },
        updateTransforms: [
          { fieldPath: 'lastEvent.at', setToServerValue: 'REQUEST_TIME' },
          { fieldPath: 'lastSeen', setToServerValue: 'REQUEST_TIME' },
        ],
      },
    ],
  });

  const saved = await api(token, 'GET', `${devPath}/events/${eventId}`);
  console.log(`Đã gửi ${o.type} (${SEVERITY[o.type]}, ${o.source}) tới "${target.name}"`);
  console.log(`  seq=${seq}  pWheeze=${p.w}  pNormal=${p.n}  pCough=${p.c}  conf=${conf}  fw=${target.fw || '-'}`);
  console.log(`  createdAt=${val(saved.fields.createdAt)}`);
})().catch((e) => {
  console.error('Lỗi:', e.message);
  process.exit(1);
});
