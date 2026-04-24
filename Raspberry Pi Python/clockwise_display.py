import time
import sys
import requests
import grovepi
import os

# Grove LCD I2C addresses
DISPLAY_RGB_ADDR = 0x30
DISPLAY_TEXT_ADDR = 0x3e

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
        print(f"Backlight error: {e}")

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

# -------- WEATHER FUNCTION --------
def get_cardiff_weather():
    try:
        lat = 51.48
        lon = -3.18
        url = f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}&current=temperature_2m"
        response = requests.get(url, timeout=10)
        data = response.json()
        return {"city": "Cardiff", "temp": data["current"]["temperature_2m"]}
    except Exception as e:
        print(f"Weather API error: {e}")
        return None

# -------- DISPLAY HELPERS --------
def show_welcome():
    setRGB(255, 255, 255)
    setText("Welcome to\nClockwise!")

def show_weather():
    weather = get_cardiff_weather()
    if weather:
        temp = weather["temp"]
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
        setText(f"{weather['city']}\n{temp}°C")
        print(f"Weather: {temp}°C")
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
def motion_weather_loop(motion_pin=5, buzzer_pin=8):
    grovepi.pinMode(motion_pin, "INPUT")
    show_welcome()

    while True:
        try:
            motion = grovepi.digitalRead(motion_pin)
            if motion == 1:
                print("Motion detected. Running buzzer + weather.")
                alarm_buzzer(buzzer=buzzer_pin, motionSensor=motion_pin)
                show_weather()

                while grovepi.digitalRead(motion_pin) == 1:
                    time.sleep(0.1)

                time.sleep(10)
                show_welcome()

            time.sleep(0.2)

        except KeyboardInterrupt:
            print("Stopped by user.")
            break
        except IOError:
            print("Sensor read error")

# -------- RUN SCRIPT --------
if __name__ == "__main__":
    motion_weather_loop()
