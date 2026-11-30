'use strict';

const {
  MAX_TOKENS_PER_MULTICAST,
  REPORT_TYPE,
  isQuietHour,
  shouldNotify,
  resolveDeviceName,
  buildAlertMessage,
  collectTokens,
  tokensToDelete,
  chunk,
} = require('./alert');

function nonEmptyString(v) {
  return typeof v === 'string' && v.trim() !== '';
}

/**
 * Handle one newly created devices/{deviceId}/events/{eventId} document.
 * Firestore (`db`) and Messaging (`messaging`) are injected so this can be
 * unit-tested with fakes; index.js passes the real firebase-admin instances.
 *
 * `now` (injectable for tests) decides the night quiet hours for ENV_REPORT.
 *
 * @returns {Promise<{status: 'skipped'|'sent'|'failed', reason?: string, sent?: number, failed?: number, removedTokens?: number}>}
 */
async function handleEventCreated({
  db, messaging, logger = console, deviceId, eventId, event, now = new Date(),
}) {
  if (!shouldNotify(event)) return { status: 'skipped', reason: 'severity' };
  // Periodic reports are kept in the app history but not pushed at night (22:00-06:00 VN).
  if (event.type === REPORT_TYPE && isQuietHour(now)) return { status: 'skipped', reason: 'quiet-hours' };

  const owner = event.ownerUid;
  if (!nonEmptyString(owner)) return { status: 'skipped', reason: 'no-owner' };

  const userRef = db.collection('users').doc(owner);
  const linkRef = userRef.collection('devices').doc(deviceId);
  const [linkSnap, userSnap] = await Promise.all([linkRef.get(), userRef.get()]);

  // The owner must have confirmed the device in the app (users/{owner}/devices/{deviceId}).
  if (!linkSnap.exists) return { status: 'skipped', reason: 'not-linked' };
  if (userSnap.exists && userSnap.get('notifyEnabled') === false) {
    return { status: 'skipped', reason: 'notify-disabled' };
  }

  let deviceName = linkSnap.get('name');
  if (!nonEmptyString(deviceName)) {
    const deviceSnap = await db.collection('devices').doc(deviceId).get();
    deviceName = deviceSnap.exists ? deviceSnap.get('name') : undefined;
  }
  deviceName = resolveDeviceName(deviceName);

  const tokenSnap = await userRef.collection('fcmTokens').get();
  const { tokens, docIdsByToken } = collectTokens(
    tokenSnap.docs.map((d) => ({ id: d.id, data: d.data() })),
  );
  if (tokens.length === 0) return { status: 'skipped', reason: 'no-tokens' };

  let sent = 0;
  let failed = 0;
  const stale = [];
  for (const batch of chunk(tokens, MAX_TOKENS_PER_MULTICAST)) {
    const message = buildAlertMessage({ event, deviceId, eventId, deviceName, tokens: batch });
    const res = await messaging.sendEachForMulticast(message);
    sent += res.successCount;
    failed += res.failureCount;
    stale.push(...tokensToDelete(batch, res.responses));
    if (res.failureCount > 0) {
      res.responses.forEach((r, i) => {
        if (!r.success) {
          logger.warn('FCM send failed', {
            owner, deviceId, eventId,
            tokenSuffix: String(batch[i]).slice(-8),
            code: r.error && r.error.code,
          });
        }
      });
    }
  }

  const staleDocIds = stale.flatMap((t) => docIdsByToken.get(t) || []);
  await Promise.all(staleDocIds.map((id) => userRef.collection('fcmTokens').doc(id).delete()));

  return { status: sent > 0 ? 'sent' : 'failed', sent, failed, removedTokens: staleDocIds.length };
}

module.exports = { handleEventCreated };
