import paho.mqtt.client as mqtt
import json
from datetime import datetime, timedelta
import serial
import time
import threading
import sys
import grovepi
import math
import requests

DHT_PORT = 4
DHT_TYPE = 0
SOUND_PORT = 0
BUTTON = 3
#MOTION_SENSOR = 6

SOUND_THRESHOLD = 200
MIN_EVENT_DURATION = 2

# Configuration
THINGSBOARD_HOST = 'thingsboard.cs.cf.ac.uk'
ACCESS_TOKEN = "W3lcQZ3QL6aH3uKD6dgo"
ARDUINO_ADDRESS = "/dev/ttyACM0"
BAUD_RATE = 9600
WEATHER_UPDATE_INTERVAL = 1800

# Global storage
alarms_cache = []
sleep_data_cache = []

SHOW_WEATHER = True
SHOW_TRANSPORT = False
SHOW_TRAFFIC = False

# -------------------- LCD FUNCTIONS

import smbus
bus = smbus.SMBus(1)

DISPLAY_RGB_ADDR = 0x62
DISPLAY_TEXT_ADDR = 0x3e

def setRGB(r, g, b):
    bus.write_byte_data(DISPLAY_RGB_ADDR,0,0)
    bus.write_byte_data(DISPLAY_RGB_ADDR,1,0)
    bus.write_byte_data(DISPLAY_RGB_ADDR,0x08,0xaa)
    bus.write_byte_data(DISPLAY_RGB_ADDR,4,r)
    bus.write_byte_data(DISPLAY_RGB_ADDR,3,g)
    bus.write_byte_data(DISPLAY_RGB_ADDR,2,b)
    
    
def textCommand(cmd):
    try:
        bus.write_byte_data(DISPLAY_TEXT_ADDR, 0x80, cmd)
    except Exception as e:
        print(f"Command error: {e}")

def setText(text):
    try:
        textCommand(0x01)
        time.sleep(0.05)
        textCommand(0x08 | 0x04)
        textCommand(0x28)
        time.sleep(0.05)
        count = 0
        row = 0
        for c in text:
            if c == '\n' or count == 16:
                count = 0
                row += 1
                if row == 2:
                    break
                textCommand(0xc0)
                if c == '\n':
                    continue
            count += 1
            bus.write_byte_data(DISPLAY_TEXT_ADDR, 0x40, ord(c))
    except Exception as e:
        print(f"Text display error: {e}")

# ---------------------- WEATHER FUNCTIONS ----------------------

#grovepi.pinMode(MOTION_SENSOR, "INPUT")

last_weather_update = 0
current_weather = None
setRGB(0, 128, 255)

def get_weather_data():
    try:
        lat = 51.48
        lon = -3.18
        url = f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}&current=temperature_2m,weathercode"
        response = requests.get(url, timeout=10)
        data = response.json()
        
        temp = data["current"]["temperature_2m"]
        code = data["current"]["weathercode"]
        description = WEATHER_CODES.get(code, "unknown")
        return {"city": "Cardiff", "temp": temp, "description":description, "weather_code":code}
    except Exception as e:
        print(f"Weather API error: {e}")
        return None

WEATHER_CODES = {
    0:"Clear Sky",
    1:"Mainly Clear",
    2:"Partly Cloudy",
    3:"Overcast",
    45:"Fog",
    48:"Depositing Rime Fog",
    51:"Light Drizzle",
    53:"Moderate Drizzle",
    55:"Dense Drizzle",
    56:"Light Freezing Drizzle",
    57:"Dense Freezing Drizzle",
    61:"Slight Rain",
    63:"Moderate Rain",
    65:"Heavy Rain",
    66:"Light Freezing Rain",
    67:"Heavy Freezing Rain",
    71:"Slight Snow Fall",
    73:"Moderate Snow Fall",
    75:"Heavy Snow Fall",
    77:"Snow Grains",
    80:"Slight Rain Showers",
    81:"Moderate Rain Showers",
    82:"Violent Rain Showers",
    85:"Slight Snow Showers",
    86:"Heavy Snow Showers",
    95:"ThunderStorm",
    96:"ThunderStorm w/ Slight Hail",
    99:"ThunderStorm w/ Heavy Hail"
}

    

def update_info():
    global SHOW_WEATHER, SHOW_TRAFFIC, SHOW_TRANSPORT
    
    while True:
        # if grovepi.digitalRead(MOTION_SENSOR):
        if SHOW_WEATHER:
            SHOW_WEATHER = False
            SHOW_TRAFFIC = True
        elif SHOW_TRAFFIC:
            SHOW_TRAFFIC = False
            SHOW_TRANSPORT = True
        elif SHOW_TRANSPORT:
            SHOW_TRANSPORT = False
            SHOW_WEATHER = True 
        
        if SHOW_WEATHER:
            weather = get_weather_data()
            if weather:
                temp = weather["temp"]
                description = weather["description"]
                setText(f"{weather['city']}\n{description} {temp}°C")
            else:
                setText("Weather error\nCheck network")
        elif SHOW_TRAFFIC:
            setText("Cardiff\nLow Traffic")
        elif SHOW_TRANSPORT:
            setText("TfW:Good Service\nCardiffBus: Good")
        
        print("Updated Info Screen")
        time.sleep(5)
            
# ------------------------ SLEEP DATA ----------------------------------

recording = False
sound_events = []
recording_start_time = 0
max_level_during_event = 0

# Setup button
grovepi.pinMode(BUTTON, "INPUT")

def get_sound_events():
    global sound_events, max_level_during_event
    sound_level = grovepi.analogRead(SOUND_PORT)
    current_time = time.time()
    
    if sound_level > SOUND_THRESHOLD:
        if not hasattr(get_sound_events, 'event_start_time'):
            get_sound_events.event_start_time = current_time
            max_level_during_event = sound_level
        elif sound_level > max_level_during_event:
            max_level_during_event = sound_level
    else:
        if hasattr(get_sound_events, 'event_start_time'):
            duration = current_time - get_sound_events.event_start_time
            if duration >= MIN_EVENT_DURATION:
                sound_events.append({
                    'duration': duration,
                    'max_level': max_level_during_event
                })
            del get_sound_events.event_start_time
            max_level_during_event = 0
            
def calculate_averages():
    if (len(temp_readings) > 0) and (len(humid_readings) > 0):
        avg_temp = sum(temp_readings)/len(temp_readings)
        avg_humid = sum(humid_readings)/len(humid_readings)
        return round(avg_temp, 2), round(avg_humid, 2)
    else:
        return 20, 40

def save_night_data():
    try:
        avg_temp, avg_humid =  calculate_averages()
            
        night_data = {
            'start_time': recording_start_time,
            'end_time': time.time(),
            'temperature': avg_temp,
            'humidity': avg_humid,
            'sound_events': sound_events
        }
        
        return json.dumps(night_data)
        
    except Exception as e:
        print(f"Error sending data: {str(e)}")
        return False

            
# ---------------------- ALARMS ----------------------

def generate_alarm_schedule():
    """Generate all possible alarm times for the next 7 days"""
    schedule = []
    today = datetime.now()
    
    for alarm in alarms_cache:
        alarm_time = datetime.strptime(alarm['time'], '%H:%M').time()
        
        for day_offset in range(7):
            target_date = today + timedelta(days=day_offset)
            target_day = target_date.strftime('%a').title()
    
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
                send_to_arduino(f"{time_str}")
                send_to_arduino(f"D{date_str}")
                print(f"Time sync: {time_str} {date_str}")
                
                # Send next chronological alarm
                next_alarm = get_next_alarm()
                if next_alarm:
                    send_to_arduino(f"{next_alarm}")
                    print(f"Sent next alarm: {next_alarm}")
                
                    
        except Exception as e:
            print(f"Sync failed: {e}")
            
        time.sleep(10)
        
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
        
        if isinstance(data, dict):
            if 'alarm_data' in data:
                alarms = data['alarm_data']
            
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
    
    # Start info thread
    info_thread = threading.Thread(target=update_info, daemon = True)
    info_thread.start()
    
    while True:
        try:
            # MQTT
            client = mqtt.Client()
            client.username_pw_set(ACCESS_TOKEN)
            client.on_connect = on_connect
            client.on_publish = on_publish
            client.on_message = on_message
            client.on_log = on_log
        
            client.connect(THINGSBOARD_HOST, 1883, 60)
            client.loop_start()
            print("MQTT Connected")
            
        except Exception as e:
            print("MQTT Failed: Continuing offline, will attempt reconnect")
              
        try:
            button_state = not (grovepi.digitalRead(BUTTON))
            
            if button_state:  # Button pressed
                if not recording:
                    # Start recording)
                    recording = True
                    recording_start_time = time.time()
                    sound_events = []
                    temp_readings = []
                    humid_readings = []
                    send_to_arduino('S')
                    setRGB(30, 30, 30)
                    print("Recording started...")
                    #time.sleep(0.5)
                else:
                    # Stop recording and send data
                    recording = False
                    print("Recording stopped - sending data...")
                    print("Sending sleep data")
                    send_to_arduino('S')
                    client.publish('v1/devices/me/telemetry', save_night_data(), 1)
                    setRGB(0,128, 255)
                    time.sleep(0.5)  # Debounce
            
            if recording:
                [temp, humid] = grovepi.dht(DHT_PORT, DHT_TYPE)
                if not math.isnan(temp) and not math.isnan(humid):
                    temp_readings.append(temp)
                    humid_readings.append(humid)
                get_sound_events()
                
                # Print current status every 10 seconds
                if int(time.time()) % 10 == 0:
                    print(f"Recording... Events: {len(sound_events)}")
                
            time.sleep(0.1)

        except KeyboardInterrupt:
            if client:
                client.loop_stop()
                client.disconnect()
                print("Terminated.")
                sys.exit(0)

