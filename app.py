from flask import Flask, render_template, jsonify, request
from flask_sqlalchemy import SQLAlchemy
from flask_mqtt import Mqtt
import json
import datetime
from config import Config

app = Flask(__name__)
app.config.from_object(Config)

# Initialize extensions
db = SQLAlchemy(app)
mqtt = Mqtt(app)

# Database Models
class ClassroomStatus(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    people_count = db.Column(db.Integer, nullable=False, default=0)
    timestamp = db.Column(db.DateTime, nullable=False, default=datetime.datetime.utcnow)
    devices_active = db.Column(db.Boolean, nullable=False, default=True)

class Device(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    device_id = db.Column(db.String(50), unique=True, nullable=False)
    device_type = db.Column(db.String(50), nullable=False)  # light, projector, ac, etc.
    is_active = db.Column(db.Boolean, nullable=False, default=False)
    last_seen = db.Column(db.DateTime, nullable=False, default=datetime.datetime.utcnow)

# MQTT Event Handlers
@mqtt.on_connect()
def handle_connect(client, userdata, flags, rc):
    print(f"Connected to MQTT broker with result code {rc}")
    mqtt.subscribe(app.config['MQTT_TOPIC_PEOPLE_COUNT'])
    mqtt.subscribe(app.config['MQTT_TOPIC_DEVICE_STATUS'])

@mqtt.on_message()
def handle_mqtt_message(client, userdata, message):
    data = json.loads(message.payload.decode())
    topic = message.topic
    
    if topic == app.config['MQTT_TOPIC_PEOPLE_COUNT']:
        handle_people_count_update(data)
    elif topic == app.config['MQTT_TOPIC_DEVICE_STATUS']:
        handle_device_status_update(data)

def handle_people_count_update(data):
    """Handle people count updates from sensors"""
    people_count = data.get('count', 0)
    
    # Save to database with proper app context
    with app.app_context():
        status = ClassroomStatus(people_count=people_count)
        db.session.add(status)
        db.session.commit()
    
    # Control devices based on occupancy
    control_devices_based_on_occupancy(people_count)
    
    print(f"People count updated: {people_count}")

def handle_device_status_update(data):
    """Handle device status updates and registration"""
    device_id = data.get('device_id')
    action = data.get('action')
    
    # Handle device registration
    if action == 'register':
        device_name = data.get('device_name', 'Unknown Device')
        device_type = data.get('device_type', 'unknown')
        
        with app.app_context():
            # Check if device already exists
            device = Device.query.filter_by(device_id=device_id).first()
            if not device:
                # Create new device
                device = Device(
                    name=device_name,
                    device_id=device_id,
                    device_type=device_type
                )
                db.session.add(device)
                db.session.commit()
                print(f"New device registered: {device_name} ({device_id})")
            else:
                # Update existing device
                device.name = device_name
                device.device_type = device_type
                device.last_seen = datetime.datetime.utcnow()
                db.session.commit()
                print(f"Device updated: {device_name} ({device_id})")
        return
    
    # Handle regular status updates
    is_active = data.get('is_active', False)
    
    with app.app_context():
        device = Device.query.filter_by(device_id=device_id).first()
        if device:
            device.is_active = is_active
            device.last_seen = datetime.datetime.utcnow()
            db.session.commit()
            print(f"Device {device_id} status updated: {'Active' if is_active else 'Inactive'}")
        else:
            print(f"Device {device_id} not found for status update")

def control_devices_based_on_occupancy(people_count):
    """Control devices based on classroom occupancy"""
    if people_count == 0:
        # No one in classroom - shut down all devices
        command = {
            'action': 'shutdown_all',
            'timestamp': datetime.datetime.utcnow().isoformat()
        }
        mqtt.publish(app.config['MQTT_TOPIC_DEVICE_CONTROL'], json.dumps(command))
        print("Sent shutdown command to all devices")
    else:
        # People present - ensure devices are available
        command = {
            'action': 'activate_all',
            'timestamp': datetime.datetime.utcnow().isoformat()
        }
        mqtt.publish(app.config['MQTT_TOPIC_DEVICE_CONTROL'], json.dumps(command))
        print("Sent activate command to all devices")

# Web Routes
@app.route('/')
def index():
    """Main dashboard"""
    latest_status = ClassroomStatus.query.order_by(ClassroomStatus.timestamp.desc()).first()
    devices = Device.query.all()
    
    return render_template('dashboard.html', 
                         status=latest_status, 
                         devices=devices)

@app.route('/api/status')
def api_status():
    """API endpoint for current status"""
    latest_status = ClassroomStatus.query.order_by(ClassroomStatus.timestamp.desc()).first()
    devices = Device.query.all()
    
    return jsonify({
        'people_count': latest_status.people_count if latest_status else 0,
        'timestamp': latest_status.timestamp.isoformat() if latest_status else None,
        'devices_active': latest_status.devices_active if latest_status else False,
        'devices': [{
            'id': device.id,
            'name': device.name,
            'device_id': device.device_id,
            'type': device.device_type,
            'is_active': device.is_active,
            'last_seen': device.last_seen.isoformat()
        } for device in devices]
    })

@app.route('/api/history')
def api_history():
    """API endpoint for historical data"""
    limit = request.args.get('limit', 50, type=int)
    history = ClassroomStatus.query.order_by(ClassroomStatus.timestamp.desc()).limit(limit).all()
    
    return jsonify([{
        'people_count': status.people_count,
        'timestamp': status.timestamp.isoformat(),
        'devices_active': status.devices_active
    } for status in history])

@app.route('/api/devices', methods=['POST'])
def register_device():
    """Register a new device"""
    data = request.get_json()
    
    # Check if device already exists
    existing_device = Device.query.filter_by(device_id=data['device_id']).first()
    if existing_device:
        return jsonify({'success': False, 'message': 'Device already exists'})
    
    device = Device(
        name=data['name'],
        device_id=data['device_id'],
        device_type=data['device_type']
    )
    
    db.session.add(device)
    db.session.commit()
    
    return jsonify({'success': True, 'device_id': device.id})

@app.route('/api/devices/register', methods=['POST'])
def manual_device_registration():
    """Manually register ESP32 device for testing"""
    device_data = {
        'device_id': 'ESP32_LIGHT_001',
        'device_name': 'Classroom Light Controller',
        'device_type': 'light',
        'action': 'register'
    }
    
    handle_device_status_update(device_data)
    
    return jsonify({'success': True, 'message': 'Device registration triggered'})

@app.route('/api/devices/<device_id>/control', methods=['POST'])
def control_device(device_id):
    """Manually control a specific device"""
    data = request.get_json()
    action = data.get('action')  # 'on' or 'off'
    
    command = {
        'device_id': device_id,
        'action': action,
        'timestamp': datetime.datetime.utcnow().isoformat()
    }
    
    mqtt.publish(app.config['MQTT_TOPIC_DEVICE_CONTROL'], json.dumps(command))
    
    return jsonify({'success': True, 'message': f'Command sent to device {device_id}'})

# Initialize database
def create_tables():
    with app.app_context():
        db.create_all()

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True, host='0.0.0.0', port=5002)
