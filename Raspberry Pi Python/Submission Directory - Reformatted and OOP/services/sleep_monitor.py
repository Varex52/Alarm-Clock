import time
import math
import json
import grovepi
from sensors.dht_sensor import DHTSensor
from sensors.sound_sensor import SoundSensor

DHT_PORT = 4
DHT_TYPE = 0
SOUND_PORT = 0
SOUND_THRESHOLD = 200
MIN_EVENT_DURATION = 2

class SleepMonitor:
    def __init__(self):
        self.recording = False
        self.sound_events = []
        self.temp_readings = []
        self.humid_readings = []
        self.dht_sensor = DHTSensor()
        self.sound_sensor = SoundSensor()
        self.current_sound_event = None
        
    def start_recording(self):
        """Initialize a new sleep session"""
        self.recording = True
        self.sound_events = []
        self.temp_readings = []
        self.humid_readings = []
        self.start_time = time.time()
        
    def stop_recording(self):
        """Finalize the sleep session and return formatted data"""
        if not self.recording:
            return None
            
        self.recording = False
        return self._prepare_sleep_data()
    
    def update(self):
        """Call regularly during recording to collect data"""
        if not self.recording:
            return
            
        # Collect temperature/humidity
        temp, humid = self.dht_sensor.read()
        if temp is not None and humid is not None:
            self.temp_readings.append(temp)
            self.humid_readings.append(humid)
            
        # Process sound events
        sound_event = self.sound_sensor.detect_event()
        if sound_event:
            self.sound_events.append(sound_event)
            
    def process_sound_event(self, sound_level):
        """Process raw sound data and detect significant events"""
        if not self.recording:
            return
        
        current_time = time.time()
        
        if sound_level > SOUND_THRESHOLD:
            if not self.current_sound_event:
                self.current_sound_event = {
                    'start_time': current_time,
                    'max_level': sound_level
                    }
            elif sound_level > self.current_sound_event['max_level']:
                self.current_sound_event['max_level'] = sound_level
        else:
            if self.current_sound_event:
                duration = current_time - self.current_sound_event['start_time']
                if duration >= MIN_EVENT_DURATION:
                    self.sound_events_append({
                        'duration': duration,
                        'max_level': self.current_sound_event['max_level']
                    })
                self.current_sound_event = None
    
    def _prepare_sleep_data(self):
        """Format collected data for MQTT transmission"""
        avg_temp = sum(self.temp_readings)/len(self.temp_readings) if self.temp_readings else 20
        avg_humid = sum(self.humid_readings)/len(self.humid_readings) if self.humid_readings else 40
        
        return json.dumps({
            'start_time': self.start_time,
            'end_time': time.time(),
            'temperature': round(avg_temp, 2),
            'humidity': round(avg_humid, 2),
            'sound_events': self.sound_events
        })