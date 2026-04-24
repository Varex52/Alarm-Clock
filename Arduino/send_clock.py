import serial
import time
from datetime import datetime
from datetime import date
import sys

def send_current_time(ser):
        now = datetime.now()
        current_time = now.strftime("%H:%M:%S")
        ser.write((current_time + '\n').encode())
        print("Sending time:", current_time)
        
def send_current_date(ser, default_date):
        now = datetime.now()
        current_date = now.strftime("%d-%m-%Y")
        if current_date != default_date:
            ser.write(('D' + current_date + '\n').encode())
            default_date = current_date
            print("Sending date:", current_date)
        return default_date
        

def main(addr):
    ser = serial.Serial(addr, 9600)

    default_date = (date(2025, 1, 1)).strftime("%d-%m-%Y")
        
    send_current_time(ser)
    default_date = send_current_date(ser, default_date);

    while True:
        time.sleep(60)
        send_current_time(ser)
        send_current_date(ser, default_date)
        
if __name__ == "__main__":
    addr = sys.argv[1]
    main(addr)
