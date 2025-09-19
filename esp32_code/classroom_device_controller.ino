/*
 * Classroom Device Controller for ESP32
 * 
 * This code controls classroom devices (lights, projector, AC, fans) 
 * based on MQTT commands from the Flask application.
 * 
 * Features:
 * - WiFi connectivity
 * - MQTT communication
 * - Relay control for devices
 * - Status reporting
 * - Auto-reconnection
 */

 #include <WiFi.h>
 #include <PubSubClient.h>
 #include <ArduinoJson.h>
 
 // Device Configuration
 #define DEVICE_ID "ESP32_LIGHT_001"  // Change this for each device
 #define DEVICE_NAME "Classroom Light Controller"
 #define DEVICE_TYPE "light"  // light only
 
// Pin Configurations
#define RELAY_1_PIN 2   // Light 1 control
#define RELAY_2_PIN 4   // Light 2 control
#define STATUS_LED_PIN 19
 
 // MQTT Topics
 const char* TOPIC_DEVICE_CONTROL = "classroom/device_control";
 const char* TOPIC_DEVICE_STATUS = "classroom/device_status";
 const char* TOPIC_PEOPLE_COUNT = "classroom/people_count";
 
 // WiFi Configuration
 const char* WIFI_SSID = "ACTFIBERNET";     // Change this to your WiFi SSID
 const char* WIFI_PASSWORD = "act12345"; // Change this to your WiFi password
 
 // MQTT Broker Configuration
 const char* MQTT_SERVER = "broker.hivemq.com";
 const int MQTT_PORT = 1883;
 
// Device States
struct DeviceState {
  bool light1_on = false;
  bool light2_on = false;
  unsigned long last_command_time = 0;
  int people_count = 0;
};
 
 DeviceState device_state;
 
 // Network and MQTT clients
 WiFiClient espClient;
 PubSubClient client(espClient);
 
// Timing variables
unsigned long lastStatusUpdate = 0;
unsigned long lastReconnectAttempt = 0;
const unsigned long STATUS_INTERVAL = 30000;  // 30 seconds
const unsigned long RECONNECT_INTERVAL = 5000; // 5 seconds
 
 void setup() {
   Serial.begin(115200);
   Serial.println("Starting Classroom Device Controller...");
   
   // Initialize pins
   initializePins();
   
   // Initialize WiFi
   initializeWiFi();
   
   // Initialize MQTT
   client.setServer(MQTT_SERVER, MQTT_PORT);
   client.setCallback(mqttCallback);
   
   // Connect to MQTT
   connectToMQTT();
   
   // Register device
   registerDevice();
   
   Serial.println("Device controller ready!");
   blinkStatusLED(3, 200);  // 3 quick blinks to indicate ready
 }
 
 void loop() {
   // Handle MQTT connection
   if (!client.connected()) {
     unsigned long now = millis();
     if (now - lastReconnectAttempt > RECONNECT_INTERVAL) {
       lastReconnectAttempt = now;
       if (connectToMQTT()) {
         lastReconnectAttempt = 0;
       }
     }
   } else {
     client.loop();
   }
   
  // Send status updates periodically
   unsigned long now = millis();
   if (now - lastStatusUpdate > STATUS_INTERVAL) {
     sendStatusUpdate();
     lastStatusUpdate = now;
   }
   
   // Update status LED
   updateStatusLED();
   
   delay(100);
 }
 
void initializePins() {
  // Initialize relay pins (both lights)
  pinMode(RELAY_1_PIN, OUTPUT);
  pinMode(RELAY_2_PIN, OUTPUT);
  
  // Initialize status LED
  pinMode(STATUS_LED_PIN, OUTPUT);
  
  // Turn off both light relays initially
  digitalWrite(RELAY_1_PIN, LOW);
  digitalWrite(RELAY_2_PIN, LOW);
  
  Serial.println("Pins initialized - 2 lights configured");
}
 
 void initializeWiFi() {
   Serial.print("Connecting to WiFi: ");
   Serial.println(WIFI_SSID);
   
   WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
   
   int attempts = 0;
   while (WiFi.status() != WL_CONNECTED && attempts < 20) {
     delay(1000);
     Serial.print(".");
     attempts++;
   }
   
   if (WiFi.status() == WL_CONNECTED) {
     Serial.println();
     Serial.println("WiFi connected!");
     Serial.print("IP address: ");
     Serial.println(WiFi.localIP());
   } else {
     Serial.println();
     Serial.println("Failed to connect to WiFi");
     ESP.restart();
   }
 }
 
 bool connectToMQTT() {
   Serial.print("Attempting MQTT connection to ");
   Serial.print(MQTT_SERVER);
   Serial.print(":");
   Serial.println(MQTT_PORT);
   
   String clientId = "ESP32Client-" + String(DEVICE_ID);
   
   bool connected = client.connect(clientId.c_str());
   
   if (connected) {
     Serial.println("MQTT connected!");
     
     // Subscribe to topics
     client.subscribe(TOPIC_DEVICE_CONTROL);
     client.subscribe(TOPIC_PEOPLE_COUNT);
     
     Serial.println("Subscribed to MQTT topics");
     return true;
   } else {
     Serial.print("MQTT connection failed, rc=");
     Serial.print(client.state());
     Serial.println(" retrying in 5 seconds");
     return false;
   }
 }
 
 void mqttCallback(char* topic, byte* payload, unsigned int length) {
   // Convert payload to string
   String message;
   for (int i = 0; i < length; i++) {
     message += (char)payload[i];
   }
   
   Serial.print("Message arrived [");
   Serial.print(topic);
   Serial.print("]: ");
   Serial.println(message);
   
  // Parse JSON message
  DynamicJsonDocument doc(1024);
  DeserializationError error = deserializeJson(doc, message);
  
  if (error) {
    Serial.print("JSON parsing failed: ");
    Serial.println(error.c_str());
    return;
  }
  
  if (strcmp(topic, TOPIC_DEVICE_CONTROL) == 0) {
    handleDeviceControl(doc);
  } else if (strcmp(topic, TOPIC_PEOPLE_COUNT) == 0) {
    handlePeopleCountUpdate(doc);
  }
 }
 
void handleDeviceControl(DynamicJsonDocument& doc) {
  String action = doc["action"];
  
  // Check if device_id exists and is not null
  bool hasDeviceId = doc.containsKey("device_id") && !doc["device_id"].isNull();
  String deviceId = hasDeviceId ? doc["device_id"].as<String>() : "";
  
  // Check if command is for this specific device
  // If device_id is null, empty, or not provided, it's a broadcast command for all devices
  if (hasDeviceId && deviceId.length() > 0 && deviceId != DEVICE_ID) {
    Serial.print("Command not for this device: ");
    Serial.println(deviceId);
    return; // Command not for this device
  }
  
  Serial.print("Processing command: ");
  Serial.println(action);
   
   device_state.last_command_time = millis();
   
  if (action == "shutdown_all") {
    // Turn off both lights
    device_state.light1_on = false;
    device_state.light2_on = false;
    updateRelays();
    Serial.println("Both lights shut down");
    
  } else if (action == "activate_all") {
    // Turn on both lights when people are present
    device_state.light1_on = true;
    device_state.light2_on = true;
    updateRelays();
    Serial.println("Both lights activated");
    
  } else if (action == "on") {
    // Turn on both lights
    device_state.light1_on = true;
    device_state.light2_on = true;
    updateRelays();
    Serial.println("Both lights turned ON");
    
  } else if (action == "off") {
    // Turn off both lights
    device_state.light1_on = false;
    device_state.light2_on = false;
    updateRelays();
    Serial.println("Both lights turned OFF");
    
  } else if (action == "light1_on") {
    // Turn on light 1 only
    device_state.light1_on = true;
    updateRelays();
    Serial.println("Light 1 turned ON");
    
  } else if (action == "light1_off") {
    // Turn off light 1 only
    device_state.light1_on = false;
    updateRelays();
    Serial.println("Light 1 turned OFF");
    
  } else if (action == "light2_on") {
    // Turn on light 2 only
    device_state.light2_on = true;
    updateRelays();
    Serial.println("Light 2 turned ON");
    
  } else if (action == "light2_off") {
    // Turn off light 2 only
    device_state.light2_on = false;
    updateRelays();
    Serial.println("Light 2 turned OFF");
  }
   
   // Send status update
   sendStatusUpdate();
 }
 
 // This function is no longer needed for light-only controller
 
 void handlePeopleCountUpdate(DynamicJsonDocument& doc) {
   int count = doc["count"];
   device_state.people_count = count;
   
   Serial.print("People count updated: ");
   Serial.println(count);
 }
 
void updateRelays() {
  // Update relays based on individual light states
  digitalWrite(RELAY_1_PIN, device_state.light1_on ? LOW : HIGH);
  digitalWrite(RELAY_2_PIN, device_state.light2_on ? LOW : HIGH);
}
 
// Manual override functionality removed - automatic control only
 
 void sendStatusUpdate() {
   DynamicJsonDocument doc(512);
   
   doc["device_id"] = DEVICE_ID;
   doc["device_name"] = DEVICE_NAME;
   doc["device_type"] = DEVICE_TYPE;
  doc["is_active"] = device_state.light1_on || device_state.light2_on;
  doc["timestamp"] = millis();
  doc["wifi_rssi"] = WiFi.RSSI();
  
  // Device-specific states
  JsonObject devices = doc.createNestedObject("devices");
  devices["light1"] = device_state.light1_on;
  devices["light2"] = device_state.light2_on;
   
   String message;
   serializeJson(doc, message);
   
   client.publish(TOPIC_DEVICE_STATUS, message.c_str());
   Serial.println("Status update sent");
 }
 
 void registerDevice() {
   DynamicJsonDocument doc(256);
   
   doc["action"] = "register";
   doc["device_id"] = DEVICE_ID;
   doc["device_name"] = DEVICE_NAME;
   doc["device_type"] = DEVICE_TYPE;
   doc["ip_address"] = WiFi.localIP().toString();
   doc["mac_address"] = WiFi.macAddress();
   
   String message;
   serializeJson(doc, message);
   
   client.publish(TOPIC_DEVICE_STATUS, message.c_str());
   Serial.println("Device registered");
 }
 
 void updateStatusLED() {
   static unsigned long lastBlink = 0;
   static bool ledState = false;
   
   unsigned long now = millis();
   
   if (WiFi.status() != WL_CONNECTED) {
     // Fast blink if WiFi disconnected
     if (now - lastBlink > 200) {
       ledState = !ledState;
       digitalWrite(STATUS_LED_PIN, ledState);
       lastBlink = now;
     }
   } else if (!client.connected()) {
     // Medium blink if MQTT disconnected
     if (now - lastBlink > 500) {
       ledState = !ledState;
       digitalWrite(STATUS_LED_PIN, ledState);
       lastBlink = now;
     }
  } else {
     // Solid on if everything is connected and normal
     digitalWrite(STATUS_LED_PIN, HIGH);
   }
 }
 
 void blinkStatusLED(int times, int delayMs) {
   for (int i = 0; i < times; i++) {
     digitalWrite(STATUS_LED_PIN, HIGH);
     delay(delayMs);
     digitalWrite(STATUS_LED_PIN, LOW);
     delay(delayMs);
   }
 }
 