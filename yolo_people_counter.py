#!/usr/bin/env python3
"""
YOLO-based People Counter for Classroom Monitoring

This implementation uses YOLOv8 for accurate people detection and counting.
"""

import cv2
import numpy as np
import json
import time
from threading import Thread
import paho.mqtt.client as mqtt
from config import Config
from ultralytics import YOLO

class YOLOPeopleCounter:
    def __init__(self, mqtt_client=None):
        self.mqtt_client = mqtt_client
        self.people_count = 0
        self.last_count = 0
        self.running = False
        
        # Initialize YOLO model
        print("Loading YOLO model...")
        self.model = YOLO('yolov8n.pt')  # nano version for speed
        print("YOLO model loaded successfully!")
        
        # Camera setup
        self.camera = None
        self.camera_index = 0
        
        # Detection parameters
        self.confidence_threshold = 0.5
        self.class_id_person = 0  # COCO class ID for person
        
        # Tracking variables for smoothing
        self.detection_history = []
        self.history_size = 5
        
    def initialize_camera(self, camera_index=0):
        """Initialize camera for people counting"""
        try:
            self.camera = cv2.VideoCapture(camera_index)
            self.camera.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
            self.camera.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
            self.camera.set(cv2.CAP_PROP_FPS, 30)
            
            if not self.camera.isOpened():
                print(f"Error: Could not open camera {camera_index}")
                return False
            
            print(f"Camera {camera_index} initialized successfully")
            return True
        except Exception as e:
            print(f"Error initializing camera: {e}")
            return False
    
    def detect_people_yolo(self, frame):
        """Detect people using YOLO"""
        # Run YOLO inference
        results = self.model(frame, conf=self.confidence_threshold, verbose=False)
        
        people_detections = []
        
        for result in results:
            boxes = result.boxes
            if boxes is not None:
                for box in boxes:
                    # Check if detection is a person
                    if int(box.cls[0]) == self.class_id_person:
                        # Get bounding box coordinates
                        x1, y1, x2, y2 = box.xyxy[0].cpu().numpy()
                        confidence = box.conf[0].cpu().numpy()
                        
                        people_detections.append({
                            'bbox': [int(x1), int(y1), int(x2), int(y2)],
                            'confidence': float(confidence)
                        })
        
        return people_detections
    
    def smooth_count(self, current_count):
        """Apply smoothing to avoid rapid fluctuations"""
        self.detection_history.append(current_count)
        
        if len(self.detection_history) > self.history_size:
            self.detection_history.pop(0)
        
        # Use median for more stable counting
        smoothed_count = int(np.median(self.detection_history))
        
        # Only update if change is significant
        if abs(smoothed_count - self.people_count) >= 1:
            self.people_count = smoothed_count
            return True
        
        return False
    
    def publish_count(self):
        """Publish people count via MQTT"""
        if self.mqtt_client:
            message = {
                'count': self.people_count,
                'timestamp': time.time(),
                'source': 'yolo_camera',
                'confidence': 'high'
            }
            
            topic = Config.MQTT_TOPIC_PEOPLE_COUNT
            self.mqtt_client.publish(topic, json.dumps(message))
            print(f"Published YOLO people count: {self.people_count}")
    
    def draw_detections(self, frame, detections):
        """Draw bounding boxes and count on frame"""
        for i, detection in enumerate(detections):
            x1, y1, x2, y2 = detection['bbox']
            confidence = detection['confidence']
            
            # Draw bounding box
            cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 255, 0), 2)
            
            # Draw label
            label = f"Person {i+1}: {confidence:.2f}"
            cv2.putText(frame, label, (x1, y1-10), 
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 2)
        
        # Draw total count
        cv2.putText(frame, f"People Count: {self.people_count}", (10, 30), 
                   cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 2)
        
        # Draw FPS
        cv2.putText(frame, f"YOLO Detection", (10, 70), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 0, 0), 2)
        
        return frame
    
    def start_counting(self, show_video=True):
        """Start the YOLO people counting process"""
        if not self.initialize_camera():
            return
        
        self.running = True
        last_publish_time = 0
        publish_interval = 2  # Publish every 2 seconds
        
        print("Starting YOLO people counting...")
        print("Press 'q' to quit, 's' to save screenshot")
        
        frame_count = 0
        fps_start_time = time.time()
        
        while self.running:
            ret, frame = self.camera.read()
            if not ret:
                print("Error reading from camera")
                break
            
            frame_count += 1
            
            # Detect people with YOLO
            detections = self.detect_people_yolo(frame)
            current_count = len(detections)
            
            # Apply smoothing
            count_changed = self.smooth_count(current_count)
            
            # Draw detections
            frame = self.draw_detections(frame, detections)
            
            # Calculate and display FPS
            if frame_count % 30 == 0:  # Update FPS every 30 frames
                fps_end_time = time.time()
                fps = 30 / (fps_end_time - fps_start_time)
                fps_start_time = fps_end_time
                cv2.putText(frame, f"FPS: {fps:.1f}", (10, 110), 
                           cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 0, 0), 2)
            
            # Publish count periodically
            current_time = time.time()
            if current_time - last_publish_time > publish_interval:
                self.publish_count()
                last_publish_time = current_time
            
            # Show video if requested
            if show_video:
                cv2.imshow('YOLO People Counter', frame)
                
                key = cv2.waitKey(1) & 0xFF
                if key == ord('q'):
                    break
                elif key == ord('s'):
                    # Save screenshot
                    filename = f"people_count_{int(time.time())}.jpg"
                    cv2.imwrite(filename, frame)
                    print(f"Screenshot saved: {filename}")
            
            # Small delay to prevent excessive CPU usage
            time.sleep(0.03)  # ~30 FPS
        
        self.stop_counting()
    
    def stop_counting(self):
        """Stop the people counting process"""
        self.running = False
        if self.camera:
            self.camera.release()
        cv2.destroyAllWindows()
        print("YOLO people counting stopped")

def setup_mqtt_client():
    """Setup MQTT client for people counter"""
    client = mqtt.Client()
    
    if Config.MQTT_USERNAME:
        client.username_pw_set(Config.MQTT_USERNAME, Config.MQTT_PASSWORD)
    
    try:
        client.connect(Config.MQTT_BROKER_URL, Config.MQTT_BROKER_PORT, Config.MQTT_KEEPALIVE)
        client.loop_start()
        print(f"Connected to MQTT broker at {Config.MQTT_BROKER_URL}:{Config.MQTT_BROKER_PORT}")
        return client
    except Exception as e:
        print(f"Error connecting to MQTT broker: {e}")
        return None

if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description='YOLO People Counter Service')
    parser.add_argument('--camera-index', type=int, default=0,
                       help='Camera index (default: 0)')
    parser.add_argument('--confidence', type=float, default=0.5,
                       help='Detection confidence threshold (default: 0.5)')
    parser.add_argument('--no-video', action='store_true',
                       help='Run without video display')
    
    args = parser.parse_args()
    
    print("=" * 60)
    print("🎯 YOLO People Counter for Classroom Monitoring")
    print("=" * 60)
    
    # Setup MQTT client
    mqtt_client = setup_mqtt_client()
    
    # Initialize YOLO counter
    counter = YOLOPeopleCounter(mqtt_client)
    counter.confidence_threshold = args.confidence
    
    try:
        counter.start_counting(show_video=not args.no_video)
    except KeyboardInterrupt:
        print("\nStopping YOLO people counter...")
        counter.stop_counting()
