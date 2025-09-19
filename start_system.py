#!/usr/bin/env python3
"""
Classroom Monitoring System Startup Script

This script helps start all components of the classroom monitoring system
in the correct order with proper configuration.
"""

import os
import sys
import time
import subprocess
import threading
import signal
from pathlib import Path

# Add current directory to Python path
sys.path.append(str(Path(__file__).parent))

class SystemManager:
    def __init__(self):
        self.processes = []
        self.running = True
        
    def start_component(self, name, command, cwd=None, shell=False):
        """Start a system component"""
        print(f"Starting {name}...")
        try:
            if shell:
                process = subprocess.Popen(
                    command, 
                    shell=True, 
                    cwd=cwd,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE
                )
            else:
                process = subprocess.Popen(
                    command, 
                    cwd=cwd,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE
                )
            
            self.processes.append((name, process))
            print(f"✅ {name} started (PID: {process.pid})")
            return process
            
        except Exception as e:
            print(f"❌ Failed to start {name}: {e}")
            return None
    
    def check_mqtt_broker(self):
        """Check if MQTT broker is running"""
        print("Checking MQTT broker...")
        
        # Try to connect to MQTT broker
        try:
            import paho.mqtt.client as mqtt
            from config import Config
            
            client = mqtt.Client()
            client.connect(Config.MQTT_BROKER_URL, Config.MQTT_BROKER_PORT, 10)
            client.disconnect()
            print("✅ MQTT broker is accessible")
            return True
            
        except Exception as e:
            print(f"❌ MQTT broker not accessible: {e}")
            print("Please ensure MQTT broker is running:")
            print("  macOS: brew services start mosquitto")
            print("  Ubuntu: sudo systemctl start mosquitto")
            return False
    
    def start_flask_app(self):
        """Start the Flask web application"""
        return self.start_component(
            "Flask Web App",
            [sys.executable, "app.py"],
            cwd=Path(__file__).parent
        )
    
    def start_people_counter(self, mode="mock", show_video=False):
        """Start the people counting service"""
        if mode == "yolo":
            command = [sys.executable, "yolo_people_counter.py"]
            if show_video:
                command.append("--show-video")
        else:
            command = [sys.executable, "people_counter.py", "--mode", mode]
            if show_video and mode == "camera":
                command.append("--show-video")
            
        return self.start_component(
            f"People Counter ({mode})",
            command,
            cwd=Path(__file__).parent
        )
    
    def start_mqtt_monitor(self):
        """Start MQTT message monitor (for debugging)"""
        try:
            # Check if mosquitto_sub is available
            subprocess.run(["mosquitto_sub", "--help"], 
                         capture_output=True, check=True)
            
            return self.start_component(
                "MQTT Monitor",
                ["mosquitto_sub", "-t", "classroom/#"],
                shell=False
            )
        except (subprocess.CalledProcessError, FileNotFoundError):
            print("⚠️  mosquitto_sub not available, skipping MQTT monitor")
            return None
    
    def monitor_processes(self):
        """Monitor running processes and restart if needed"""
        while self.running:
            time.sleep(5)
            
            for i, (name, process) in enumerate(self.processes):
                if process.poll() is not None:
                    print(f"⚠️  {name} has stopped (exit code: {process.returncode})")
                    
                    # Read any error output
                    try:
                        stdout, stderr = process.communicate(timeout=1)
                        if stderr:
                            print(f"Error output from {name}: {stderr.decode()}")
                    except:
                        pass
    
    def stop_all(self):
        """Stop all running processes"""
        print("\nStopping all processes...")
        self.running = False
        
        for name, process in self.processes:
            try:
                print(f"Stopping {name}...")
                process.terminate()
                
                # Wait for graceful shutdown
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    print(f"Force killing {name}...")
                    process.kill()
                    
            except Exception as e:
                print(f"Error stopping {name}: {e}")
        
        print("All processes stopped.")
    
    def signal_handler(self, signum, frame):
        """Handle interrupt signals"""
        print(f"\nReceived signal {signum}")
        self.stop_all()
        sys.exit(0)

def main():
    import argparse
    
    parser = argparse.ArgumentParser(description="Classroom Monitoring System")
    parser.add_argument("--people-counter", choices=["mock", "camera", "yolo"], 
                       default="yolo", help="People counting mode")
    parser.add_argument("--show-video", action="store_true",
                       help="Show video output (camera mode only)")
    parser.add_argument("--no-mqtt-monitor", action="store_true",
                       help="Don't start MQTT message monitor")
    parser.add_argument("--flask-only", action="store_true",
                       help="Start only Flask app")
    
    args = parser.parse_args()
    
    print("=" * 60)
    print("🏫 Classroom Monitoring System")
    print("=" * 60)
    
    # Check dependencies
    print("\n📋 Checking dependencies...")
    
    try:
        import flask
        import paho.mqtt.client
        print("✅ Python dependencies OK")
    except ImportError as e:
        print(f"❌ Missing Python dependency: {e}")
        print("Run: pip install -r requirements.txt")
        return 1
    
    # Initialize system manager
    manager = SystemManager()
    
    # Set up signal handlers
    signal.signal(signal.SIGINT, manager.signal_handler)
    signal.signal(signal.SIGTERM, manager.signal_handler)
    
    # Check MQTT broker
    if not manager.check_mqtt_broker():
        print("\n⚠️  MQTT broker is not accessible.")
        print("The system will start but device communication may not work.")
        input("Press Enter to continue or Ctrl+C to exit...")
    
    # Start components
    print(f"\n🚀 Starting system components...")
    
    # Always start Flask app
    flask_process = manager.start_flask_app()
    if not flask_process:
        print("Failed to start Flask app")
        return 1
    
    if not args.flask_only:
        # Start people counter
        counter_process = manager.start_people_counter(
            args.people_counter, 
            args.show_video
        )
        
        # Start MQTT monitor if requested
        if not args.no_mqtt_monitor:
            manager.start_mqtt_monitor()
    
    print(f"\n✅ System started successfully!")
    print(f"🌐 Web dashboard: http://localhost:5002")
    print(f"📊 People counter mode: {args.people_counter}")
    
    if args.people_counter == "camera" and args.show_video:
        print("📹 Camera view enabled (press 'q' to close)")
    
    print(f"\nPress Ctrl+C to stop all services")
    print("=" * 60)
    
    # Start monitoring thread
    monitor_thread = threading.Thread(target=manager.monitor_processes)
    monitor_thread.daemon = True
    monitor_thread.start()
    
    try:
        # Keep main thread alive
        while manager.running:
            time.sleep(1)
    except KeyboardInterrupt:
        pass
    
    manager.stop_all()
    return 0

if __name__ == "__main__":
    sys.exit(main())
