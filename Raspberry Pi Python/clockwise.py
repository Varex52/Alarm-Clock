import time
import sys
import requests
import grovepi
import os
import datetime

# Grove LCD I2C addresses
DISPLAY_RGB_ADDR = 0x30
DISPLAY_TEXT_ADDR = 0x3e
#LED = 12-1
#Buzzer = D8
#Motion Sensor = D5
# Set up I2C bus
try:
    import smbus
    import RPi.GPIO as GPIO
    rev = GPIO.RPI_REVISION
    bus = smbus.SMBus(1) if rev in [2, 3] else smbus.SMBus(0)
except Exception as e:
    print(f"Error initializing I2C: {e}")
    sys.exit(1)


# -------- LCD FUNCTIONS --------
def setRGB(r, g, b):
    try:
        bus.write_byte_data(DISPLAY_RGB_ADDR, 0x04, 0x15)
        bus.write_byte_data(DISPLAY_RGB_ADDR, 0x06, r)
        bus.write_byte_data(DISPLAY_RGB_ADDR, 0x07, g)
        bus.write_byte_data(DISPLAY_RGB_ADDR, 0x08, b)
    except Exception as e:
        print()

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
    
#----- DISPLAY TIME -----
def show_time():
    now = datetime.datetime.now()
    time_str = now.strftime("%H:%M")
    date_str = now.strftime("%d/%m/%Y")
    setRGB(255,255,255)
    setText(f"{time_str}\n{date_str}")

# -------- API FUNCTIONS --------
def get_cardiff_weather():
    try:
        lat = 51.48
        lon = -3.18
        url = f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}&current=temperature_2m,weathercode"
        response = requests.get(url, timeout=10)
        data = response.json()
        temp = data["current"]["temperature_2m"]
        code = data["current"]["weathercode"]
        description = WEATHER_CODES.get(code, "unknown")
        return {"city": "Cardiff", "temp": temp, "description":description}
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
    

# -------- DISPLAY HELPERS --------
def show_welcome(seconds=5):
    setRGB(255, 255, 255)
    setText("Welcome to\nClockwise!")
    time.sleep(seconds)
    
def calibrate_pir(seconds=7):
    print("Showing menu")
    time.sleep(3)
    setText("Move Hand To See Weather API!")
    time.sleep(seconds)

def show_weather():
    weather = get_cardiff_weather()
    if weather:
        temp = weather["temp"]
        description = weather["description"]
        if temp < 10:
            setRGB(0, 0, 255)
        elif temp < 15:
            setRGB(0, 255, 255)
        elif temp < 20:
            setRGB(0, 255, 0)
        elif temp < 25:
            setRGB(255, 255, 0)
        else:
            setRGB(255, 128, 0)
        setText(f"{weather['city']}\n{description} {temp}°C")
        print(f"City: Cardiff")
        print(f"{description} {temp}°C")
    else:
        setRGB(255, 0, 0)
        setText("Weather error\nCheck network")

# -------- BUZZER ALARM FUNCTION --------
def alarm_buzzer(buzzer=8, motionSensor=5):
    grovepi.pinMode(buzzer, "OUTPUT")
    grovepi.pinMode(motionSensor, "INPUT")

    print("Buzzer active: waiting for motion to disable it.")
    try:
        while True:
            motion = grovepi.digitalRead(motionSensor)
            if motion == 1:
                grovepi.digitalWrite(buzzer, 0)
                print("Motion detected! Buzzer OFF.")
                break

            grovepi.digitalWrite(buzzer, 1)
            print("Buzzer ON")
            time.sleep(0.5)

            grovepi.digitalWrite(buzzer, 0)
            print("Buzzer OFF")
            time.sleep(0.5)
    except Exception as e:
        print(f"Buzzer error: {e}")
    finally:
        grovepi.digitalWrite(buzzer, 0)
        print("Buzzer cleanup done.")

# -------- MAIN LOOP --------
def motion_weather_loop(motion_pin=5, buzzer_pin=8, button_pin=3):
    grovepi.pinMode(motion_pin, "INPUT")
    grovepi.pinMode(button_pin, "OUTPUT")
    show_welcome()
    calibrate_pir()
    
    last_minute = None

    while True:
        try:
            motion = grovepi.digitalRead(motion_pin)
            button = grovepi.digitalRead(button_pin)
            
            if motion == 1:
                print("Motion detected. Showing Weather.")
                show_weather()

                while grovepi.digitalRead(motion_pin) == 1:
                    time.sleep(0.1)

                time.sleep(10)
                show_time()
                last_minute = None
            
            else:
                now = datetime.datetime.now()
                if now.minute != last_minute:
                    show_time()
                    last_minute = now.minute
                    
            time.sleep(0.1)
                

        except KeyboardInterrupt:
            print("Stopped by user.")
            break
        except IOError:
            print("Sensor read error")

# -------- RUN SCRIPT --------
if __name__ == "__main__":
    motion_weather_loop()    