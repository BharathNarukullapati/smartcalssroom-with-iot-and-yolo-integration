# Quick Start Guide

## 🚀 Get Started in 5 Minutes

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

### 2. Start MQTT Broker
```bash
# macOS
brew install mosquitto
brew services start mosquitto

# Ubuntu/Debian
sudo apt install mosquitto
sudo systemctl start mosquitto
```

### 3. Start the System
```bash
python start_system.py
```

### 4. Open Dashboard
Visit: http://localhost:5002

## 🎯 What You'll See

- **People Count**: Real-time occupancy (starts with mock data)
- **Device Control**: Control classroom devices
- **Energy Status**: Shows if devices are in saving mode
- **Live Chart**: Occupancy over time

## 🔧 ESP32 Setup (Optional)

1. Install Arduino IDE + ESP32 support
2. Install libraries: WiFiManager, PubSubClient, ArduinoJson
3. Open `esp32_code/classroom_device_controller.ino`
4. Change `DEVICE_ID` to unique value
5. Upload to ESP32
6. Connect to "ClassroomDevice_AP" WiFi
7. Configure MQTT settings

## 📱 Testing

```bash
# Test system components
python test_system.py

# Start with camera (if available)
python start_system.py --people-counter camera --show-video

# Flask only mode
python start_system.py --flask-only
```

## 🛠️ Troubleshooting

**MQTT Issues:**
```bash
# Check broker
mosquitto_sub -t "classroom/#"

# Send test message
mosquitto_pub -t "classroom/people_count" -m '{"count": 3}'
```

**Can't Access Dashboard:**
- Check Flask is running on port 5000
- Try http://127.0.0.1:5002

**No People Count Updates:**
- Mock sensor should start automatically
- Check MQTT broker is running
- Verify no firewall blocking port 1883

## 📊 Demo Data

The system starts with a mock sensor that simulates realistic classroom patterns:
- Empty periods (0 people)
- Class starting (gradual increase)
- Active class (12-18 people)
- Class ending (gradual decrease)

This helps you see the system working immediately!
