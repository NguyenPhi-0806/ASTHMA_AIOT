'use strict';

/**
 * Pure helpers for building FCM alert messages from device events.
 * No Firebase imports here, so everything can be unit-tested with plain Node.
 */

const ALERT_SEVERITIES = Object.freeze(['high', 'watch']);
const ANDROID_CHANNEL_ID = 'asthma_alerts';
const DEFAULT_DEVICE_NAME = 'Thiết bị';
const TEST_PREFIX = '[TEST] ';
const MAX_TOKENS_PER_MULTICAST = 500; // FCM limit for sendEachForMulticast

const TITLES = Object.freeze({
  WHEEZE: '⚠️ Phát hiện tiếng khò khè',
  SUSPECTED: 'Nghi ngờ khò khè',
});
// Used if the firmware ever marks another event type as high/watch.
const FALLBACK_TITLE = 'Cảnh báo từ thiết bị hen suyễn';

// FCM error codes meaning "this token will never work again" -> delete it.
const STALE_TOKEN_ERRORS = Object.freeze(new Set([
  'messaging/registration-token-not-registered',
  'messaging/invalid-registration-token',
  'messaging/invalid-argument',
]));

/** Only 'high' and 'watch' events trigger a push. */
function shouldNotify(event) {
  return !!event && typeof event === 'object' && ALERT_SEVERITIES.includes(event.severity);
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
  const base = TITLES[event.type] || FALLBACK_TITLE;
  return event.test === true ? TEST_PREFIX + base : base;
}

function buildBody(event, deviceName) {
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
    android: {
      priority: 'high',
      notification: { channelId: ANDROID_CHANNEL_ID },
    },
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
