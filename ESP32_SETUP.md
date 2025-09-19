# ESP32 Light Controller Setup

## Hardware Requirements
- ESP32 development board
- 1-channel relay module (for light control)
- Status LED
- Jumper wires
- 5V power supply

## Wiring Diagram
```
ESP32 Pin | Component
----------|----------
GPIO 2    | Relay IN (Light control)
GPIO 19   | Status LED (+)
VIN       | 5V Power
GND       | Ground (relay, LED -)
```

## Software Setup

### 1. Install Arduino IDE
- Download from [arduino.cc](https://www.arduino.cc/en/software)
- Install ESP32 board support:
  - File → Preferences
  - Add to Additional Board Manager URLs: `https://raw.githubusercontent.com/espressif/arduino-esp32/gh-pages/package_esp32_index.json`
  - Tools → Board → Boards Manager → Search "ESP32" → Install

### 2. Install Required Libraries
- **PubSubClient**: Tools → Manage Libraries → Search "PubSubClient" → Install
- **ArduinoJson**: Tools → Manage Libraries → Search "ArduinoJson" → Install

### 3. Configure WiFi Settings
Edit the ESP32 code and change these lines:
```cpp
const char* WIFI_SSID = "YOUR_WIFI_SSID";     // Your WiFi name
const char* WIFI_PASSWORD = "YOUR_WIFI_PASSWORD"; // Your WiFi password
```

### 4. Upload Code
1. Open `esp32_code/classroom_device_controller.ino`
2. Select your ESP32 board: Tools → Board → ESP32 Arduino → ESP32 Dev Module
3. Select the correct port: Tools → Port → (your ESP32 port)
4. Click Upload

## Testing

### 1. Serial Monitor
- Open Tools → Serial Monitor (115200 baud)
- You should see:
  ```
  Starting Classroom Device Controller...
  Pins initialized
  Connecting to WiFi: YOUR_WIFI_SSID
  WiFi connected!
  IP address: 192.168.x.x
  Attempting MQTT connection to broker.hivemq.com:1883
  MQTT connected!
  Subscribed to MQTT topics
  Device registered
  Device controller ready!
  ```

### 2. Test Light Control
Send MQTT commands to test:
```bash
# Turn light ON
mosquitto_pub -h broker.hivemq.com -t "classroom/device_control" -m '{"action": "on"}'

# Turn light OFF
mosquitto_pub -h broker.hivemq.com -t "classroom/device_control" -m '{"action": "off"}'

# Shutdown (when classroom empty)
mosquitto_pub -h broker.hivemq.com -t "classroom/device_control" -m '{"action": "shutdown_all"}'
```

### 3. Automatic Control
- **People count = 0**: Light automatically turns OFF
- **People count > 0**: Light automatically turns ON
- **No manual override**: Fully automatic operation

## Status LED Indicators
- **Solid ON**: Everything connected and normal
- **Fast blink**: WiFi disconnected
- **Medium blink**: MQTT disconnected

## Troubleshooting

### WiFi Connection Issues
- Check SSID and password are correct
- Ensure WiFi is 2.4GHz (ESP32 doesn't support 5GHz)
- Check signal strength

### MQTT Connection Issues
- Verify internet connection
- Check if broker.hivemq.com is accessible
- Monitor serial output for error codes

### Relay Not Working
- Check wiring to GPIO 2
- Verify relay module power supply
- Test relay manually with multimeter

## Multiple Devices
For multiple light controllers:
1. Change `DEVICE_ID` to unique value (e.g., "ESP32_LIGHT_002")
2. Upload to different ESP32 boards
3. Each device will register independently

## Production Deployment
- Use fixed IP addresses for reliability
- Consider local MQTT broker instead of public broker
- Add device authentication
- Implement OTA updates for easy maintenance
