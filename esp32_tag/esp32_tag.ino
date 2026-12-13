// ESP32 asset tag: scans Wi-Fi access points and reports their RSSI to the positioning server.
// Board: any ESP32. Arduino IDE -> install "esp32 by Espressif". NOT yet tested on hardware - test one tag first.
#include <WiFi.h>
#include <HTTPClient.h>

// --- EDIT THESE ---
const char* WIFI_SSID  = "YOUR_LAN_WIFI";            // network the tag uses to reach the server
const char* WIFI_PASS  = "YOUR_PASSWORD";
const char* SERVER_URL = "http://192.168.1.50:5000/api/report";  // your PC's IP (ipconfig), port 5000
const char* API_KEY    = "";                         // same as IPS_API_KEY on the server ("" if unused)
const char* TAG_ID     = "FORKLIFT-1";               // must match a tag name in config.py (TAGS)

// MUST be in the SAME ORDER as APS in config.py, lower-case.
const char* AP_BSSIDS[] = {"aa:bb:cc:dd:ee:01", "aa:bb:cc:dd:ee:02", "aa:bb:cc:dd:ee:03", "aa:bb:cc:dd:ee:04"};
const int N_AP = 4;
const int MISSING = -100;
// -------------------

void setup() {
  Serial.begin(115200);
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASS);
  while (WiFi.status() != WL_CONNECTED) { delay(500); Serial.print("."); }
  Serial.println("\nconnected, IP " + WiFi.localIP().toString());
}

void loop() {
  if (WiFi.status() != WL_CONNECTED) { WiFi.reconnect(); delay(2000); return; }
  int n = WiFi.scanNetworks(false, true);           // blocking scan, include hidden
  int rssi[N_AP];
  for (int j = 0; j < N_AP; j++) rssi[j] = MISSING;
  for (int i = 0; i < n; i++) {
    String b = WiFi.BSSIDstr(i); b.toLowerCase();
    for (int j = 0; j < N_AP; j++) if (b == AP_BSSIDS[j]) rssi[j] = WiFi.RSSI(i);
  }
  WiFi.scanDelete();

  String body = String("{\"tag\":\"") + TAG_ID + "\",\"rssi\":[";
  for (int j = 0; j < N_AP; j++) { body += String(rssi[j]); if (j < N_AP - 1) body += ","; }
  body += "]}";

  HTTPClient http;
  http.begin(SERVER_URL);
  http.addHeader("Content-Type", "application/json");
  if (strlen(API_KEY) > 0) http.addHeader("X-API-Key", API_KEY);
  int code = http.POST(body);
  Serial.println(body + " -> " + String(code));
  http.end();
  delay(300);
}
