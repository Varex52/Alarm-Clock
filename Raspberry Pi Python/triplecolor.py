import time
import sys
import requests
import grovepi
import os
from PIL import Image, ImageDraw, ImageFont

# For Grove Triple Color E-Ink Display
import spidev
from waveshare_epd import epd2in13bc

# Grove LCD I2C addresses
DISPLAY_RGB_ADDR = 0x30
DISPLAY_TEXT_ADDR = 0x3e

# Set up I2C bus for LCD
try:
    import smbus
    import RPi.GPIO as GPIO
    rev = GPIO.RPI_REVISION
    bus = smbus.SMBus(1) if rev in [2, 3] else smbus.SMBus(0)
except Exception as e:
    print(f"Error initializing I2C: {e}")
    sys.exit(1)

# Initialize E-Ink display
try:
    epd = epd2in13b.EPD()
    epd.init()
    print("E-Ink display initialized")
    # Define image dimensions based on the 2.13" display resolution
    E_INK_WIDTH = 104
    E_INK_HEIGHT = 212 
    # Create image buffers for black and red layers
    black_image = Image.new('1', (E_INK_WIDTH, E_INK_HEIGHT), 255)
    red_image = Image.new('1', (E_INK_WIDTH, E_INK_HEIGHT), 255)
    # Create drawing objects
    draw_black = ImageDraw.Draw(black_image)
    draw_red = ImageDraw.Draw(red_image)
    # Load fonts
    font_small = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 12)
    font_medium = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 16)
    font_large = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 20)
except Exception as e:
    print(f"Error initializing E-Ink display: {e}")
    # Continue even if e-ink fails

# -------- LCD FUNCTIONS --------
def setRGB(r, g, b):
    try:
        bus.write_byte_data(DISPLAY_RGB_ADDR, 0x04, 0x15)
        bus.write_byte_data(DISPLAY_RGB_ADDR, 0x06, r)
        bus.write_byte_data(DISPLAY_RGB_ADDR, 0x07, g)
        bus.write_byte_data(DISPLAY_RGB_ADDR, 0x08, b)
    except Exception as e:
        print("Wave Your Hand")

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

# -------- E-INK DISPLAY FUNCTIONS --------
def clear_eink():
    try:
        epd.Clear()
    except Exception as e:
        print(f"Error clearing E-Ink display: {e}")

def update_weather_on_eink(weather_data):
    try:
        # Clear images
        draw_black.rectangle((0, 0, E_INK_WIDTH, E_INK_HEIGHT), fill=255)
        draw_red.rectangle((0, 0, E_INK_WIDTH, E_INK_HEIGHT), fill=255)
        
        # Draw header
        draw_black.rectangle((0, 0, E_INK_WIDTH, 30), fill=0)
        draw_black.text((5, 5), "WEATHER", font=font_large, fill=255)
        
        if weather_data:
            # Draw city name
            draw_black.text((5, 40), f"Location:", font=font_medium, fill=0)
            draw_black.text((5, 60), f"{weather_data['city']}", font=font_large, fill=0)
            
            # Draw temperature with color coding
            temp = weather_data['temp']
            draw_black.text((5, 95), "Temperature:", font=font_medium, fill=0)
            
            # Choose color for temperature display based on temp value
            if temp < 10:
                # Cold - blue (shown as black on e-ink)
                draw_black.text((5, 115), f"{temp}°C", font=font_large, fill=0)
                draw_black.text((5, 145), "COLD", font=font_medium, fill=0)
            elif temp < 20:
                # Mild - black
                draw_black.text((5, 115), f"{temp}°C", font=font_large, fill=0)
                draw_black.text((5, 145), "MILD", font=font_medium, fill=0)
            else:
                # Hot - red
                draw_red.text((5, 115), f"{temp}°C", font=font_large, fill=0)
                draw_red.text((5, 145), "HOT", font=font_medium, fill=0)
            
            # Draw time of update
            draw_black.text((5, E_INK_HEIGHT - 20), f"Updated: {time.strftime('%H:%M')}", font=font_small, fill=0)
        else:
            # Display error message if weather data is not available
            draw_red.text((5, 80), "Weather data", font=font_large, fill=0)
            draw_red.text((5, 110), "unavailable", font=font_large, fill=0)
            draw_black.text((5, 150), "Check network", font=font_medium, fill=0)
            draw_black.text((5, 170), "connection", font=font_medium, fill=0)
        
        # Update the display
        epd.display(epd.getbuffer(black_image), epd.getbuffer(red_image))
        
    except Exception as e:
        print(f"Error updating E-Ink display: {e}")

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

# -------- LCD DISPLAY HELPERS --------
def show_welcome_on_lcd():
    setRGB(255, 255, 255)  # White backlight
    setText("Welcome to\nClockwise!")

def show_motion_detected_on_lcd():
    setRGB(0, 255, 0)  # Green backlight
    setText("Motion Detected\nUpdating Weather")

def show_alarm_on_lcd():
    setRGB(255, 0, 0)  # Red backlight
    setText("ALARM ACTIVE\nWave to stop")

# -------- BUZZER ALARM FUNCTION --------
def alarm_buzzer(buzzer=8, motionSensor=5):
    grovepi.pinMode(buzzer, "OUTPUT")
    grovepi.pinMode(motionSensor, "INPUT")

    # Show alarm message on LCD
    show_alarm_on_lcd()

    print("Buzzer active: waiting for motion to disable it.")
    try:
        while True:
            motion = grovepi.digitalRead(motionSensor)
            if motion == 1:
                grovepi.digitalWrite(buzzer, 0)
                print("Motion detected! Buzzer OFF.")
                setRGB(0, 255, 0)  # Green
                setText("ALARM STOPPED")
                time.sleep(2)
                show_welcome_on_lcd()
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
def main_loop(motion_pin=5, buzzer_pin=8):
    grovepi.pinMode(motion_pin, "INPUT")
    
    # Clear e-ink and show initial weather
    try:
        clear_eink()
        weather_data = get_cardiff_weather()
        update_weather_on_eink(weather_data)
    except Exception as e:
        print(f"Initial E-Ink update error: {e}")
    
    # Show welcome on LCD
    show_welcome_on_lcd()
    
    # Track when weather was last updated
    last_weather_update = time.time()
    
    while True:
        try:
            # Check for motion
            motion = grovepi.digitalRead(motion_pin)
            if motion == 1:
                print("Motion detected.")
                show_motion_detected_on_lcd()
                
                # Update weather on e-ink when motion is detected 
                weather_data = get_cardiff_weather()
                update_weather_on_eink(weather_data)
                last_weather_update = time.time()
                
                # Wait for motion to stop
                while grovepi.digitalRead(motion_pin) == 1:
                    time.sleep(0.1)
                
                # After motion stops, show welcome message again on LCD
                time.sleep(3)  # Display motion message for 3 seconds
                show_welcome_on_lcd()
            
            # Check if we should update weather (every 30 minutes)
            if time.time() - last_weather_update > 1800:
                print("Periodic weather update")
                weather_data = get_cardiff_weather()
                update_weather_on_eink(weather_data)
                last_weather_update = time.time()
            
            time.sleep(0.2)

        except KeyboardInterrupt:
            print("Stopped by user.")
            break
        except IOError:
            print("Sensor read error")
        except Exception as e:
            print(f"Main loop error: {e}")
            time.sleep(5)  # Wait a bit before continuing

# -------- RUN SCRIPT --------
if __name__ == "__main__":
    try:
        main_loop()
    except Exception as e:
        print(f"Program error: {e}")
    
    # To test the alarm, uncomment: