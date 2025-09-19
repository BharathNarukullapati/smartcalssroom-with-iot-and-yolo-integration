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
#include <WiFiManager.h>

// Device Configuration
#define DEVICE_ID "ESP32_001"  // Change this for each device
#define DEVICE_NAME "Classroom Controller 1"
#define DEVICE_TYPE "controller"  // controller, light, projector, ac, fan

// Pin Configurations
#define RELAY_1_PIN 2   // Light control
#define RELAY_2_PIN 4   // Projector control
#define RELAY_3_PIN 5   // AC control
#define RELAY_4_PIN 18  // Fan control
#define STATUS_LED_PIN 19
#define BUTTON_PIN 21   // Manual override button

// MQTT Topics
const char* TOPIC_DEVICE_CONTROL = "classroom/device_control";
const char* TOPIC_DEVICE_STATUS = "classroom/device_status";
const char* TOPIC_PEOPLE_COUNT = "classroom/people_count";

// MQTT Broker Configuration (will be set via WiFiManager)
char mqtt_server[40] = "192.168.1.100";  // Default MQTT broker IP
char mqtt_port[6] = "1883";
char mqtt_user[32] = "";
char mqtt_pass[32] = "";

// Device States
struct DeviceState {
  bool light_on = false;
  bool projector_on = false;
  bool ac_on = false;
  bool fan_on = false;
  bool manual_override = false;
  unsigned long last_command_time = 0;
  int people_count = 0;
};

DeviceState device_state;

// Network and MQTT clients
WiFiClient espClient;
PubSubClient client(espClient);
WiFiManager wm;

// Timing variables
unsigned long lastStatusUpdate = 0;
unsigned long lastReconnectAttempt = 0;
unsigned long buttonPressTime = 0;
const unsigned long STATUS_INTERVAL = 30000;  // 30 seconds
const unsigned long RECONNECT_INTERVAL = 5000; // 5 seconds

void setup() {
  Serial.begin(115200);
  Serial.println("Starting Classroom Device Controller...");
  
  // Initialize pins
  initializePins();
  
  // Initialize WiFi with WiFiManager
  initializeWiFi();
  
  // Initialize MQTT
  client.setServer(mqtt_server, atoi(mqtt_port));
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
  
  // Handle manual button press
  handleManualButton();
  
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
  // Initialize relay pins
  pinMode(RELAY_1_PIN, OUTPUT);
  pinMode(RELAY_2_PIN, OUTPUT);
  pinMode(RELAY_3_PIN, OUTPUT);
  pinMode(RELAY_4_PIN, OUTPUT);
  
  // Initialize other pins
  pinMode(STATUS_LED_PIN, OUTPUT);
  pinMode(BUTTON_PIN, INPUT_PULLUP);
  
  // Turn off all relays initially
  digitalWrite(RELAY_1_PIN, LOW);
  digitalWrite(RELAY_2_PIN, LOW);
  digitalWrite(RELAY_3_PIN, LOW);
  digitalWrite(RELAY_4_PIN, LOW);
  
  Serial.println("Pins initialized");
}

void initializeWiFi() {
  // Set WiFiManager parameters
  WiFiManagerParameter custom_mqtt_server("server", "MQTT Server", mqtt_server, 40);
  WiFiManagerParameter custom_mqtt_port("port", "MQTT Port", mqtt_port, 6);
  WiFiManagerParameter custom_mqtt_user("user", "MQTT User", mqtt_user, 32);
  WiFiManagerParameter custom_mqtt_pass("pass", "MQTT Password", mqtt_pass, 32);
  
  wm.addParameter(&custom_mqtt_server);
  wm.addParameter(&custom_mqtt_port);
  wm.addParameter(&custom_mqtt_user);
  wm.addParameter(&custom_mqtt_pass);
  
  // Set config portal timeout
  wm.setConfigPortalTimeout(300); // 5 minutes
  
  // Try to connect to WiFi
  if (!wm.autoConnect("ClassroomDevice_AP")) {
    Serial.println("Failed to connect to WiFi");
    ESP.restart();
  }
  
  // Save custom parameters
  strcpy(mqtt_server, custom_mqtt_server.getValue());
  strcpy(mqtt_port, custom_mqtt_port.getValue());
  strcpy(mqtt_user, custom_mqtt_user.getValue());
  strcpy(mqtt_pass, custom_mqtt_pass.getValue());
  
  Serial.println("WiFi connected!");
  Serial.print("IP address: ");
  Serial.println(WiFi.localIP());
}

bool connectToMQTT() {
  Serial.print("Attempting MQTT connection...");
  
  String clientId = "ESP32Client-" + String(DEVICE_ID);
  
  bool connected;
  if (strlen(mqtt_user) > 0) {
    connected = client.connect(clientId.c_str(), mqtt_user, mqtt_pass);
  } else {
    connected = client.connect(clientId.c_str());
  }
  
  if (connected) {
    Serial.println("connected");
    
    // Subscribe to topics
    client.subscribe(TOPIC_DEVICE_CONTROL);
    client.subscribe(TOPIC_PEOPLE_COUNT);
    
    Serial.println("Subscribed to MQTT topics");
    return true;
  } else {
    Serial.print("failed, rc=");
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
  deserializeJson(doc, message);
  
  if (strcmp(topic, TOPIC_DEVICE_CONTROL) == 0) {
    handleDeviceControl(doc);
  } else if (strcmp(topic, TOPIC_PEOPLE_COUNT) == 0) {
    handlePeopleCountUpdate(doc);
  }
}

void handleDeviceControl(DynamicJsonDocument& doc) {
  String action = doc["action"];
  String deviceId = doc["device_id"];
  
  // Check if command is for this device or all devices
  if (deviceId.length() > 0 && deviceId != DEVICE_ID) {
    return; // Command not for this device
  }
  
  device_state.last_command_time = millis();
  
  if (action == "shutdown_all") {
    // Turn off all devices
    device_state.light_on = false;
    device_state.projector_on = false;
    device_state.ac_on = false;
    device_state.fan_on = false;
    device_state.manual_override = false;
    
    updateRelays();
    Serial.println("All devices shut down");
    
  } else if (action == "activate_all") {
    // Turn on essential devices when people are present
    device_state.light_on = true;
    // Don't automatically turn on projector and AC
    
    updateRelays();
    Serial.println("Essential devices activated");
    
  } else if (action == "on") {
    // Turn on specific device type
    String deviceType = doc["device_type"];
    controlSpecificDevice(deviceType, true);
    
  } else if (action == "off") {
    // Turn off specific device type
    String deviceType = doc["device_type"];
    controlSpecificDevice(deviceType, false);
  }
  
  // Send status update
  sendStatusUpdate();
}

void controlSpecificDevice(String deviceType, bool state) {
  if (deviceType == "light") {
    device_state.light_on = state;
  } else if (deviceType == "projector") {
    device_state.projector_on = state;
  } else if (deviceType == "ac") {
    device_state.ac_on = state;
  } else if (deviceType == "fan") {
    device_state.fan_on = state;
  }
  
  updateRelays();
  Serial.print("Device ");
  Serial.print(deviceType);
  Serial.print(" turned ");
  Serial.println(state ? "ON" : "OFF");
}

void handlePeopleCountUpdate(DynamicJsonDocument& doc) {
  int count = doc["count"];
  device_state.people_count = count;
  
  Serial.print("People count updated: ");
  Serial.println(count);
}

void updateRelays() {
  // Only update relays if not in manual override mode
  if (!device_state.manual_override) {
    digitalWrite(RELAY_1_PIN, device_state.light_on ? HIGH : LOW);
    digitalWrite(RELAY_2_PIN, device_state.projector_on ? HIGH : LOW);
    digitalWrite(RELAY_3_PIN, device_state.ac_on ? HIGH : LOW);
    digitalWrite(RELAY_4_PIN, device_state.fan_on ? HIGH : LOW);
  }
}

void handleManualButton() {
  static bool lastButtonState = HIGH;
  bool currentButtonState = digitalRead(BUTTON_PIN);
  
  // Detect button press (falling edge)
  if (lastButtonState == HIGH && currentButtonState == LOW) {
    buttonPressTime = millis();
  }
  
  // Detect button release
  if (lastButtonState == LOW && currentButtonState == HIGH) {
    unsigned long pressDuration = millis() - buttonPressTime;
    
    if (pressDuration > 50 && pressDuration < 1000) {
      // Short press: toggle manual override
      device_state.manual_override = !device_state.manual_override;
      Serial.print("Manual override: ");
      Serial.println(device_state.manual_override ? "ON" : "OFF");
      
      if (!device_state.manual_override) {
        updateRelays(); // Update relays to match current state
      }
      
      blinkStatusLED(device_state.manual_override ? 5 : 2, 100);
      
    } else if (pressDuration >= 1000) {
      // Long press: emergency shutdown
      device_state.light_on = false;
      device_state.projector_on = false;
      device_state.ac_on = false;
      device_state.fan_on = false;
      device_state.manual_override = false;
      
      updateRelays();
      Serial.println("Emergency shutdown activated");
      blinkStatusLED(10, 50);
    }
    
    sendStatusUpdate();
  }
  
  lastButtonState = currentButtonState;
}

void sendStatusUpdate() {
  DynamicJsonDocument doc(512);
  
  doc["device_id"] = DEVICE_ID;
  doc["device_name"] = DEVICE_NAME;
  doc["device_type"] = DEVICE_TYPE;
  doc["is_active"] = device_state.light_on || device_state.projector_on || 
                     device_state.ac_on || device_state.fan_on;
  doc["timestamp"] = millis();
  doc["wifi_rssi"] = WiFi.RSSI();
  doc["manual_override"] = device_state.manual_override;
  
  // Device-specific states
  JsonObject devices = doc.createNestedObject("devices");
  devices["light"] = device_state.light_on;
  devices["projector"] = device_state.projector_on;
  devices["ac"] = device_state.ac_on;
  devices["fan"] = device_state.fan_on;
  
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
  } else if (device_state.manual_override) {
    // Slow blink if in manual override
    if (now - lastBlink > 1000) {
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
