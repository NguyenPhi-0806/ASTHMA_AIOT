'use strict';

// Unit tests for the pure message builder / token helpers.
// Run: npm run test:unit   (no emulator, no network)

const { describe, it } = require('node:test');
const assert = require('node:assert/strict');

const {
  ANDROID_CHANNEL_ID,
  DEFAULT_DEVICE_NAME,
  FALLBACK_TITLE,
  REPORT_CHANNEL_ID,
  shouldNotify,
  isQuietHour,
  describeReasons,
  formatEnv,
  formatPercent,
  resolveDeviceName,
  buildAlertMessage,
  collectTokens,
  tokensToDelete,
  chunk,
} = require('../../functions/src/alert');

const wheeze = { ownerUid: 'U1', type: 'WHEEZE', severity: 'high', source: 'CHECK', pWheeze: 0.873 };

describe('shouldNotify', () => {
  it('notifies only for high and watch', () => {
    assert.equal(shouldNotify({ severity: 'high' }), true);
    assert.equal(shouldNotify({ severity: 'watch' }), true);
    assert.equal(shouldNotify({ severity: 'info' }), false);
    assert.equal(shouldNotify({}), false);
    assert.equal(shouldNotify(null), false);
    assert.equal(shouldNotify(undefined), false);
  });
});

describe('formatPercent', () => {
  it('rounds and clamps', () => {
    assert.equal(formatPercent(0.873), 87);
    assert.equal(formatPercent(0.875), 88);
    assert.equal(formatPercent(0), 0);
    assert.equal(formatPercent(1), 100);
    assert.equal(formatPercent(1.4), 100);
    assert.equal(formatPercent(-0.2), 0);
  });
  it('returns null for non-numbers', () => {
    assert.equal(formatPercent(undefined), null);
    assert.equal(formatPercent(null), null);
    assert.equal(formatPercent('0.5'), null);
    assert.equal(formatPercent(NaN), null);
  });
});

describe('resolveDeviceName', () => {
  it('takes the first non-empty name', () => {
    assert.equal(resolveDeviceName('Phòng ngủ', 'ESP-1'), 'Phòng ngủ');
    assert.equal(resolveDeviceName('', '  ', 'ESP-1'), 'ESP-1');
    assert.equal(resolveDeviceName(undefined, null, '  Máy con  '), 'Máy con');
  });
  it('falls back to "Thiết bị"', () => {
    assert.equal(resolveDeviceName(), DEFAULT_DEVICE_NAME);
    assert.equal(resolveDeviceName(undefined, '', 42), 'Thiết bị');
  });
});

describe('buildAlertMessage', () => {
  it('builds the WHEEZE notification', () => {
    const msg = buildAlertMessage({
      event: wheeze, deviceId: 'D1', eventId: 'e17', deviceName: 'Phòng ngủ', tokens: ['t1', 't2'],
    });
    assert.deepEqual(msg, {
      tokens: ['t1', 't2'],
      notification: {
        title: '⚠️ Phát hiện tiếng khò khè',
        body: 'Phòng ngủ: khả năng khò khè 87% — mở app để xem chi tiết',
      },
      data: { deviceId: 'D1', eventId: 'e17', type: 'WHEEZE' },
      android: { priority: 'high', notification: { channelId: ANDROID_CHANNEL_ID } },
    });
    assert.equal(ANDROID_CHANNEL_ID, 'asthma_alerts');
  });

  it('builds the SUSPECTED notification', () => {
    const msg = buildAlertMessage({
      event: { ...wheeze, type: 'SUSPECTED', severity: 'watch', pWheeze: 0.52 },
      deviceId: 'D1', eventId: 'e18', deviceName: 'ESP-Bé Na', tokens: ['t1'],
    });
    assert.equal(msg.notification.title, 'Nghi ngờ khò khè');
    assert.equal(msg.notification.body, 'ESP-Bé Na: khả năng khò khè 52% — mở app để xem chi tiết');
    assert.equal(msg.data.type, 'SUSPECTED');
  });

  it('prefixes [TEST] when event.test is true', () => {
    const msg = buildAlertMessage({
      event: { ...wheeze, test: true }, deviceId: 'D1', eventId: 'e1', deviceName: 'X', tokens: ['t'],
    });
    assert.equal(msg.notification.title, '[TEST] ⚠️ Phát hiện tiếng khò khè');
  });

  it('does not prefix when test is false or missing', () => {
    for (const test of [false, undefined, 'true', 1]) {
      const msg = buildAlertMessage({
        event: { ...wheeze, test }, deviceId: 'D1', eventId: 'e1', deviceName: 'X', tokens: ['t'],
      });
      assert.equal(msg.notification.title, '⚠️ Phát hiện tiếng khò khè');
    }
  });

  it('uses "Thiết bị" when no device name is given', () => {
    const msg = buildAlertMessage({
      event: wheeze, deviceId: 'D1', eventId: 'e1', deviceName: '', tokens: ['t'],
    });
    assert.match(msg.notification.body, /^Thiết bị: khả năng khò khè 87%/);
  });

  it('falls back gracefully for other types / missing pWheeze', () => {
    const msg = buildAlertMessage({
      event: { ownerUid: 'U1', type: 'MONITOR_SUMMARY', severity: 'watch' },
      deviceId: 'D1', eventId: 'e9', deviceName: 'X', tokens: ['t'],
    });
    assert.equal(msg.notification.title, FALLBACK_TITLE);
    assert.equal(msg.notification.body, 'X: có sự kiện cần chú ý — mở app để xem chi tiết');
  });

  it('keeps every data value a string', () => {
    const msg = buildAlertMessage({
      event: { severity: 'high' }, deviceId: 123, eventId: 456, deviceName: 'X', tokens: ['t'],
    });
    for (const v of Object.values(msg.data)) assert.equal(typeof v, 'string');
    assert.deepEqual(msg.data, { deviceId: '123', eventId: '456', type: '' });
  });

  it('does not share the tokens array with the caller', () => {
    const tokens = ['a'];
    const msg = buildAlertMessage({ event: wheeze, deviceId: 'D', eventId: 'e', deviceName: 'X', tokens });
    msg.tokens.push('b');
    assert.deepEqual(tokens, ['a']);
  });
});

describe('collectTokens', () => {
  it('uses doc ids, prefers a token field, de-duplicates, skips blanks', () => {
    const { tokens, docIdsByToken } = collectTokens([
      { id: 'tokA', data: {} },
      { id: 'tokB', data: { platform: 'android' } },
      { id: 'hash1', data: { token: 'tokC' } },
      { id: 'tokA', data: {} },
      { id: 'hash2', data: { token: 'tokA' } },
      { id: '   ', data: {} },
      null,
    ]);
    assert.deepEqual(tokens, ['tokA', 'tokB', 'tokC']);
    assert.deepEqual(docIdsByToken.get('tokA'), ['tokA', 'tokA', 'hash2']);
    assert.deepEqual(docIdsByToken.get('tokC'), ['hash1']);
  });
  it('handles empty input', () => {
    assert.deepEqual(collectTokens([]).tokens, []);
    assert.deepEqual(collectTokens(undefined).tokens, []);
  });
});

describe('tokensToDelete', () => {
  const err = (code) => ({ success: false, error: { code } });
  it('returns only tokens failing with unregistered / invalid errors', () => {
    const tokens = ['ok', 'gone', 'bad', 'quota', 'invalid'];
    const responses = [
      { success: true, messageId: 'm1' },
      err('messaging/registration-token-not-registered'),
      err('messaging/invalid-argument'),
      err('messaging/quota-exceeded'),
      err('messaging/invalid-registration-token'),
    ];
    assert.deepEqual(tokensToDelete(tokens, responses), ['gone', 'bad', 'invalid']);
  });
  it('reads errorInfo.code too and tolerates missing data', () => {
    assert.deepEqual(
      tokensToDelete(['a', 'b'], [{ success: false, error: { errorInfo: { code: 'messaging/invalid-argument' } } }, { success: false }]),
      ['a'],
    );
    assert.deepEqual(tokensToDelete(['a'], undefined), []);
  });
});

describe('chunk', () => {
  it('splits into fixed-size batches', () => {
    assert.deepEqual(chunk([1, 2, 3, 4, 5], 2), [[1, 2], [3, 4], [5]]);
    assert.deepEqual(chunk([], 500), []);
    assert.throws(() => chunk([1], 0), RangeError);
  });
});

// ------------------------------------------------- room environment / battery events

const envAlert = {
  ownerUid: 'U1', type: 'ENV_ALERT', severity: 'high', source: 'ENV',
  reasons: 'PM25_HIGH,HUMID_HIGH', env: { t: 31.24, rh: 88.4, p: 1004.2, pm25: 61.5 },
  battery: { v: 3.71, pct: 42 },
};

describe('environment events', () => {
  it('notifies for ENV_ALERT / BATTERY_LOW by severity and always for ENV_REPORT', () => {
    assert.equal(shouldNotify(envAlert), true);
    assert.equal(shouldNotify({ type: 'BATTERY_LOW', severity: 'watch' }), true);
    assert.equal(shouldNotify({ type: 'ENV_REPORT', severity: 'info' }), true);
    assert.equal(shouldNotify({ type: 'NORMAL', severity: 'info' }), false);
  });

  it('describes reason codes in Vietnamese, ignoring unknown codes', () => {
    assert.equal(describeReasons('PM25_HIGH,HUMID_HIGH'), 'Bụi mịn PM2.5 cao, độ ẩm cao');
    assert.equal(describeReasons('PRESSURE_DROP'), 'Áp suất giảm nhanh, thời tiết chuyển xấu');
    assert.equal(describeReasons('FOO,TEMP_LOW'), 'Phòng lạnh');
    assert.equal(describeReasons(''), '');
    assert.equal(describeReasons(undefined), '');
  });

  it('formats env + battery, skipping missing values', () => {
    assert.equal(formatEnv(envAlert.env, envAlert.battery), '31.2°C · ẩm 88% · PM2.5 ~62 µg/m³ · pin 42%');
    assert.equal(formatEnv({ pm25: 8 }), 'PM2.5 ~8 µg/m³');
    assert.equal(formatEnv(undefined, undefined), '');
  });

  it('builds ENV_ALERT high / watch notifications on the alert channel', () => {
    const msg = buildAlertMessage({ event: envAlert, deviceId: 'D1', eventId: 'v1', deviceName: 'Phòng ngủ', tokens: ['t'] });
    assert.equal(msg.notification.title, '⚠️ Môi trường nguy cơ cao cho người hen');
    assert.equal(msg.notification.body,
      'Phòng ngủ: Bụi mịn PM2.5 cao, độ ẩm cao (31.2°C · ẩm 88% · PM2.5 ~62 µg/m³ · pin 42%) — mở app để xem lời khuyên');
    assert.equal(msg.android.priority, 'high');
    assert.equal(msg.android.notification.channelId, ANDROID_CHANNEL_ID);
    assert.deepEqual(msg.data, { deviceId: 'D1', eventId: 'v1', type: 'ENV_ALERT' });
    const watch = buildAlertMessage({ event: { ...envAlert, severity: 'watch', reasons: 'X' }, deviceId: 'D1', eventId: 'v2', tokens: ['t'] });
    assert.equal(watch.notification.title, '🌫️ Môi trường trong phòng cần chú ý');
    assert.match(watch.notification.body, /^Thiết bị: Môi trường bất lợi \(/);
  });

  it('builds the periodic report on the quieter report channel', () => {
    const ok = buildAlertMessage({
      event: { type: 'ENV_REPORT', severity: 'info', env: { t: 27, rh: 60, pm25: 12 }, battery: { pct: 78 } },
      deviceId: 'D1', eventId: 'v3', deviceName: 'Phòng ngủ', tokens: ['t'],
    });
    assert.equal(ok.notification.title, '🌤️ Báo cáo môi trường trong phòng');
    assert.equal(ok.notification.body, 'Phòng ngủ: 27.0°C · ẩm 60% · PM2.5 ~12 µg/m³ · pin 78% — môi trường ổn định');
    assert.equal(ok.android.priority, 'normal');
    assert.equal(ok.android.notification.channelId, REPORT_CHANNEL_ID);
    const warn = buildAlertMessage({
      event: { type: 'ENV_REPORT', severity: 'info', reasons: 'HUMID_HIGH' }, deviceId: 'D1', eventId: 'v4', tokens: ['t'],
    });
    assert.equal(warn.notification.body, 'Thiết bị: chưa có số đo — lưu ý độ ẩm cao');
  });

  it('builds the low-battery notification', () => {
    const msg = buildAlertMessage({
      event: { type: 'BATTERY_LOW', severity: 'watch', battery: { v: 3.418, pct: 9 } },
      deviceId: 'D1', eventId: 'v5', deviceName: 'Phòng ngủ', tokens: ['t'],
    });
    assert.equal(msg.notification.title, '🔋 Pin thiết bị sắp hết');
    assert.equal(msg.notification.body, 'Phòng ngủ: pin còn 9% (3.42 V) — hãy sạc thiết bị');
    const bare = buildAlertMessage({ event: { type: 'BATTERY_LOW', severity: 'watch' }, deviceId: 'D1', eventId: 'v6', tokens: ['t'] });
    assert.equal(bare.notification.body, 'Thiết bị: pin yếu — hãy sạc thiết bị');
  });

  it('quiet hours are 22:00-06:00 Vietnam time (UTC+7)', () => {
    assert.equal(isQuietHour(new Date('2026-11-30T14:59:00Z')), false); // 21:59 VN
    assert.equal(isQuietHour(new Date('2026-11-30T15:00:00Z')), true);  // 22:00 VN
    assert.equal(isQuietHour(new Date('2026-11-30T22:59:00Z')), true);  // 05:59 VN
    assert.equal(isQuietHour(new Date('2026-11-30T23:00:00Z')), false); // 06:00 VN
    assert.equal(isQuietHour('not a date'), false);
  });
});
