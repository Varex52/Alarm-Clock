import paho.mqtt.client as mqtt
import json
from datetime import datetime, timedelta
import serial
import time
import threading
import sys
import math
import requests
from enum import Enum


sound_active = False
event_start_time = 0
sound_events = []
max_level_during_event = 0


# Configuration
THINGSBOARD_HOST = 'thingsboard.cs.cf.ac.uk'
ACCESS_TOKEN = "W3lcQZ3QL6aH3uKD6dgo"
ARDUINO_ADDRESS = "COM6"
BAUD_RATE = 9600

# Global storage
alarms_cache = []

            
# ---------------------- ALARMS ----------------------

def generate_alarm_schedule():
    """Generate all possible alarm times for the next 7 days"""
    schedule = []
    today = datetime.now()
    
    for alarm in alarms_cache:
        alarm_time = datetime.strptime(alarm['time'], '%H:%M').time()
        
        for day_offset in range(7):
            target_date = today + timedelta(days=day_offset)
            target_day = target_date.strftime('%a')[0].upper()
            
            if target_day in alarm['days']:
                schedule.append({
                    'datetime': datetime.combine(target_date.date(), alarm_time),
                    'original_alarm': alarm
                })
    
    return sorted(schedule, key=lambda x: x['datetime'])

def get_next_alarm():
    if not alarms_cache:
        return None
        
    schedule = generate_alarm_schedule()
    now = datetime.now()
    
    for alarm_event in schedule:
        if alarm_event['datetime'] > now:
            return format_alarm_command(alarm_event)
    
    return None

def format_alarm_command(alarm_event):
    return f"A:{alarm_event['datetime'].strftime('%H:%M/%d:%m:%Y')}"

# ---------------------- RTC ----------------------

def sync_system():
    """Handle both time sync and alarm scheduling"""
    while True:
        # Time synchronization
        now = datetime.now()
        time_str = now.strftime("%H:%M:%S")
        date_str = now.strftime("%d-%m-%Y")
        
        try:
            with serial.Serial(ARDUINO_ADDRESS, BAUD_RATE, timeout=1) as ser:
                # Send current time/date
                ser.write(f"{time_str}\n".encode())
                ser.write(f"D{date_str}\n".encode())
                print(f"Time sync: {time_str} {date_str}")
                
                # Send next chronological alarm
                next_alarm = get_next_alarm()
                if next_alarm:
                    ser.write(f"{next_alarm}\n".encode())
                    print(f"Sent next alarm: {next_alarm}")
                
                # Update and send weather periodically
                update_weather()
                    
        except Exception as e:
            print(f"Sync failed: {e}")
            
        time.sleep(60)
        
# ---------------------- ARDUINO ----------------------
        
def send_to_arduino(message):
    try:
        with serial.Serial(ARDUINO_ADDRESS, BAUD_RATE, timeout=1) as ser:
            ser.write(f"{message}\n".encode())
            print(f"Sent to Arduino: {message}")
    except Exception as e:
        print(f"Serial error: {e}")

# ---------------------- MQTT ----------------------
def on_publish(client, userdata, result):
    print("Success")

def on_connect(client, userdata, flags, rc, *extra_params):
    client.subscribe('v1/devices/me/attributes')
    client.subscribe('v1/devices/api/v1/me/attributes/updates')
    print('Connected')

def on_message(client, userdata, msg):
    global alarms_cache
    try:
        print('Received Data')
        data = json.loads(msg.payload)
        print(data)
        
        if isinstance(data, dict):
            if 'alarm_data' in data:
                alarms = data['alarm_data']
            print(alarms)
            
            alarms_cache = alarms
            next_alarm = get_next_alarm()
            if next_alarm:
                print("Sending to Arduino:", next_alarm)
                send_to_arduino(next_alarm)
                
    except Exception as e:
        print("Message processing failed:", str(e))

def on_subscribe(client, userdata, mid, granded_qos):
    print("Subscription confirmed. MID:", mid)
    
def on_log(client, userdata, level, buf):
    print("MQTT Log:", buf)

# ---------------------- MAIN EXECUTION ----------------------
if __name__ == "__main__":
    # Start sync thread
    sync_thread = threading.Thread(target=sync_system, daemon=True)
    sync_thread.start()
    
    # Start weather thread
    #weather_thread = threading.Thread(target=update_weather, daemon = True)
    #weather_thread.start()
    
    # MQTT
    client = mqtt.Client()
    client.username_pw_set(ACCESS_TOKEN)
    client.on_connect = on_connect
    client.on_publish = on_publish
    client.on_message = on_message
    #client.on_log = on_log
    
    try:
        client.connect(THINGSBOARD_HOST, 1883, 60)
        client.subscribe('v1/devices/api/v1/me/attributes/updates')
        client.loop_start()
        
        print("Sending weather data")
        #client.publish('v1/devices/me/telemetry', get_sleep_data(), 1)
        
        while True:
            time.sleep(1)
            
    except KeyboardInterrupt:
        client.loop_stop()
        client.disconnect()
        print("Terminated.")
        sys.exit(0)