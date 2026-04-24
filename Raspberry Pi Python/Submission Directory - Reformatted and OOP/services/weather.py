import requests
import time

WEATHER_UPDATE_INTERVAL = 1800
WEATHER_COORDS = (51.48, -3.18) # cardiff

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

class WeatherService:
    def __init__(self):
        self.last_update = 0
        self.current_weather = None
        
    def get_weather_data(self):
        try:
            if time.time() - self.last_update < WEATHER_UPDATE_INTERVAL:
                return self.current_weather
                
            lat, lon = WEATHER_COORDS
            url = f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}&current=temperature_2m,weathercode"
            response = requests.get(url, timeout=10)
            data = response.json()
            
            temp = data["current"]["temperature_2m"]
            code = data["current"]["weathercode"]
            description = WEATHER_CODES.get(code, "unknown")
            
            self.current_weather = {
                "city": "Cardiff",
                "temp": temp,
                "description": description,
                "weather_code": code
            }
            self.last_update = time.time()
            return self.current_weather
        except Exception as e:
            print(f"Weather API error: {e}")
            return None