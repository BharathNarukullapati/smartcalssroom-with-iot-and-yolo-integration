# Classroom Occupancy Monitoring System

A smart classroom management system that automatically controls devices based on occupancy using ESP32 controllers, MQTT communication, and a Flask web interface with Tailwind CSS.

## Features

- **Real-time People Counting**: Uses camera-based detection or mock sensors
- **Automatic Device Control**: Shuts down devices when classroom is empty
- **MQTT Communication**: Reliable communication between Flask app and ESP32 devices
- **Modern Web Interface**: Beautiful dashboard with Tailwind CSS
- **Device Management**: Control lights, projectors, AC, and fans
- **Historical Data**: Track occupancy patterns over time
- **Manual Override**: Physical button control on ESP32 devices

## System Architecture

```
┌─────────────────┐    MQTT     ┌─────────────────┐
│   Flask App     │◄──────────►│   MQTT Broker   │
│   (Web Dashboard│             │                 │
└─────────────────┘             └─────────────────┘
         │                               │
         │ HTTP                          │ MQTT
         ▼                               ▼
┌─────────────────┐             ┌─────────────────┐
│   Web Browser   │             │   ESP32 Devices │
│   (Dashboard)   │             │   (Controllers) │
└─────────────────┘             └─────────────────┘
         ▲                               │
         │                               │ GPIO
         │                               ▼
┌─────────────────┐             ┌─────────────────┐
│  People Counter │             │   Relays/Devices│
│  (Camera/Sensor)│             │  (Lights, etc.) │
└─────────────────┘             └─────────────────┘
```

## Installation

### Prerequisites

- Python 3.8+
- MQTT Broker (Mosquitto recommended)
- ESP32 development board
- Arduino IDE with ESP32 support

### 1. Install Python Dependencies

```bash
cd team-unique
pip install -r requirements.txt
```

### 2. Setup MQTT Broker

#### Using Mosquitto (Recommended)

**On macOS:**
```bash
brew install mosquitto
brew services start mosquitto
```

**On Ubuntu/Debian:**
```bash
sudo apt-get install mosquitto mosquitto-clients
sudo systemctl start mosquitto
sudo systemctl enable mosquitto
```

**On Windows:**
Download and install from [Eclipse Mosquitto](https://mosquitto.org/download/)

### 3. Configure the Application

Edit `config.py` to match your MQTT broker settings:

```python
MQTT_BROKER_URL = 'localhost'  # Your MQTT broker IP
MQTT_BROKER_PORT = 1883
MQTT_USERNAME = ''  # Optional
MQTT_PASSWORD = ''  # Optional
```

### 4. Setup ESP32 Devices

#### Hardware Connections

```
ESP32 Pin | Component
----------|----------
GPIO 2    | Relay 1 (Lights)
GPIO 4    | Relay 2 (Projector)
GPIO 5    | Relay 3 (AC)
GPIO 18   | Relay 4 (Fan)
GPIO 19   | Status LED
GPIO 21   | Manual Button
VIN       | 5V Power
GND       | Ground
```

#### Software Setup

1. Install Arduino IDE and ESP32 board support
2. Install required libraries:
   - WiFiManager
   - PubSubClient
   - ArduinoJson

3. Open `esp32_code/classroom_device_controller.ino`
4. Modify device configuration:
   ```cpp
   #define DEVICE_ID "ESP32_001"  // Unique ID for each device
   #define DEVICE_NAME "Classroom Controller 1"
   ```

5. Upload to ESP32

#### WiFi Configuration

1. Power on the ESP32
2. Connect to WiFi network "ClassroomDevice_AP"
3. Configure WiFi and MQTT settings through web interface
4. Device will auto-connect on subsequent boots

## Usage

### 1. Start the Flask Application

```bash
python app.py
```

The web dashboard will be available at `http://localhost:5000`

### 2. Start People Counting

#### Using Mock Sensor (for testing)
```bash
python people_counter.py --mode mock
```

#### Using Camera
```bash
python people_counter.py --mode camera --show-video
```

### 3. Access Web Dashboard

Open your browser and navigate to `http://localhost:5000` to see:

- Real-time people count
- Device status and control
- Occupancy history charts
- Energy saving status

## API Endpoints

### Status Information
- `GET /api/status` - Current system status
- `GET /api/history` - Historical occupancy data

### Device Control
- `POST /api/devices` - Register new device
- `POST /api/devices/<device_id>/control` - Control specific device

Example device control:
```bash
curl -X POST http://localhost:5000/api/devices/ESP32_001/control \
  -H "Content-Type: application/json" \
  -d '{"action": "on"}'
```

## MQTT Topics

| Topic | Direction | Purpose |
|-------|-----------|---------|
| `classroom/people_count` | Sensor → App | People count updates |
| `classroom/device_control` | App → Device | Device control commands |
| `classroom/device_status` | Device → App | Device status updates |

## Configuration Options

### Environment Variables

Create a `.env` file (optional):

```env
FLASK_ENV=development
SECRET_KEY=your-secret-key
MQTT_BROKER_URL=localhost
MQTT_BROKER_PORT=1883
MQTT_USERNAME=
MQTT_PASSWORD=
```

### Device Configuration

Each ESP32 can be configured for different device types:

```cpp
// In the Arduino code
#define DEVICE_TYPE "light"      // For light controllers
#define DEVICE_TYPE "projector"  // For projector controllers
#define DEVICE_TYPE "ac"         // For AC controllers
#define DEVICE_TYPE "controller" // For multi-device controllers
```

## Troubleshooting

### Common Issues

1. **MQTT Connection Failed**
   - Check broker is running: `mosquitto_sub -t test`
   - Verify IP address and port in config
   - Check firewall settings

2. **ESP32 Not Connecting**
   - Reset WiFi settings by holding button for 10+ seconds
   - Check power supply (5V recommended)
   - Verify MQTT broker accessibility

3. **Camera Not Working**
   - Check camera permissions
   - Try different camera index: `--camera-index 1`
   - Use mock mode for testing: `--mode mock`

4. **Web Dashboard Not Updating**
   - Check browser console for errors
   - Verify MQTT messages: `mosquitto_sub -t "classroom/#"`
   - Restart Flask application

### Debug Commands

Monitor MQTT traffic:
```bash
# Subscribe to all classroom topics
mosquitto_sub -t "classroom/#"

# Publish test people count
mosquitto_pub -t "classroom/people_count" -m '{"count": 5, "timestamp": 1234567890}'

# Send device control command
mosquitto_pub -t "classroom/device_control" -m '{"action": "shutdown_all"}'
```

## Hardware Requirements

### Minimum ESP32 Setup
- ESP32 development board
- 4-channel relay module
- Status LED
- Push button
- Jumper wires
- 5V power supply

### Optional Sensors
- PIR motion sensors
- Ultrasonic distance sensors
- Camera module (ESP32-CAM)

## Security Considerations

- Change default MQTT credentials
- Use SSL/TLS for MQTT in production
- Implement device authentication
- Regular security updates
- Network segmentation for IoT devices

## Contributing

1. Fork the repository
2. Create feature branch
3. Make changes
4. Test thoroughly
5. Submit pull request

## License

MIT License - see LICENSE file for details

## Support

For issues and questions:
- Check troubleshooting section
- Review MQTT logs
- Open GitHub issue with system details
