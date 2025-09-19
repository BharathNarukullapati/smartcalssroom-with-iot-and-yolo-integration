#!/usr/bin/env python3
"""
Test ESP32 Device Registration via MQTT
"""

import json
import time
import paho.mqtt.client as mqtt
from config import Config

def test_device_registration():
    """Test device registration via MQTT"""
    client = mqtt.Client()
    
    try:
        client.connect(Config.MQTT_BROKER_URL, Config.MQTT_BROKER_PORT, 10)
        
        # Simulate ESP32 device registration
        registration_message = {
            'action': 'register',
            'device_id': 'ESP32_LIGHT_001',
            'device_name': 'Classroom Light Controller',
            'device_type': 'light',
            'ip_address': '192.168.1.100',
            'mac_address': 'AA:BB:CC:DD:EE:FF'
        }
        
        result = client.publish(Config.MQTT_TOPIC_DEVICE_STATUS, json.dumps(registration_message))
        
        if result.rc == mqtt.MQTT_ERR_SUCCESS:
            print("✅ Device registration message sent")
            print(f"Device ID: {registration_message['device_id']}")
            print(f"Device Name: {registration_message['device_name']}")
            print(f"Device Type: {registration_message['device_type']}")
        else:
            print(f"❌ Failed to send registration: {result.rc}")
        
        # Wait a moment
        time.sleep(1)
        
        # Send status update
        status_message = {
            'device_id': 'ESP32_LIGHT_001',
            'device_name': 'Classroom Light Controller',
            'device_type': 'light',
            'is_active': True,
            'timestamp': int(time.time() * 1000),
            'wifi_rssi': -45,
            'manual_override': False,
            'devices': {
                'light': True
            }
        }
        
        result = client.publish(Config.MQTT_TOPIC_DEVICE_STATUS, json.dumps(status_message))
        
        if result.rc == mqtt.MQTT_ERR_SUCCESS:
            print("✅ Device status update sent")
        else:
            print(f"❌ Failed to send status: {result.rc}")
        
        client.disconnect()
        
    except Exception as e:
        print(f"❌ Error: {e}")

if __name__ == "__main__":
    print("Testing ESP32 Device Registration...")
    test_device_registration()
    print("Test completed!")
