importScripts("https://www.gstatic.com/firebasejs/11.0.2/firebase-app-compat.js");
importScripts("https://www.gstatic.com/firebasejs/11.0.2/firebase-messaging-compat.js");
// Cau hinh lap lai tu firebase-config.js (service worker khong doc duoc ES module).
firebase.initializeApp({
  apiKey: "REPLACE_ME",
  projectId: "REPLACE_ME",
  messagingSenderId: "REPLACE_ME",
  appId: "REPLACE_ME",
});
firebase.messaging().onBackgroundMessage((payload) => {
  const n = payload.notification || {};
  self.registration.showNotification(n.title || "Asthma AIoT", { body: n.body || "" });
});
