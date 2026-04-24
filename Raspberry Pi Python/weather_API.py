import time
import sys
import requests
import os
import grovepi

# I2C addresses for Grove LCD = 12C-1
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

def setRGB(r, g, b):
    """Set RGB backlight color"""
    try:
        bus.write_byte_data(DISPLAY_RGB_ADDR, 0x04, 0x15)
        bus.write_byte_data(DISPLAY_RGB_ADDR, 0x06, r)
        bus.write_byte_data(DISPLAY_RGB_ADDR, 0x07, g)
        bus.write_byte_data(DISPLAY_RGB_ADDR, 0x08, b)
    except Exception as e:
        print(f"Error with backlight: {e}")

def textCommand(cmd):
    """Send command to LCD"""
    try:
        bus.write_byte_data(DISPLAY_TEXT_ADDR, 0x80, cmd)
    except Exception as e:
        print(f"Error with command: {e}")

def setText(text):
    """Display text on LCD"""
    try:
        # Clear display
        textCommand(0x01)
        time.sleep(0.05)
        # Display on, no cursor
        textCommand(0x08 | 0x04)
        # 2-line mode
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
        print(f"Error writing text: {e}")

def get_cardiff_weather():
    """Get weather data specifically for Cardiff, Wales"""
    try:
        # Cardiff, Wales coordinates
        lat = 51.48
        lon = -3.18
        
        # Get weather data
        weather_url = f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}&current=temperature_2m"
        weather_response = requests.get(weather_url, timeout=10)
        weather_data = weather_response.json()
        
        temperature = weather_data["current"]["temperature_2m"]
        return {
            "city": "Cardiff",
            "temp": temperature
        }
    except Exception as e:
        print(f"Weather API error: {e}")
        return None
    
def alarm_buzzer(buzzer=8, motionSensor=5, interval=1): #buzzer D8, Motion Sensor = D5
    grovepi.pinMode(buzzer,       "OUTPUT")
    grovepi.pinMode(motionSensor, "INPUT")

    print("Buzzer will toggle on/off every second.")
    print("Wave in front of the PIR on D5 to stop the buzzer permanently.\n")

    try:
        while True:
        # 1) read PIR (1 when motion detected)
            try:
                motion = grovepi.digitalRead(motionSensor)
            except IOError:
                print("Motion sensor read error, retrying…")
                continue

        # 2) if motion → turn buzzer off and break
            if motion == 1:
                grovepi.digitalWrite(buzzer, 0)
                print("Motion detected! Buzzer OFF. Exiting loop.")
                break

        # 3) otherwise toggle buzzer
            grovepi.digitalWrite(buzzer, 1)
            print("Buzzer ON")
            time.sleep(1)

            grovepi.digitalWrite(buzzer, 0)
            print("Buzzer OFF")
            time.sleep(1)

    except KeyboardInterrupt:
        print("Interrupted by user.")

    finally:
        # make extra sure buzzer is off
        grovepi.digitalWrite(buzzer, 0)
        print("Cleanup complete, buzzer OFF.")

    

if __name__ == "__main__":
    try:
        while True:
            try:
                # Get Cardiff weather data
                weather = get_cardiff_weather()
                
                if weather:
                    # Set backlight color based on temperature
                    temp = weather["temp"]
                    if temp < 10:
                        setRGB(0, 0, 255)  # Blue for cold
                    elif temp < 15:
                        setRGB(0, 255, 255)  # Cyan for cool
                    elif temp < 20:
                        setRGB(0, 255, 0)  # Green for mild
                    elif temp < 25:
                        setRGB(255, 255, 0)  # Yellow for warm
                    else:
                        setRGB(255, 128, 0)  # Orange for hot
                    
                    # Display Cardiff and temperature
                    display_text = f"Cardiff\n{temp}°C"
                    setText(display_text)
                    print(f"Weather updated: {display_text}")
                else:
                    # Error getting weather
                    setRGB(255, 0, 0)
                    setText("Weather error\nCheck connection")
            except Exception as e:
                print(f"Error: {e}")
                try:
                    setRGB(255, 0, 0)
                    setText("Error\nCheck system")
                except:
                    pass
            
            # Update every 15 minutes
            time.sleep(900)
            
    except KeyboardInterrupt:
        print("Program terminated")

