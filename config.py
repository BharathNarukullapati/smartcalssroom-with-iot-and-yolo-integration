import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'dev-secret-key-change-in-production'
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL') or 'sqlite:///classroom_monitor.db'
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    
    # MQTT Configuration
    MQTT_BROKER_URL = os.environ.get('MQTT_BROKER_URL') or 'localhost'
    MQTT_BROKER_PORT = int(os.environ.get('MQTT_BROKER_PORT') or 1883)
    MQTT_USERNAME = os.environ.get('MQTT_USERNAME') or ''
    MQTT_PASSWORD = os.environ.get('MQTT_PASSWORD') or ''
    MQTT_KEEPALIVE = int(os.environ.get('MQTT_KEEPALIVE') or 60)
    MQTT_TLS_ENABLED = os.environ.get('MQTT_TLS_ENABLED', 'False').lower() == 'true'
    
    # Topics
    MQTT_TOPIC_PEOPLE_COUNT = 'classroom/people_count'
    MQTT_TOPIC_DEVICE_CONTROL = 'classroom/device_control'
    MQTT_TOPIC_DEVICE_STATUS = 'classroom/device_status'
