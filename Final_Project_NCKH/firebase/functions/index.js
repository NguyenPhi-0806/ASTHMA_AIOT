'use strict';

/**
 * Asthma AIoT — Cloud Functions (2nd gen).
 *
 * notifyOnDeviceEvent: when an ESP32-S3 appends devices/{deviceId}/events/{eventId}
 * with severity 'high' or 'watch' (wheeze, room-environment alert, low battery) or a
 * periodic ENV_REPORT (not pushed 22:00-06:00 Vietnam time), push an FCM notification to
 * every phone of the owner (users/{owner}/fcmTokens), provided the owner has confirmed
 * the device (users/{owner}/devices/{deviceId} exists) and has not turned notifications off.
 */

const { setGlobalOptions } = require('firebase-functions/v2');
const { onDocumentCreated } = require('firebase-functions/v2/firestore');
const logger = require('firebase-functions/logger');
const { initializeApp } = require('firebase-admin/app');
const { getFirestore } = require('firebase-admin/firestore');
const { getMessaging } = require('firebase-admin/messaging');

const { handleEventCreated } = require('./src/handler');

// Should match the Firestore database location (see README).
const REGION = 'asia-southeast1';

setGlobalOptions({ region: REGION, maxInstances: 10 });
initializeApp();

exports.notifyOnDeviceEvent = onDocumentCreated(
  {
    document: 'devices/{deviceId}/events/{eventId}',
    region: REGION,
    retry: false,
  },
  async (cloudEvent) => {
    const snap = cloudEvent.data;
    if (!snap) return;
    const { deviceId, eventId } = cloudEvent.params;

    const result = await handleEventCreated({
      db: getFirestore(),
      messaging: getMessaging(),
      logger,
      deviceId,
      eventId,
      event: snap.data(),
    });
    logger.info('notifyOnDeviceEvent', { deviceId, eventId, ...result });
  },
);
