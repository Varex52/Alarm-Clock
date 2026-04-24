import requests
import serial
import time
import json
from enum import Enum

# Configuration
API_KEY = "your_openweathermap_api_key"  # Get from https://openweathermap.org/
CITY = "London"
COUNTRY_CODE = "UK"
ARDUINO_PORT = "/dev/ttyACM0"  # Change to your Arduino's port
BAUDRATE = 115200

class WeatherIcon(Enum):
    SUNNY = 0
    CLOUDY = 1
    PARTLY_CLOUDY = 2
    RAINY = 3
    THUNDERSTORM = 4
    SNOWY = 5
    FOGGY = 6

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

def determine_weather_icon(weather_data):
    if not weather_data:
        return WeatherIcon.CLOUDY.value  # Default if API fails
    
    weather_id = weather_data["weather"][0]["id"]
    
    # Map weather codes to our icons
    if 200 <= weather_id < 300:  # Thunderstorm
        return WeatherIcon.THUNDERSTORM.value
    elif 300 <= weather_id < 400:  # Drizzle
        return WeatherIcon.RAINY.value
    elif 500 <= weather_id < 600:  # Rain
        return WeatherIcon.RAINY.value
    elif 600 <= weather_id < 700:  # Snow
        return WeatherIcon.SNOWY.value
    elif 700 <= weather_id < 800:  # Atmosphere (fog, mist, etc.)
        return WeatherIcon.FOGGY.value
    elif weather_id == 800:  # Clear
        return WeatherIcon.SUNNY.value
    elif weather_id == 801:  # Few clouds
        return WeatherIcon.PARTLY_CLOUDY.value
    else:
        return WeatherIcon.CLOUDY.value  # Default

def send_to_arduino(weather_icon):
    try:
        ser = serial.Serial(ARDUINO_PORT, BAUDRATE, timeout=1)
        time.sleep(2)  # Wait for connection
        
        data = {"weather_icon": weather_icon}
        ser.write((json.dumps(data) + "\n").encode('utf-8'))
        print(f"Sent to Arduino: {data}")
        
        # Wait for acknowledgment
        while ser.in_waiting < 1:
            time.sleep(0.1)
        response = ser.readline().decode('utf-8').strip()
        print(f"Arduino response: {response}")
        
        ser.close()
    except serial.SerialException as e:
        print(f"Serial communication error: {e}")

def main():
    weather_data = get_cardiff_weather()
    if weather_data:
        print(f"Current weather in {CITY}: {weather_data['weather'][0]['description']}")
        print(f"Temperature: {weather_data['main']['temp']}°C")
        
        weather_icon = determine_weather_icon(weather_data)
        send_to_arduino(weather_icon)

if __name__ == "__main__":
    main()
   