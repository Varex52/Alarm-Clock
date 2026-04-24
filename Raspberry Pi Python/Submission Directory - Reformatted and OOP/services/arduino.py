import serial
import time

ARDUINO_ADDRESS = "/dev/ttyACM0"
BAUD_RATE = 9600

class ArduinoService:
    def __init__(self):
        self.connection = None
        
    def connect(self):
        try:
            self.connection = serial.Serial(ARDUINO_ADDRESS, BAUD_RATE, timeout=1)
            return True
        except Exception as e:
            print(f"Serial connection error: {e}")
            return False
    
    def send_message(self, message):
        try:
            if not self.connection:
                self.connect()
                
            if self.connection:
                self.connection.write(f"{message}\n".encode())
                print(f"Sent to Arduino: {message}")
                return True
        except Exception as e:
            print(f"Serial send error: {e}")
            self.connection = None
            return False
    
    def close(self):
        if self.connection:
            self.connection.close()