import threading
import time
from datetime import datetime, timedelta
import math
import grovepi
from config import *
from lcd.display import LCDDisplay
from services.weather import WeatherService
from services.alarm import AlarmService
from services.arduino import ArduinoService
from services.mqtt import MQTTService
from services.sleep_monitor import SleepMonitor


def update_info_display(lcd, weather_service):
    global SHOW_WEATHER, SHOW_TRAFFIC, SHOW_TRANSPORT
    
    while True:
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
            weather = weather_service.get_weather_data()
            if weather:
                lcd.setText(f"{weather['city']}\n{weather['description']} {weather['temp']}°C")
            else:
                lcd.setText("Weather error\nCheck network")
        elif SHOW_TRAFFIC:
            lcd.setText("Cardiff\nLow Traffic")
        elif SHOW_TRANSPORT:
            lcd.setText("TfW:Good Service\nCardiffBus: Good")
        
        print("Updated Info Screen")
        time.sleep(5)

def sync_system(arduino, alarm):
    while True:
        now = datetime.now()
        time_str = now.strftime("%H:%M:%S")
        date_str = now.strftime("%d-%m-%Y")
        
        arduino.send_message(time_str)
        arduino.send_message(f"D{date_str}")
        print(f"Time sync: {time_str} {date_str}")
        
        next_alarm = alarm.get_next_alarm_to_send()
        if next_alarm:
            arduino.send_message(next_alarm)
            print(f"Sent next alarm: {next_alarm}")
            
        time.sleep(10)

def check_alarm(alarm, arduino):
    while True:
        # Check if current alarm passed
        next_alarm = alarm.get_next_alarm_to_send()
        if next_alarm:
            arduino.send_message(next_alarm)
            
        time.sleep(60) 

def main():
    # Initialize services
    lcd = LCDDisplay()
    weather = WeatherService()
    alarm = AlarmService()
    arduino = ArduinoService()
    mqtt = MQTTService(alarm)  # Pass alarm service to MQTT
    sleep_monitor = SleepMonitor()

    # Start threads
    info_thread = threading.Thread(
        target=update_info_display,
        args=(lcd, weather),
        daemon=True
    )
    info_thread.start()
    
    sync_thread = threading.Thread(
        target=sync_system,
        args=(arduino, alarm),
        daemon=True
    )
    sync_thread.start()
    
    check_alarm_thread = threading.Thread(
        target=check_alarm,
        args=(alarm, arduino),
        daemon=True
    )
    check_alarm_thread.start()
    
    # Main loop
    try:
        if not mqtt.connect():
            print("Warning: Running in offline mode")
        
        while True:
            button_state = not grovepi.digitalRead(BUTTON)
            
            if button_state:
                if not sleep_monitor.recording:
                    sleep_monitor.start_recording()
                    arduino.send_message('S')
                    lcd.setRGB(30, 30, 30)
                else:
                    sleep_data = sleep_monitor.stop_recording()
                    arduino.send_message('S')
                    mqtt.publish('v1/devices/me/telemetry', sleep_data)
                    lcd.setRGB(0, 128, 255)
                    time.sleep(0.5)
            
            if sleep_monitor.recording:
                temp, humid = grovepi.dht(DHT_PORT, DHT_TYPE)
                if not math.isnan(temp) and not math.isnan(humid):
                    sleep_monitor.temp_readings.append(temp)
                    sleep_monitor.humid_readings.append(humid)
                
                sound_level = grovepi.analogRead(SOUND_PORT)
                sleep_monitor.process_sound_event(sound_level)
                
                if int(time.time()) % 10 == 0:
                    print(f"Recording... Events: {len(sleep_monitor.sound_events)}")
            
            time.sleep(0.1)
            
    except KeyboardInterrupt:
        mqtt.disconnect()
        arduino.close()

if __name__ == "__main__":
    main()