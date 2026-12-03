'use strict';

// Unit tests for the Cloud Function handler, using an in-memory fake of the
// small part of the firebase-admin Firestore / Messaging API it touches.

const { describe, it, beforeEach } = require('node:test');
const assert = require('node:assert/strict');

const { handleEventCreated } = require('../../functions/src/handler');

// ---------------------------------------------------------------- fakes

function fakeDb(initial = {}) {
  // 'a/b/c/d' -> data; an `undefined` value in `initial` means "doc does not exist".
  const store = new Map(Object.entries(initial).filter(([, v]) => v !== undefined));
  const deleted = [];

  const snap = (path) => {
    const data = store.get(path);
    return {
      id: path.split('/').pop(),
      exists: data !== undefined,
      data: () => (data === undefined ? undefined : { ...data }),
      get: (field) => (data === undefined ? undefined : data[field]),
    };
  };

  const doc = (path) => ({
    path,
    get: async () => snap(path),
    delete: async () => { deleted.push(path); store.delete(path); },
    collection: (name) => collection(`${path}/${name}`),
  });

  const collection = (path) => ({
    doc: (id) => doc(`${path}/${id}`),
    get: async () => {
      const prefix = `${path}/`;
      const docs = [...store.keys()]
        .filter((k) => k.startsWith(prefix) && !k.slice(prefix.length).includes('/'))
        .map(snap);
      return { docs, size: docs.length, empty: docs.length === 0 };
    },
  });

  return { collection, store, deleted };
}

function fakeMessaging(codesByToken = {}) {
  const calls = [];
  return {
    calls,
    sendEachForMulticast: async (message) => {
      calls.push(message);
      const responses = message.tokens.map((t) => (codesByToken[t]
        ? { success: false, error: { code: codesByToken[t] } }
        : { success: true, messageId: `m-${t}` }));
      const failureCount = responses.filter((r) => !r.success).length;
      return { responses, successCount: responses.length - failureCount, failureCount };
    },
  };
}

const silentLogger = { info() {}, warn() {}, error() {} };

const baseEvent = {
  ownerUid: 'U1', type: 'WHEEZE', severity: 'high', source: 'MONITOR',
  pWheeze: 0.91, pNormal: 0.05, pCough: 0.04, conf: 91, seq: 7,
};

function world(overrides = {}) {
  return {
    'users/U1': { displayName: 'An', notifyEnabled: true },
    'users/U1/devices/D1': { name: 'Phòng ngủ', mac: 'AA:BB' },
    'devices/D1': { ownerUid: 'U1', name: 'ESP-01' },
    'users/U1/fcmTokens/tokA': { platform: 'android' },
    'users/U1/fcmTokens/tokB': { platform: 'android' },
    ...overrides,
  };
}

// 10:00 Vietnam time: outside the night quiet hours.
const DAYTIME = new Date('2026-11-30T03:00:00Z');

async function run(db, messaging, event = baseEvent, ids = { deviceId: 'D1', eventId: 'e7' }, now = DAYTIME) {
  return handleEventCreated({ db, messaging, logger: silentLogger, event, now, ...ids });
}

// ---------------------------------------------------------------- tests

describe('handleEventCreated', () => {
  let messaging;
  beforeEach(() => { messaging = fakeMessaging(); });

  it('sends to every token of a linked owner', async () => {
    const db = fakeDb(world());
    const res = await run(db, messaging);
    assert.deepEqual(res, { status: 'sent', sent: 2, failed: 0, removedTokens: 0 });
    assert.equal(messaging.calls.length, 1);
    const msg = messaging.calls[0];
    assert.deepEqual(msg.tokens, ['tokA', 'tokB']);
    assert.equal(msg.notification.title, '⚠️ Phát hiện tiếng khò khè');
    assert.equal(msg.notification.body, 'Phòng ngủ: khả năng khò khè 91% — mở app để xem chi tiết');
    assert.deepEqual(msg.data, { deviceId: 'D1', eventId: 'e7', type: 'WHEEZE' });
    assert.equal(msg.android.priority, 'high');
    assert.equal(msg.android.notification.channelId, 'asthma_alerts');
  });

  it('also sends for severity watch', async () => {
    const res = await run(fakeDb(world()), messaging, { ...baseEvent, type: 'SUSPECTED', severity: 'watch' });
    assert.equal(res.status, 'sent');
    assert.equal(messaging.calls[0].notification.title, 'Nghi ngờ khò khè');
  });

  it('skips severity info (and missing severity)', async () => {
    for (const severity of ['info', undefined]) {
      const res = await run(fakeDb(world()), messaging, { ...baseEvent, type: 'NORMAL', severity });
      assert.deepEqual(res, { status: 'skipped', reason: 'severity' });
    }
    assert.equal(messaging.calls.length, 0);
  });

  it('skips when the event has no ownerUid', async () => {
    const res = await run(fakeDb(world()), messaging, { ...baseEvent, ownerUid: '' });
    assert.deepEqual(res, { status: 'skipped', reason: 'no-owner' });
  });

  it('skips when the owner has not confirmed the device', async () => {
    const res = await run(fakeDb(world({ 'users/U1/devices/D1': undefined })), messaging);
    assert.deepEqual(res, { status: 'skipped', reason: 'not-linked' });
    assert.equal(messaging.calls.length, 0);
  });

  it('skips when notifyEnabled is false', async () => {
    const res = await run(fakeDb(world({ 'users/U1': { displayName: 'An', notifyEnabled: false } })), messaging);
    assert.deepEqual(res, { status: 'skipped', reason: 'notify-disabled' });
  });

  it('sends when notifyEnabled is missing or the profile does not exist', async () => {
    let res = await run(fakeDb(world({ 'users/U1': { displayName: 'An' } })), messaging);
    assert.equal(res.status, 'sent');
    res = await run(fakeDb(world({ 'users/U1': undefined })), messaging);
    assert.equal(res.status, 'sent');
  });

  it('skips when the owner has no tokens', async () => {
    const db = fakeDb(world({ 'users/U1/fcmTokens/tokA': undefined, 'users/U1/fcmTokens/tokB': undefined }));
    assert.deepEqual(await run(db, messaging), { status: 'skipped', reason: 'no-tokens' });
  });

  it('falls back to devices/{id}.name, then "Thiết bị"', async () => {
    await run(fakeDb(world({ 'users/U1/devices/D1': { mac: 'AA' } })), messaging);
    assert.match(messaging.calls[0].notification.body, /^ESP-01: /);

    await run(fakeDb(world({ 'users/U1/devices/D1': { name: '  ' }, 'devices/D1': { ownerUid: 'U1' } })), messaging);
    assert.match(messaging.calls[1].notification.body, /^Thiết bị: /);

    await run(fakeDb(world({ 'users/U1/devices/D1': {}, 'devices/D1': undefined })), messaging);
    assert.match(messaging.calls[2].notification.body, /^Thiết bị: /);
  });

  it('prefixes [TEST] for test events', async () => {
    await run(fakeDb(world()), messaging, { ...baseEvent, test: true });
    assert.equal(messaging.calls[0].notification.title, '[TEST] ⚠️ Phát hiện tiếng khò khè');
  });

  it('deletes tokens that are unregistered / invalid, keeps the others', async () => {
    const db = fakeDb(world({
      'users/U1/fcmTokens/tokC': {},
      'users/U1/fcmTokens/tokD': {},
    }));
    messaging = fakeMessaging({
      tokA: 'messaging/registration-token-not-registered',
      tokC: 'messaging/invalid-argument',
      tokD: 'messaging/internal-error',
    });
    const res = await run(db, messaging);
    assert.deepEqual(res, { status: 'sent', sent: 1, failed: 3, removedTokens: 2 });
    assert.deepEqual(db.deleted.sort(), ['users/U1/fcmTokens/tokA', 'users/U1/fcmTokens/tokC']);
    assert.ok(db.store.has('users/U1/fcmTokens/tokB'));
    assert.ok(db.store.has('users/U1/fcmTokens/tokD'));
  });

  it('reports failed (and keeps tokens) when every send fails with a transient error', async () => {
    const db = fakeDb(world());
    messaging = fakeMessaging({ tokA: 'messaging/internal-error', tokB: 'messaging/mismatched-credential' });
    const res = await run(db, messaging);
    assert.deepEqual(res, { status: 'failed', sent: 0, failed: 2, removedTokens: 0 });
    assert.deepEqual(db.deleted, []);
  });

  it('batches more than 500 tokens', async () => {
    const extra = {};
    for (let i = 0; i < 1200; i++) extra[`users/U1/fcmTokens/t${i}`] = {};
    const db = fakeDb(world({ 'users/U1/fcmTokens/tokA': undefined, 'users/U1/fcmTokens/tokB': undefined, ...extra }));
    const res = await run(db, messaging);
    assert.deepEqual(messaging.calls.map((m) => m.tokens.length), [500, 500, 200]);
    assert.equal(res.sent, 1200);
  });

  it('pushes periodic ENV_REPORT in the daytime, keeps it silent at night', async () => {
    const report = { ownerUid: 'U1', type: 'ENV_REPORT', severity: 'info', source: 'ENV', env: { t: 27, rh: 60 } };
    const day = await run(fakeDb(world()), messaging, report, { deviceId: 'D1', eventId: 'v1' });
    assert.equal(day.status, 'sent');
    assert.equal(messaging.calls[0].android.notification.channelId, 'env_reports');
    const night = await run(fakeDb(world()), messaging, report, { deviceId: 'D1', eventId: 'v2' },
      new Date('2026-11-30T16:30:00Z')); // 23:30 VN
    assert.deepEqual(night, { status: 'skipped', reason: 'quiet-hours' });
    assert.equal(messaging.calls.length, 1);
  });

  it('pushes ENV_ALERT and BATTERY_LOW day and night', async () => {
    const night = new Date('2026-11-30T19:00:00Z'); // 02:00 VN
    const alert = { ownerUid: 'U1', type: 'ENV_ALERT', severity: 'high', source: 'ENV', reasons: 'PM25_HIGH' };
    assert.equal((await run(fakeDb(world()), messaging, alert, { deviceId: 'D1', eventId: 'v3' }, night)).status, 'sent');
    const low = { ownerUid: 'U1', type: 'BATTERY_LOW', severity: 'watch', source: 'ENV', battery: { v: 3.4, pct: 8 } };
    assert.equal((await run(fakeDb(world()), messaging, low, { deviceId: 'D1', eventId: 'v4' }, night)).status, 'sent');
    assert.equal(messaging.calls[0].notification.title, '⚠️ Môi trường nguy cơ cao cho người hen');
    assert.equal(messaging.calls[1].notification.title, '🔋 Pin thiết bị sắp hết');
  });

  it('respects notifyEnabled=false for environment reports too', async () => {
    const report = { ownerUid: 'U1', type: 'ENV_REPORT', severity: 'info', source: 'ENV' };
    const res = await run(fakeDb(world({ 'users/U1': { displayName: 'An', notifyEnabled: false } })), messaging, report);
    assert.deepEqual(res, { status: 'skipped', reason: 'notify-disabled' });
  });
});
