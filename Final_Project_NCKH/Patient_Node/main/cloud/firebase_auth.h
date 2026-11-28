#ifndef FIREBASE_AUTH_H
#define FIREBASE_AUTH_H
// Danh tinh thiet bi tren Firebase: dang nhap ANONYMOUS bang REST (Identity Toolkit).
//  - uid anonymous = deviceUid (devices/{deviceUid} trong Firestore).
//  - refresh token luu NVS namespace "fb"; ID token (1h) giu trong RAM, tu lam moi.
//  - Moi HTTPS di qua 1 mutex (1 phien TLS mot luc -> tiet kiem RAM noi).
// Khong bao gio nhan/luu mat khau cua nguoi dung.
#include <Arduino.h>

// API key + project ID trong secrets.h khong rong.
bool fb_configured(void);

// Nap danh tinh tu NVS + tao mutex. Goi 1 lan trong setup().
bool fb_auth_begin(void);

bool fb_auth_has_identity(void);
const char *fb_auth_uid(void);  // "" neu chua co

// Lay ID token hop le (dang ky anonymous neu chua co danh tinh, lam moi neu sap het han).
// Chan (HTTPS) toi da vai giay. err: ma loi ngan ("no_wifi", "auth", ...).
bool fb_auth_get_token(char *out, size_t cap, char *err, size_t errcap);

// Server tra 401 -> bo token dang giu, lan sau lam moi.
void fb_auth_invalidate_token(void);

// Factory reset: xoa danh tinh (lan sau se sinh deviceUid moi).
void fb_auth_forget(void);

// POST HTTPS toi *.googleapis.com (CA GTS Root R1/R4). Tra ve ma HTTP, <0 neu loi ket noi.
// bearer: ID token hoac NULL. resp: noi dung tra ve (co the NULL).
int fb_https_post(const char *url, const char *content_type, const char *body, const char *bearer,
                  String *resp);

#endif
