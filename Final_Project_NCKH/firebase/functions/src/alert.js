'use strict';

/**
 * Pure helpers for building FCM alert messages from device events.
 * No Firebase imports here, so everything can be unit-tested with plain Node.
 */

const ALERT_SEVERITIES = Object.freeze(['high', 'watch']);
const ANDROID_CHANNEL_ID = 'asthma_alerts';
// Periodic room-environment reports: separate, quieter Android channel.
const REPORT_CHANNEL_ID = 'env_reports';
const REPORT_TYPE = 'ENV_REPORT';
// Vietnam has no DST: local time = UTC+7. Reports are not pushed at night.
const LOCAL_UTC_OFFSET_H = 7;
const QUIET_HOURS = Object.freeze({ from: 22, to: 6 }); // [22:00, 06:00)
const DEFAULT_DEVICE_NAME = 'Thiết bị';
const TEST_PREFIX = '[TEST] ';
const MAX_TOKENS_PER_MULTICAST = 500; // FCM limit for sendEachForMulticast

const TITLES = Object.freeze({
  WHEEZE: '⚠️ Phát hiện tiếng khò khè',
  SUSPECTED: 'Nghi ngờ khò khè',
  BATTERY_LOW: '🔋 Pin thiết bị sắp hết',
  ENV_REPORT: '🌤️ Báo cáo môi trường trong phòng',
});
const ENV_ALERT_TITLES = Object.freeze({
  high: '⚠️ Môi trường nguy cơ cao cho người hen',
  watch: '🌫️ Môi trường trong phòng cần chú ý',
});

// Reason codes written by the firmware (env_alert.h) -> Vietnamese text.
const REASON_TEXT = Object.freeze({
  PM25_HIGH: 'bụi mịn PM2.5 cao',
  HUMID_HIGH: 'độ ẩm cao',
  HUMID_LOW: 'không khí khô',
  TEMP_HIGH: 'phòng nóng',
  TEMP_LOW: 'phòng lạnh',
  TEMP_SWING: 'nhiệt độ thay đổi đột ngột',
  PRESSURE_DROP: 'áp suất giảm nhanh, thời tiết chuyển xấu',
});
// Used if the firmware ever marks another event type as high/watch.
const FALLBACK_TITLE = 'Cảnh báo từ thiết bị hen suyễn';

// FCM error codes meaning "this token will never work again" -> delete it.
const STALE_TOKEN_ERRORS = Object.freeze(new Set([
  'messaging/registration-token-not-registered',
  'messaging/invalid-registration-token',
  'messaging/invalid-argument',
]));

/** 'high' / 'watch' events and periodic ENV_REPORT events trigger a push. */
function shouldNotify(event) {
  if (!event || typeof event !== 'object') return false;
  return ALERT_SEVERITIES.includes(event.severity) || event.type === REPORT_TYPE;
}

/** Local (UTC+7) hour is inside the night window when periodic reports stay silent. */
function isQuietHour(date) {
  const d = date instanceof Date ? date : new Date(date);
  if (Number.isNaN(d.getTime())) return false;
  const h = (d.getUTCHours() + LOCAL_UTC_OFFSET_H) % 24;
  return h >= QUIET_HOURS.from || h < QUIET_HOURS.to;
}

/** "PM25_HIGH,HUMID_HIGH" -> "Bụi mịn PM2.5 cao, độ ẩm cao" ('' if none known). */
function describeReasons(reasons) {
  if (typeof reasons !== 'string') return '';
  const parts = reasons.split(',').map((r) => REASON_TEXT[r.trim()]).filter(Boolean);
  if (parts.length === 0) return '';
  const text = parts.join(', ');
  return text.charAt(0).toUpperCase() + text.slice(1);
}

function finite(v) {
  return typeof v === 'number' && Number.isFinite(v);
}

/** "27.3°C · ẩm 65% · PM2.5 ~12 µg/m³ · pin 78%" (missing values are left out). */
function formatEnv(env, battery) {
  const parts = [];
  const e = env && typeof env === 'object' ? env : {};
  if (finite(e.t)) parts.push(`${e.t.toFixed(1)}°C`);
  if (finite(e.rh)) parts.push(`ẩm ${Math.round(e.rh)}%`);
  if (finite(e.pm25)) parts.push(`PM2.5 ~${Math.round(e.pm25)} µg/m³`);
  if (battery && finite(battery.pct)) parts.push(`pin ${Math.round(battery.pct)}%`);
  return parts.join(' · ');
}

/** 0.873 -> 87. Clamped to 0..100. Returns null if p is not a finite number. */
function formatPercent(p) {
  if (typeof p !== 'number' || !Number.isFinite(p)) return null;
  return Math.round(Math.min(1, Math.max(0, p)) * 100);
}

/** First non-empty string among the candidates, else "Thiết bị". */
function resolveDeviceName(...candidates) {
  for (const c of candidates) {
    if (typeof c === 'string' && c.trim() !== '') return c.trim();
  }
  return DEFAULT_DEVICE_NAME;
}

function buildTitle(event) {
  const base = event.type === 'ENV_ALERT'
    ? ENV_ALERT_TITLES[event.severity] || ENV_ALERT_TITLES.watch
    : TITLES[event.type] || FALLBACK_TITLE;
  return event.test === true ? TEST_PREFIX + base : base;
}

function buildBody(event, deviceName) {
  const envText = formatEnv(event.env, event.battery);
  if (event.type === 'ENV_ALERT') {
    const why = describeReasons(event.reasons) || 'Môi trường bất lợi';
    return `${deviceName}: ${why}${envText ? ` (${envText})` : ''} — mở app để xem lời khuyên`;
  }
  if (event.type === REPORT_TYPE) {
    const why = describeReasons(event.reasons);
    const state = why ? `lưu ý ${why.charAt(0).toLowerCase()}${why.slice(1)}` : 'môi trường ổn định';
    return `${deviceName}: ${envText || 'chưa có số đo'} — ${state}`;
  }
  if (event.type === 'BATTERY_LOW') {
    const b = event.battery && typeof event.battery === 'object' ? event.battery : {};
    const pct = finite(b.pct) ? `pin còn ${Math.round(b.pct)}%` : 'pin yếu';
    const v = finite(b.v) ? ` (${b.v.toFixed(2)} V)` : '';
    return `${deviceName}: ${pct}${v} — hãy sạc thiết bị`;
  }
  const pct = formatPercent(event.pWheeze);
  const detail = pct === null ? 'có sự kiện cần chú ý' : `khả năng khò khè ${pct}%`;
  return `${deviceName}: ${detail} — mở app để xem chi tiết`;
}

/**
 * Build the MulticastMessage passed to messaging.sendEachForMulticast().
 * All `data` values are strings (FCM requirement).
 */
function buildAlertMessage({ event, deviceId, eventId, deviceName, tokens }) {
  const name = resolveDeviceName(deviceName);
  return {
    tokens: [...tokens],
    notification: {
      title: buildTitle(event),
      body: buildBody(event, name),
    },
    data: {
      deviceId: String(deviceId),
      eventId: String(eventId),
      type: String(event.type ?? ''),
    },
    android: event.type === REPORT_TYPE
      ? { priority: 'normal', notification: { channelId: REPORT_CHANNEL_ID } }
      : { priority: 'high', notification: { channelId: ANDROID_CHANNEL_ID } },
  };
}

/**
 * Turn the docs of users/{uid}/fcmTokens into a de-duplicated token list.
 * The doc id is the token (contract); a non-empty `token` field wins if present.
 *
 * @param {Array<{id: string, data?: object}>} docs
 * @returns {{tokens: string[], docIdsByToken: Map<string, string[]>}}
 */
function collectTokens(docs) {
  const docIdsByToken = new Map();
  for (const doc of docs || []) {
    if (!doc || typeof doc.id !== 'string') continue;
    const field = doc.data && typeof doc.data.token === 'string' ? doc.data.token.trim() : '';
    const token = field || doc.id.trim();
    if (!token) continue;
    if (!docIdsByToken.has(token)) docIdsByToken.set(token, []);
    docIdsByToken.get(token).push(doc.id);
  }
  return { tokens: [...docIdsByToken.keys()], docIdsByToken };
}

/**
 * Tokens whose send failed with an "unregistered / invalid" error.
 * `responses` is BatchResponse.responses, aligned index-by-index with `tokens`.
 */
function tokensToDelete(tokens, responses) {
  const out = [];
  (responses || []).forEach((r, i) => {
    if (!r || r.success) return;
    const code = r.error && (r.error.code || (r.error.errorInfo && r.error.errorInfo.code));
    if (STALE_TOKEN_ERRORS.has(code) && i < tokens.length) out.push(tokens[i]);
  });
  return out;
}

function chunk(arr, size) {
  if (!(size > 0)) throw new RangeError('size must be > 0');
  const out = [];
  for (let i = 0; i < arr.length; i += size) out.push(arr.slice(i, i + size));
  return out;
}

module.exports = {
  ALERT_SEVERITIES,
  ANDROID_CHANNEL_ID,
  REPORT_CHANNEL_ID,
  REPORT_TYPE,
  REASON_TEXT,
  isQuietHour,
  describeReasons,
  formatEnv,
  DEFAULT_DEVICE_NAME,
  FALLBACK_TITLE,
  MAX_TOKENS_PER_MULTICAST,
  STALE_TOKEN_ERRORS,
  TITLES,
  shouldNotify,
  formatPercent,
  resolveDeviceName,
  buildTitle,
  buildBody,
  buildAlertMessage,
  collectTokens,
  tokensToDelete,
  chunk,
};
