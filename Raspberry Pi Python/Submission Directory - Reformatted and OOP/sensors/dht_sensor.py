import math
import grovepi

DHT_PORT = 4
DHT_TYPE = 0

class DHTSensor:
    def __init__(self):
        self.port = DHT_PORT
        self.sensor_type = DHT_TYPE
    
    def read(self):
        """Returns (temperature, humidity) or (None, None) on error"""
        try:
            temp, humid = grovepi.dht(self.port, self.sensor_type)
            if not math.isnan(temp) and not math.isnan(humid):
                return temp, humid
        except Exception as e:
            print(f"DHT Sensor error: {e}")
        return None, None