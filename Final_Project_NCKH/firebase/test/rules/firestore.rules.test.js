'use strict';

// Firestore security-rules tests. Needs the Firestore emulator:
//   npm run test:rules
// (= firebase emulators:exec --only firestore --project demo-asthma-aiot "node --test test/rules/*.test.js")

const { describe, it, before, after, beforeEach } = require('node:test');
const fs = require('node:fs');
const path = require('node:path');
const {
  initializeTestEnvironment,
  assertSucceeds,
  assertFails,
} = require('@firebase/rules-unit-testing');
const {
  doc, getDoc, setDoc, updateDoc, deleteDoc, getDocs,
  collection, collectionGroup, query, where, orderBy,
  serverTimestamp, Timestamp, setLogLevel,
} = require('firebase/firestore');

// Denied writes are expected in these tests; hide the SDK's warning for each one.
setLogLevel('error');

const PROJECT_ID = 'demo-asthma-aiot';
// RULES_FILE lets you run the suite against a modified copy of the rules.
const RULES = fs.readFileSync(
  process.env.RULES_FILE || path.join(__dirname, '..', '..', 'firestore.rules'), 'utf8');

// Actors
const U = 'userU';        // owner (email/password)
const S = 'userS';        // stranger (email/password)
const D = 'deviceD';      // ESP32-S3 owned by U (anonymous)
const E = 'deviceE';      // another ESP32-S3, owned by S (anonymous)

let env;

const asUser = (uid) => env.authenticatedContext(uid, {
  email: `${uid}@example.com`,
  firebase: { sign_in_provider: 'password' },
}).firestore();
const asDevice = (uid) => env.authenticatedContext(uid, {
  firebase: { sign_in_provider: 'anonymous' },
}).firestore();
const asGuest = () => env.unauthenticatedContext().firestore();

// Seed data bypassing rules.
async function seed(docs) {
  await env.withSecurityRulesDisabled(async (ctx) => {
    const db = ctx.firestore();
    for (const [p, data] of Object.entries(docs)) await setDoc(doc(db, p), data);
  });
}

const profile = (extra = {}) => ({
  displayName: 'Nguyễn Văn A',
  email: 'a@example.com',
  phone: null,
  birthYear: 1990,
  emergencyContact: null,
  notifyEnabled: true,
  createdAt: serverTimestamp(),
  ...extra,
});

const deviceDoc = (ownerUid, extra = {}) => ({
  ownerUid,
  mac: 'AA:BB:CC:DD:EE:FF',
  name: 'ESP-01',
  fw: '1.0.0',
  modelId: 'v8_wheeze',
  mode: 'IDLE',
  lastSeen: serverTimestamp(),
  rssi: -61,
  ...extra,
});

const wheezeEvent = (ownerUid, extra = {}) => ({
  ownerUid,
  type: 'WHEEZE',
  severity: 'high',
  source: 'CHECK',
  pWheeze: 0.91,
  pNormal: 0.05,
  pCough: 0.04,
  conf: 91,
  hr: 96,
  spo2: 95,
  seq: 1,
  createdAt: Timestamp.now(),
  ...extra,
});

const summaryEvent = (ownerUid, extra = {}) => ({
  ownerUid,
  type: 'MONITOR_SUMMARY',
  severity: 'info',
  source: 'MONITOR',
  seq: 2,
  createdAt: Timestamp.now(),
  durationSec: 3600,
  nNormal: 50, nCough: 3, nSuspected: 1, nWheeze: 0, nBad: 2,
  ...extra,
});

before(async () => {
  env = await initializeTestEnvironment({
    projectId: PROJECT_ID,
    firestore: { rules: RULES }, // host/port come from FIRESTORE_EMULATOR_HOST (set by emulators:exec)
  });
});

after(async () => {
  if (env) await env.cleanup();
});

beforeEach(async () => {
  await env.clearFirestore();
});

// ===================================================================== users

describe('users/{uid}', () => {
  it('owner can create, read and update own profile', async () => {
    const db = asUser(U);
    await assertSucceeds(setDoc(doc(db, `users/${U}`), profile()));
    await assertSucceeds(getDoc(doc(db, `users/${U}`)));
    await assertSucceeds(updateDoc(doc(db, `users/${U}`), { notifyEnabled: false, phone: '0901234567' }));
  });

  it('owner can create a minimal profile (only displayName)', async () => {
    await assertSucceeds(setDoc(doc(asUser(U), `users/${U}`), { displayName: 'A' }));
  });

  it('stranger cannot read or write someone else\'s profile', async () => {
    await seed({ [`users/${U}`]: { displayName: 'A' } });
    const db = asUser(S);
    await assertFails(getDoc(doc(db, `users/${U}`)));
    await assertFails(setDoc(doc(db, `users/${U}`), profile()));
    await assertFails(updateDoc(doc(db, `users/${U}`), { notifyEnabled: false }));
  });

  it('unauthenticated cannot read profiles', async () => {
    await seed({ [`users/${U}`]: { displayName: 'A' } });
    await assertFails(getDoc(doc(asGuest(), `users/${U}`)));
  });

  it('owner cannot delete own profile', async () => {
    await seed({ [`users/${U}`]: { displayName: 'A' } });
    await assertFails(deleteDoc(doc(asUser(U), `users/${U}`)));
  });

  it('rejects invalid profiles', async () => {
    const ref = doc(asUser(U), `users/${U}`);
    const { displayName, ...noName } = profile();
    await assertFails(setDoc(ref, noName));                                  // displayName required
    await assertFails(setDoc(ref, profile({ displayName: '' })));
    await assertFails(setDoc(ref, profile({ displayName: 42 })));
    await assertFails(setDoc(ref, profile({ notifyEnabled: 'yes' })));
    await assertFails(setDoc(ref, profile({ createdAt: 'today' })));
    await assertFails(setDoc(ref, profile({ birthYear: '1990' })));
    await assertFails(setDoc(ref, profile({ isAdmin: true })));             // unknown field
  });

  it('emergencyContact may be a string, a map or null', async () => {
    const ref = doc(asUser(U), `users/${U}`);
    await assertSucceeds(setDoc(ref, profile({ emergencyContact: '0909 000 111' })));
    await assertSucceeds(setDoc(ref, profile({ emergencyContact: { name: 'Mẹ', phone: '0909' } })));
    await assertSucceeds(setDoc(ref, profile({ emergencyContact: null })));
  });
});

// =============================================================== fcmTokens

describe('users/{uid}/fcmTokens/{token}', () => {
  it('owner can write, read and delete own tokens', async () => {
    const db = asUser(U);
    const ref = doc(db, `users/${U}/fcmTokens/tok123`);
    await assertSucceeds(setDoc(ref, { platform: 'android', updatedAt: serverTimestamp() }));
    await assertSucceeds(getDoc(ref));
    await assertSucceeds(getDocs(collection(db, `users/${U}/fcmTokens`)));
    await assertSucceeds(deleteDoc(ref));
  });

  it('stranger and devices cannot touch someone else\'s tokens', async () => {
    await seed({ [`users/${U}/fcmTokens/tok123`]: { platform: 'android' } });
    for (const db of [asUser(S), asDevice(D), asGuest()]) {
      await assertFails(getDoc(doc(db, `users/${U}/fcmTokens/tok123`)));
      await assertFails(getDocs(collection(db, `users/${U}/fcmTokens`)));
      await assertFails(setDoc(doc(db, `users/${U}/fcmTokens/evil`), {}));
    }
  });
});

// ================================================================= devices

describe('devices/{deviceUid}', () => {
  it('anonymous device can create and update its own doc', async () => {
    const db = asDevice(D);
    await assertSucceeds(setDoc(doc(db, `devices/${D}`), deviceDoc(U)));
    await assertSucceeds(updateDoc(doc(db, `devices/${D}`), {
      mode: 'MONITOR', rssi: -70, lastSeen: serverTimestamp(),
      lastEvent: { type: 'WHEEZE', at: serverTimestamp(), pWheeze: 0.9 },
    }));
    await assertSucceeds(getDoc(doc(db, `devices/${D}`)));
  });

  it('device can create a minimal doc (only ownerUid) and re-pair to a new owner', async () => {
    const db = asDevice(D);
    await assertSucceeds(setDoc(doc(db, `devices/${D}`), { ownerUid: U }));
    await assertSucceeds(updateDoc(doc(db, `devices/${D}`), { ownerUid: S }));
  });

  it('anonymous device cannot write another device\'s doc', async () => {
    await seed({ [`devices/${E}`]: deviceDoc(S) });
    const db = asDevice(D);
    await assertFails(setDoc(doc(db, `devices/${E}`), deviceDoc(U)));
    await assertFails(updateDoc(doc(db, `devices/${E}`), { ownerUid: U }));
    await assertFails(setDoc(doc(db, 'devices/brandNewDevice'), deviceDoc(U)));
  });

  it('a normal email user cannot write devices/* (even with a matching uid)', async () => {
    await assertFails(setDoc(doc(asUser(U), `devices/${D}`), deviceDoc(U)));
    await assertFails(setDoc(doc(asUser(D), `devices/${D}`), deviceDoc(U))); // uid == deviceUid but not anonymous
    await seed({ [`devices/${D}`]: deviceDoc(U) });
    await assertFails(updateDoc(doc(asUser(U), `devices/${D}`), { name: 'hacked' }));
  });

  it('other sign-in providers (custom token) cannot act as a device', async () => {
    const custom = env.authenticatedContext(D, { firebase: { sign_in_provider: 'custom' } }).firestore();
    await assertFails(setDoc(doc(custom, `devices/${D}`), deviceDoc(U)));
  });

  it('unauthenticated cannot read or write devices', async () => {
    await seed({ [`devices/${D}`]: deviceDoc(U) });
    await assertFails(getDoc(doc(asGuest(), `devices/${D}`)));
    await assertFails(setDoc(doc(asGuest(), `devices/${D}`), deviceDoc(U)));
  });

  it('owner can read, stranger cannot', async () => {
    await seed({ [`devices/${D}`]: deviceDoc(U) });
    await assertSucceeds(getDoc(doc(asUser(U), `devices/${D}`)));
    await assertFails(getDoc(doc(asUser(S), `devices/${D}`)));
    await assertFails(getDoc(doc(asDevice(E), `devices/${D}`)));
  });

  it('owner can list own devices by ownerUid; stranger cannot list them', async () => {
    await seed({ [`devices/${D}`]: deviceDoc(U), [`devices/${E}`]: deviceDoc(S) });
    const mine = await assertSucceeds(getDocs(query(collection(asUser(U), 'devices'), where('ownerUid', '==', U))));
    if (mine.size !== 1 || mine.docs[0].id !== D) throw new Error(`expected [${D}], got ${mine.docs.map((d) => d.id)}`);
    await assertFails(getDocs(query(collection(asUser(S), 'devices'), where('ownerUid', '==', U))));
    await assertFails(getDocs(collection(asUser(U), 'devices')));        // unfiltered list
  });

  it('nobody can delete a device doc', async () => {
    await seed({ [`devices/${D}`]: deviceDoc(U) });
    await assertFails(deleteDoc(doc(asDevice(D), `devices/${D}`)));
    await assertFails(deleteDoc(doc(asUser(U), `devices/${D}`)));
  });

  it('rejects invalid device docs', async () => {
    const ref = doc(asDevice(D), `devices/${D}`);
    await assertFails(setDoc(ref, { name: 'no owner' }));                          // ownerUid required
    await assertFails(setDoc(ref, deviceDoc(U, { mode: 'TURBO' })));
    await assertFails(setDoc(ref, deviceDoc(U, { rssi: -61.5 })));                 // int
    await assertFails(setDoc(ref, deviceDoc(U, { lastSeen: '2026-01-01' })));
    await assertFails(setDoc(ref, deviceDoc(U, { lastEvent: { type: 'PANIC' } })));
    await assertFails(setDoc(ref, deviceDoc(U, { lastEvent: { type: 'WHEEZE', pWheeze: 2 } })));
    await assertFails(setDoc(ref, deviceDoc(U, { audio: 'base64...' })));          // unknown field
  });

  it('accepts every device mode', async () => {
    for (const mode of ['IDLE', 'CHECK', 'MONITOR', 'SLEEP']) {
      await assertSucceeds(setDoc(doc(asDevice(D), `devices/${D}`), deviceDoc(U, { mode })));
    }
  });
});

// ======================================================= users/{U}/devices

describe('users/{uid}/devices/{deviceUid} (link confirmation)', () => {
  const link = () => ({ name: 'Phòng ngủ', mac: 'AA:BB:CC:DD:EE:FF', linkedAt: serverTimestamp() });

  it('denied while devices/{D} does not exist yet', async () => {
    await assertFails(setDoc(doc(asUser(U), `users/${U}/devices/${D}`), link()));
  });

  it('denied when devices/{D}.ownerUid is someone else', async () => {
    await seed({ [`devices/${D}`]: deviceDoc(S) });
    await assertFails(setDoc(doc(asUser(U), `users/${U}/devices/${D}`), link()));
  });

  it('allowed when devices/{D}.ownerUid == U; owner can then read, update, delete', async () => {
    await seed({ [`devices/${D}`]: deviceDoc(U) });
    const db = asUser(U);
    const ref = doc(db, `users/${U}/devices/${D}`);
    await assertSucceeds(setDoc(ref, link()));
    await assertSucceeds(getDoc(ref));
    await assertSucceeds(getDocs(collection(db, `users/${U}/devices`)));
    await assertSucceeds(updateDoc(ref, { name: 'Phòng khách' }));
    await assertSucceeds(deleteDoc(ref));
  });

  it('a stranger cannot create a link under another user, even for their own device', async () => {
    await seed({ [`devices/${D}`]: deviceDoc(U) });
    await assertFails(setDoc(doc(asUser(S), `users/${U}/devices/${D}`), link()));
    await assertFails(setDoc(doc(asUser(S), `users/${S}/devices/${D}`), link())); // D belongs to U
  });

  it('stranger cannot read or delete someone else\'s links; devices cannot write links', async () => {
    await seed({ [`devices/${D}`]: deviceDoc(U), [`users/${U}/devices/${D}`]: { name: 'x' } });
    await assertFails(getDoc(doc(asUser(S), `users/${U}/devices/${D}`)));
    await assertFails(deleteDoc(doc(asUser(S), `users/${U}/devices/${D}`)));
    await assertFails(setDoc(doc(asDevice(D), `users/${U}/devices/${D}`), link()));
  });

  it('rejects unknown fields / wrong types', async () => {
    await seed({ [`devices/${D}`]: deviceDoc(U) });
    const ref = doc(asUser(U), `users/${U}/devices/${D}`);
    await assertFails(setDoc(ref, { ...link(), role: 'admin' }));
    await assertFails(setDoc(ref, { name: 123 }));
    await assertFails(setDoc(ref, { linkedAt: 'now' }));
  });
});

// ================================================================== events

describe('devices/{deviceUid}/events/{eventId}', () => {
  beforeEach(async () => {
    await seed({ [`devices/${D}`]: deviceDoc(U), [`devices/${E}`]: deviceDoc(S) });
  });

  it('device can append an event whose ownerUid matches devices/{D}.ownerUid', async () => {
    const db = asDevice(D);
    await assertSucceeds(setDoc(doc(db, `devices/${D}/events/e1`), wheezeEvent(U)));
    await assertSucceeds(setDoc(doc(db, `devices/${D}/events/e2`), summaryEvent(U)));
    await assertSucceeds(setDoc(doc(db, `devices/${D}/events/e3`), {
      ownerUid: U, type: 'BAD_AUDIO', severity: 'info', source: 'CHECK',
      seq: 3, createdAt: Timestamp.now(), badReason: 'CLIPPING', test: true,
    }));
    await assertSucceeds(setDoc(doc(db, `devices/${D}/events/e4`),
      wheezeEvent(U, { type: 'SUSPECTED', severity: 'watch', hr: null, spo2: null, seq: 4 })));
    await assertSucceeds(setDoc(doc(db, `devices/${D}/events/e5`),
      wheezeEvent(U, { seq: 5, fw: 'v15_qfriendly', createdAt: serverTimestamp() })));
  });

  it('accepts every event type', async () => {
    const db = asDevice(D);
    let seq = 10;
    for (const type of ['WHEEZE', 'SUSPECTED', 'NORMAL', 'COUGH', 'UNCERTAIN']) {
      await assertSucceeds(setDoc(doc(db, `devices/${D}/events/e${seq}`), wheezeEvent(U, { type, seq, severity: 'info' })));
      seq++;
    }
  });

  it('accepts environment / battery events (source ENV, no AI probabilities)', async () => {
    const db = asDevice(D);
    const base = { ownerUid: U, source: 'ENV', createdAt: Timestamp.now() };
    await assertSucceeds(setDoc(doc(db, `devices/${D}/events/v1`), {
      ...base, type: 'ENV_ALERT', severity: 'high', seq: 1, reasons: 'PM25_HIGH,HUMID_HIGH', dp3h: -3.5,
      env: { t: 31.2, rh: 88, p: 1004.2, pm25: 61.5 }, battery: { v: 3.71, pct: 42 },
    }));
    await assertSucceeds(setDoc(doc(db, `devices/${D}/events/v2`), {
      ...base, type: 'ENV_REPORT', severity: 'info', seq: 2, env: { pm25: 8 },
    }));
    await assertSucceeds(setDoc(doc(db, `devices/${D}/events/v3`), {
      ...base, type: 'BATTERY_LOW', severity: 'watch', seq: 3, battery: { v: 3.42, pct: 9 },
    }));
  });

  it('rejects malformed environment / battery events', async () => {
    const db = asDevice(D);
    const ref = doc(db, `devices/${D}/events/vbad`);
    const ok = { ownerUid: U, type: 'ENV_ALERT', severity: 'watch', source: 'ENV', seq: 1, createdAt: Timestamp.now() };
    await assertSucceeds(setDoc(doc(db, `devices/${D}/events/vok`), ok));
    await assertFails(setDoc(ref, { ...ok, source: 'MONITOR' }));                  // ENV types need source ENV
    await assertFails(setDoc(ref, wheezeEvent(U, { source: 'ENV' })));             // ...and only ENV types use it
    await assertFails(setDoc(ref, wheezeEvent(U, { reasons: 'PM25_HIGH' })));      // env-only fields on AI events
    await assertFails(setDoc(ref, { ...ok, reasons: 42 }));
    await assertFails(setDoc(ref, { ...ok, reasons: 'x'.repeat(201) }));
    await assertFails(setDoc(ref, { ...ok, dp3h: -150 }));
    await assertFails(setDoc(ref, { ...ok, env: { pm25: 1200 } }));
    await assertFails(setDoc(ref, { ...ok, battery: { v: 3.7, pct: 101 } }));
    await assertFails(setDoc(ref, { ...ok, battery: { v: 5.1, pct: 50 } }));
    await assertFails(setDoc(ref, { ...ok, battery: { v: 3.7, pct: 50, temp: 30 } }));
  });

  it('device cannot write an event with a different ownerUid', async () => {
    await assertFails(setDoc(doc(asDevice(D), `devices/${D}/events/e1`), wheezeEvent(S)));
  });

  it('device cannot write events under another device', async () => {
    await assertFails(setDoc(doc(asDevice(D), `devices/${E}/events/e1`), wheezeEvent(S)));
  });

  it('device without a devices/{D} doc cannot write events', async () => {
    const lone = asDevice('loneDevice');
    await assertFails(setDoc(doc(lone, 'devices/loneDevice/events/e1'), wheezeEvent(U)));
  });

  it('email users (owner included) cannot create events', async () => {
    await assertFails(setDoc(doc(asUser(U), `devices/${D}/events/e1`), wheezeEvent(U)));
    await assertFails(setDoc(doc(asUser(D), `devices/${D}/events/e1`), wheezeEvent(U)));
  });

  it('events cannot be updated or deleted (by device or owner)', async () => {
    await seed({ [`devices/${D}/events/e1`]: wheezeEvent(U) });
    for (const db of [asDevice(D), asUser(U)]) {
      await assertFails(updateDoc(doc(db, `devices/${D}/events/e1`), { severity: 'info' }));
      await assertFails(setDoc(doc(db, `devices/${D}/events/e1`), wheezeEvent(U, { seq: 99 })));
      await assertFails(deleteDoc(doc(db, `devices/${D}/events/e1`)));
    }
  });

  it('rejects invalid events', async () => {
    const db = asDevice(D);
    const ref = doc(db, `devices/${D}/events/bad`);
    await assertFails(setDoc(ref, wheezeEvent(U, { type: 'PANIC' })));
    await assertFails(setDoc(ref, wheezeEvent(U, { severity: 'critical' })));
    await assertFails(setDoc(ref, wheezeEvent(U, { source: 'APP' })));
    await assertFails(setDoc(ref, wheezeEvent(U, { pWheeze: 1.2 })));
    await assertFails(setDoc(ref, wheezeEvent(U, { pCough: -0.1 })));
    await assertFails(setDoc(ref, wheezeEvent(U, { conf: 101 })));
    await assertFails(setDoc(ref, wheezeEvent(U, { conf: 90.5 })));
    await assertFails(setDoc(ref, wheezeEvent(U, { seq: '1' })));
    await assertFails(setDoc(ref, wheezeEvent(U, { createdAt: 12345 })));
    await assertFails(setDoc(ref, wheezeEvent(U, { test: 'yes' })));
    await assertFails(setDoc(ref, wheezeEvent(U, { fw: 15 })));
    await assertFails(setDoc(ref, wheezeEvent(U, { audio: 'base64...' })));       // no audio, unknown field
    const { pWheeze, ...noProb } = wheezeEvent(U);
    await assertFails(setDoc(ref, noProb));                                       // probabilities required for WHEEZE
    const { durationSec, ...noDuration } = summaryEvent(U);
    await assertFails(setDoc(ref, noDuration));                                   // summary counters required
    await assertFails(setDoc(ref, summaryEvent(U, { nWheeze: -1 })));
    await assertFails(setDoc(ref, wheezeEvent(U, { nWheeze: 1 })));               // counters only on MONITOR_SUMMARY
  });

  it('owner can read an event document, stranger and other devices cannot', async () => {
    await seed({ [`devices/${D}/events/e1`]: wheezeEvent(U) });
    await assertSucceeds(getDoc(doc(asUser(U), `devices/${D}/events/e1`)));
    await assertFails(getDoc(doc(asUser(S), `devices/${D}/events/e1`)));
    await assertFails(getDoc(doc(asDevice(E), `devices/${D}/events/e1`)));
    await assertFails(getDoc(doc(asGuest(), `devices/${D}/events/e1`)));
  });

  it('collection-group query by ownerUid works for the owner only', async () => {
    await seed({
      [`devices/${D}/events/e1`]: wheezeEvent(U, { seq: 1, createdAt: Timestamp.fromMillis(1000) }),
      [`devices/${D}/events/e2`]: wheezeEvent(U, { seq: 2, createdAt: Timestamp.fromMillis(2000) }),
      [`devices/${E}/events/e1`]: wheezeEvent(S, { seq: 1 }),
    });

    const ownerQuery = (db, uid) => query(
      collectionGroup(db, 'events'), where('ownerUid', '==', uid), orderBy('createdAt', 'desc'));

    const res = await assertSucceeds(getDocs(ownerQuery(asUser(U), U)));
    const got = res.docs.map((d) => `${d.ref.parent.parent.id}/${d.id}`);
    if (JSON.stringify(got) !== JSON.stringify([`${D}/e2`, `${D}/e1`])) {
      throw new Error(`unexpected result ${JSON.stringify(got)}`);
    }

    await assertFails(getDocs(ownerQuery(asUser(S), U)));                   // stranger asks for U's events
    await assertFails(getDocs(collectionGroup(asUser(U), 'events')));       // no ownerUid filter
    await assertFails(getDocs(ownerQuery(asGuest(), U)));
    await assertSucceeds(getDocs(ownerQuery(asUser(S), S)));                // S sees only own
  });

  it('owner can list events of one device with an ownerUid filter', async () => {
    await seed({ [`devices/${D}/events/e1`]: wheezeEvent(U) });
    await assertSucceeds(getDocs(query(collection(asUser(U), `devices/${D}/events`), where('ownerUid', '==', U))));
    await assertFails(getDocs(query(collection(asUser(S), `devices/${D}/events`), where('ownerUid', '==', U))));
  });

  // The exact queries of mobile_app/lib/services/firestore_service.dart.
  it('app queries: per-device timeline and cross-device alerts', async () => {
    await seed({
      [`devices/${D}/events/e1`]: wheezeEvent(U, { seq: 1 }),
      [`devices/${D}/events/e2`]: wheezeEvent(U, { seq: 2, type: 'NORMAL', severity: 'info' }),
    });
    const timeline = (db, uid) => query(collection(db, `devices/${D}/events`),
      where('ownerUid', '==', uid), orderBy('createdAt', 'desc'));
    const alerts = (db, uid) => query(collectionGroup(db, 'events'),
      where('ownerUid', '==', uid), where('severity', 'in', ['high', 'watch']), orderBy('createdAt', 'desc'));

    const t = await assertSucceeds(getDocs(timeline(asUser(U), U)));
    const a = await assertSucceeds(getDocs(alerts(asUser(U), U)));
    if (t.size !== 2 || a.size !== 1) throw new Error(`timeline=${t.size} alerts=${a.size}`);
    await assertFails(getDocs(timeline(asUser(S), U)));
    await assertFails(getDocs(alerts(asUser(S), U)));
  });
});

// ======================================== firmware REST commits (fb_payload.h)
//
// The ESP32-S3 talks to Firestore over REST with documents:commit. These tests
// send JSON shaped exactly like fb_build_device_commit / fb_build_event_commit
// (typed values, updateMask, server-time transforms, exists=false precondition).

describe('firmware REST commits', () => {
  const HOST = process.env.FIRESTORE_EMULATOR_HOST || '127.0.0.1:8080';
  const docName = (p) => `projects/${PROJECT_ID}/databases/(default)/documents/${p}`;

  // Unsigned JWT accepted by the emulator (what Firebase Auth would issue).
  function mockIdToken(uid, provider) {
    const now = Math.floor(Date.now() / 1000);
    const b64 = (o) => Buffer.from(JSON.stringify(o)).toString('base64url');
    return [
      b64({ alg: 'none', type: 'JWT' }),
      b64({
        iss: `https://securetoken.google.com/${PROJECT_ID}`, aud: PROJECT_ID,
        iat: now, exp: now + 3600, auth_time: now, sub: uid, user_id: uid,
        firebase: { sign_in_provider: provider, identities: {} },
      }),
      '',
    ].join('.');
  }

  async function commit(uid, provider, body) {
    const res = await fetch(`http://${HOST}/v1/projects/${PROJECT_ID}/databases/(default)/documents:commit`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${mockIdToken(uid, provider)}` },
      body: JSON.stringify(body),
    });
    return { status: res.status, text: await res.text() };
  }
  const asAnon = (uid, body) => commit(uid, 'anonymous', body);

  const str = (v) => ({ stringValue: v });
  const int = (v) => ({ integerValue: String(v) });
  const dbl = (v) => ({ doubleValue: v });

  // = fb_build_device_commit(): upsert with updateMask + lastSeen = REQUEST_TIME
  //   env (BME280): fields env {t, rh, p}, mask env.t/env.rh/env.p, transform env.at.
  const envMap = (e) => ({ mapValue: { fields: Object.fromEntries(Object.entries(e).map(([k, v]) => [k, dbl(v)])) } });
  function deviceCommit(deviceUid, { ownerUid, name, mode = 'IDLE', rssi = -60, env, battery } = {}) {
    const fields = {};
    if (ownerUid) fields.ownerUid = str(ownerUid);
    if (name) fields.name = str(name);
    Object.assign(fields, { mac: str('A0B1C2D3E4F5'), fw: str('v15_qfriendly'), modelId: str('v8_wheeze'), mode: str(mode) });
    if (rssi) fields.rssi = int(rssi);
    const mask = Object.keys(fields);
    const transforms = [{ fieldPath: 'lastSeen', setToServerValue: 'REQUEST_TIME' }];
    if (env) {
      fields.env = envMap(env);
      mask.push(...Object.keys(env).map((k) => `env.${k}`));
      transforms.push({ fieldPath: 'env.at', setToServerValue: 'REQUEST_TIME' });
    }
    if (battery) {
      fields.battery = { mapValue: { fields: { v: dbl(battery.v), pct: int(battery.pct) } } };
      mask.push('battery.v', 'battery.pct');
    }
    return {
      writes: [{
        update: { name: docName(`devices/${deviceUid}`), fields },
        updateMask: { fieldPaths: mask },
        updateTransforms: transforms,
      }],
    };
  }

  // = fb_build_event_commit(): create event (exists=false, createdAt = REQUEST_TIME)
  //   + update devices/{D}.lastEvent / lastSeen in the same atomic commit.
  function eventCommit(deviceUid, ownerUid, docId, ev) {
    const fields = {
      ownerUid: str(ownerUid), type: str(ev.type), severity: str(ev.severity), source: str(ev.source),
      pWheeze: dbl(ev.pW), pNormal: dbl(ev.pN), pCough: dbl(ev.pC), conf: int(ev.conf), seq: int(ev.seq),
      fw: str('v15_qfriendly'),
    };
    if (ev.hr) fields.hr = int(ev.hr);
    if (ev.spo2 !== undefined) fields.spo2 = dbl(ev.spo2);
    if (ev.test) fields.test = { booleanValue: true };
    if (ev.badReason) fields.badReason = str(ev.badReason);
    if (ev.env) fields.env = envMap(ev.env);
    if (ev.summary) {
      Object.assign(fields, {
        durationSec: int(ev.summary.durationSec), nNormal: int(ev.summary.nNormal), nCough: int(ev.summary.nCough),
        nSuspected: int(ev.summary.nSuspected), nWheeze: int(ev.summary.nWheeze), nBad: int(ev.summary.nBad),
      });
    }
    return {
      writes: [
        {
          update: { name: docName(`devices/${deviceUid}/events/${docId}`), fields },
          currentDocument: { exists: false },
          updateTransforms: [{ fieldPath: 'createdAt', setToServerValue: 'REQUEST_TIME' }],
        },
        {
          update: {
            name: docName(`devices/${deviceUid}`),
            fields: { lastEvent: { mapValue: { fields: { type: str(ev.type), pWheeze: dbl(ev.pW) } } } },
          },
          updateMask: { fieldPaths: ['lastEvent.type', 'lastEvent.pWheeze'] },
          updateTransforms: [
            { fieldPath: 'lastEvent.at', setToServerValue: 'REQUEST_TIME' },
            { fieldPath: 'lastSeen', setToServerValue: 'REQUEST_TIME' },
          ],
        },
      ],
    };
  }

  // = fb_build_event_commit() for ENV_ALERT / ENV_REPORT / BATTERY_LOW: no probabilities,
  //   second write only touches lastSeen (transform), lastEvent keeps the last AI result.
  function envEventCommit(deviceUid, ownerUid, docId, ev) {
    const fields = {
      ownerUid: str(ownerUid), type: str(ev.type), severity: str(ev.severity), source: str('ENV'),
      seq: int(ev.seq), fw: str('3.4'),
    };
    if (ev.env) fields.env = envMap(ev.env);
    if (ev.reasons) fields.reasons = str(ev.reasons);
    if (ev.dp3h !== undefined) fields.dp3h = dbl(ev.dp3h);
    if (ev.battery) fields.battery = { mapValue: { fields: { v: dbl(ev.battery.v), pct: int(ev.battery.pct) } } };
    return {
      writes: [
        {
          update: { name: docName(`devices/${deviceUid}/events/${docId}`), fields },
          currentDocument: { exists: false },
          updateTransforms: [{ fieldPath: 'createdAt', setToServerValue: 'REQUEST_TIME' }],
        },
        {
          transform: {
            document: docName(`devices/${deviceUid}`),
            fieldTransforms: [{ fieldPath: 'lastSeen', setToServerValue: 'REQUEST_TIME' }],
          },
        },
      ],
    };
  }

  const wheezeRest = { type: 'WHEEZE', severity: 'high', source: 'MONITOR', pW: 0.9123, pN: 0.05, pC: 0.0377, conf: 91, seq: 1, hr: 96, spo2: 95.5 };

  const expectStatus = (res, code, what) => {
    if (res.status !== code) throw new Error(`${what}: expected HTTP ${code}, got ${res.status} ${res.text.slice(0, 300)}`);
  };

  it('pairing write, then heartbeat without ownerUid', async () => {
    expectStatus(await asAnon(D, deviceCommit(D, { ownerUid: U, name: 'ESP-Phòng ngủ' })), 200, 'link');
    expectStatus(await asAnon(D, deviceCommit(D, { mode: 'MONITOR', rssi: -72 })), 200, 'heartbeat');
    const snap = await assertSucceeds(getDoc(doc(asUser(U), `devices/${D}`)));
    const d = snap.data();
    if (d.ownerUid !== U || d.mode !== 'MONITOR' || d.rssi !== -72 || !(d.lastSeen instanceof Timestamp)) {
      throw new Error(`unexpected device doc ${JSON.stringify(d)}`);
    }
  });

  it('heartbeat before pairing (no devices doc, no ownerUid) is rejected', async () => {
    expectStatus(await asAnon(D, deviceCommit(D, { mode: 'IDLE' })), 403, 'unpaired heartbeat');
  });

  it('a device cannot commit to another device or claim it', async () => {
    expectStatus(await asAnon(E, deviceCommit(D, { ownerUid: S })), 403, 'foreign device');
    expectStatus(await commit(D, 'password', deviceCommit(D, { ownerUid: U })), 403, 'email user');
  });

  it('event commit (event + lastEvent) succeeds and is readable by the owner', async () => {
    expectStatus(await asAnon(D, deviceCommit(D, { ownerUid: U })), 200, 'link');
    expectStatus(await asAnon(D, eventCommit(D, U, 'e0000000001', wheezeRest)), 200, 'event');

    const ev = (await assertSucceeds(getDoc(doc(asUser(U), `devices/${D}/events/e0000000001`)))).data();
    if (!(ev.createdAt instanceof Timestamp) || ev.conf !== 91 || ev.seq !== 1 || ev.fw !== 'v15_qfriendly') {
      throw new Error(`unexpected event ${JSON.stringify(ev)}`);
    }
    const dev = (await assertSucceeds(getDoc(doc(asUser(U), `devices/${D}`)))).data();
    if (dev.lastEvent.type !== 'WHEEZE' || !(dev.lastEvent.at instanceof Timestamp)) {
      throw new Error(`unexpected lastEvent ${JSON.stringify(dev.lastEvent)}`);
    }
  });

  it('BAD_AUDIO, test events and MONITOR_SUMMARY commits succeed', async () => {
    expectStatus(await asAnon(D, deviceCommit(D, { ownerUid: U })), 200, 'link');
    expectStatus(await asAnon(D, eventCommit(D, U, 'e0000000002',
      { type: 'BAD_AUDIO', severity: 'info', source: 'CHECK', pW: 0, pN: 0, pC: 0, conf: 0, seq: 2, badReason: 'CLIPPING' })), 200, 'bad audio');
    expectStatus(await asAnon(D, eventCommit(D, U, 'e0000000003',
      { ...wheezeRest, type: 'SUSPECTED', severity: 'watch', source: 'CHECK', seq: 3, test: true, hr: 0, spo2: undefined })), 200, 'test event');
    expectStatus(await asAnon(D, eventCommit(D, U, 'm00000000040badc0de',
      { type: 'MONITOR_SUMMARY', severity: 'info', source: 'MONITOR', pW: 0.1, pN: 0, pC: 0, conf: 0, seq: 4,
        summary: { durationSec: 3600, nNormal: 50, nCough: 3, nSuspected: 1, nWheeze: 0, nBad: 2 } })), 200, 'summary');
  });

  it('re-sending the same event id is refused (firmware treats it as already done)', async () => {
    expectStatus(await asAnon(D, deviceCommit(D, { ownerUid: U })), 200, 'link');
    expectStatus(await asAnon(D, eventCommit(D, U, 'e0000000001', wheezeRest)), 200, 'first');
    const again = await asAnon(D, eventCommit(D, U, 'e0000000001', wheezeRest));
    // Expected: 409 ALREADY_EXISTS / 400 FAILED_PRECONDITION (precondition) or 403 (update denied).
    if (![400, 403, 409].includes(again.status)) throw new Error(`resend: HTTP ${again.status} ${again.text.slice(0, 200)}`);
    console.log(`resend of an existing event -> HTTP ${again.status} ${(again.text.match(/"status":\s*"(\w+)"/) || [])[1] || ''}`);
  });

  it('event with a stale ownerUid is rejected atomically (lastEvent untouched)', async () => {
    expectStatus(await asAnon(D, deviceCommit(D, { ownerUid: U })), 200, 'link');
    expectStatus(await asAnon(D, eventCommit(D, S, 'e0000000009', wheezeRest)), 403, 'wrong owner');
    const dev = (await assertSucceeds(getDoc(doc(asUser(U), `devices/${D}`)))).data();
    if (dev.lastEvent !== undefined) throw new Error('lastEvent must not be written when the event is rejected');
  });

  it('heartbeat with BME280 env (env.t/rh/p + server env.at) succeeds', async () => {
    expectStatus(await asAnon(D, deviceCommit(D, { ownerUid: U })), 200, 'link');
    expectStatus(await asAnon(D, deviceCommit(D, { env: { t: 27.3, rh: 65, p: 1008.1 } })), 200, 'heartbeat env');
    const dev = (await assertSucceeds(getDoc(doc(asUser(U), `devices/${D}`)))).data();
    if (dev.ownerUid !== U || dev.env.t !== 27.3 || dev.env.rh !== 65 || dev.env.p !== 1008.1 ||
        !(dev.env.at instanceof Timestamp)) {
      throw new Error(`unexpected env ${JSON.stringify(dev.env)}`);
    }
    // heartbeat sau khong co env (BME280 hong) giu nguyen env cu
    expectStatus(await asAnon(D, deviceCommit(D, { mode: 'MONITOR' })), 200, 'heartbeat no env');
    const dev2 = (await assertSucceeds(getDoc(doc(asUser(U), `devices/${D}`)))).data();
    if (dev2.env.t !== 27.3 || dev2.mode !== 'MONITOR') throw new Error(`env lost ${JSON.stringify(dev2)}`);
  });

  it('event with env snapshot succeeds; out-of-range or unknown env keys are rejected', async () => {
    expectStatus(await asAnon(D, deviceCommit(D, { ownerUid: U })), 200, 'link');
    expectStatus(await asAnon(D, eventCommit(D, U, 'e0000000010',
      { ...wheezeRest, seq: 10, env: { t: 18.5, rh: 72.4, p: 1003 } })), 200, 'event env');
    const ev = (await assertSucceeds(getDoc(doc(asUser(U), `devices/${D}/events/e0000000010`)))).data();
    if (ev.env.rh !== 72.4) throw new Error(`unexpected event env ${JSON.stringify(ev.env)}`);

    expectStatus(await asAnon(D, eventCommit(D, U, 'e0000000011',
      { ...wheezeRest, seq: 11, env: { t: -142, rh: 50, p: 1000 } })), 403, 'event env t out of range');
    expectStatus(await asAnon(D, eventCommit(D, U, 'e0000000012',
      { ...wheezeRest, seq: 12, env: { t: 25, rh: 50, p: 1000, co2: 412 } })), 403, 'event env unknown key');
    expectStatus(await asAnon(D, deviceCommit(D, { env: { t: 25, rh: 120, p: 1000 } })), 403, 'heartbeat rh > 100');
    expectStatus(await asAnon(D, deviceCommit(D, { env: { t: 25, rh: 50, p: 50 } })), 403, 'heartbeat p < 300');
  });

  it('heartbeat with PM2.5 + battery succeeds; out-of-range values are rejected', async () => {
    expectStatus(await asAnon(D, deviceCommit(D, { ownerUid: U })), 200, 'link');
    expectStatus(await asAnon(D, deviceCommit(D, {
      env: { t: 27.3, rh: 65, p: 1008.1, pm25: 42.4 }, battery: { v: 3.88, pct: 63 },
    })), 200, 'heartbeat pm25 + battery');
    const dev = (await assertSucceeds(getDoc(doc(asUser(U), `devices/${D}`)))).data();
    if (dev.env.pm25 !== 42.4 || dev.battery.pct !== 63 || dev.battery.v !== 3.88) {
      throw new Error(`unexpected ${JSON.stringify({ env: dev.env, battery: dev.battery })}`);
    }
    // chi co bui (BME280 hong): env.t/rh/p cu duoc giu
    expectStatus(await asAnon(D, deviceCommit(D, { env: { pm25: 9 } })), 200, 'heartbeat pm only');
    const dev2 = (await assertSucceeds(getDoc(doc(asUser(U), `devices/${D}`)))).data();
    if (dev2.env.pm25 !== 9 || dev2.env.t !== 27.3) throw new Error(`env merge ${JSON.stringify(dev2.env)}`);
    expectStatus(await asAnon(D, deviceCommit(D, { env: { pm25: 1500 } })), 403, 'pm25 > 1000');
    expectStatus(await asAnon(D, deviceCommit(D, { battery: { v: 3.7, pct: 140 } })), 403, 'pct > 100');
  });

  it('env alert commit succeeds and keeps lastEvent = last AI result', async () => {
    expectStatus(await asAnon(D, deviceCommit(D, { ownerUid: U })), 200, 'link');
    expectStatus(await asAnon(D, eventCommit(D, U, 'e0000000020', { ...wheezeRest, seq: 20 })), 200, 'ai event');
    expectStatus(await asAnon(D, envEventCommit(D, U, 'v000000002100000abc', {
      type: 'ENV_ALERT', severity: 'high', seq: 21, reasons: 'PM25_HIGH,HUMID_HIGH', dp3h: -3.5,
      env: { t: 31.2, rh: 88, p: 1004.2, pm25: 61.5 }, battery: { v: 3.71, pct: 42 },
    })), 200, 'env alert');
    expectStatus(await asAnon(D, envEventCommit(D, U, 'v000000002200000001', {
      type: 'ENV_REPORT', severity: 'info', seq: 22, env: { t: 27, rh: 60, p: 1008 },
    })), 200, 'env report');
    expectStatus(await asAnon(D, envEventCommit(D, U, 'v000000002300000002', {
      type: 'BATTERY_LOW', severity: 'watch', seq: 23, battery: { v: 3.42, pct: 9 },
    })), 200, 'battery low');
    const ev = (await assertSucceeds(getDoc(doc(asUser(U), `devices/${D}/events/v000000002100000abc`)))).data();
    if (ev.reasons !== 'PM25_HIGH,HUMID_HIGH' || ev.env.pm25 !== 61.5 || ev.battery.pct !== 42 ||
        !(ev.createdAt instanceof Timestamp)) {
      throw new Error(`unexpected env event ${JSON.stringify(ev)}`);
    }
    const dev = (await assertSucceeds(getDoc(doc(asUser(U), `devices/${D}`)))).data();
    if (dev.lastEvent.type !== 'WHEEZE' || !(dev.lastSeen instanceof Timestamp)) {
      throw new Error(`lastEvent changed ${JSON.stringify(dev.lastEvent)}`);
    }
    // stale owner -> ca commit bi tu choi
    expectStatus(await asAnon(D, envEventCommit(D, S, 'v000000002400000003', {
      type: 'ENV_REPORT', severity: 'info', seq: 24,
    })), 403, 'env event stale owner');
  });

  it('email users cannot send firmware commits', async () => {
    await seed({ [`devices/${D}`]: deviceDoc(U) });
    expectStatus(await commit(U, 'password', eventCommit(D, U, 'e0000000001', wheezeRest)), 403, 'owner via REST');
  });
});

// ============================================================ other paths

describe('everything else is denied', () => {
  it('unknown collections and legacy paths', async () => {
    for (const db of [asUser(U), asDevice(D)]) {
      await assertFails(setDoc(doc(db, 'allowlist/x'), { a: 1 }));
      await assertFails(getDoc(doc(db, 'alerts/x')));
      await assertFails(setDoc(doc(db, 'sessions/x'), { a: 1 }));
      await assertFails(setDoc(doc(db, `users/${U}/events/x`), wheezeEvent(U)));
      await assertFails(setDoc(doc(db, `users/${U}/somethingElse/x`), { a: 1 }));
    }
  });
});
