import grovepi

SOUND_PORT = 0
SOUND_THRESHOLD = 200
MIN_EVENT_DURATION = 2

class SoundSensor:
    def __init__(self):
        self.port = SOUND_PORT
        self.current_event = None
    
    def read_raw(self):
        """Return immediate sound level reading"""
        try:
            return grovepi.analogRead(self.port)
        except Exception as e:
            print(f"Sound sensor error: {e}")
            return 0
    
    def detect_event(self):
        """
        Returns event dict if sound threshold was exceeded for minimum duration,
        otherwise returns None.
        """
        sound_level = self.read_raw()
        
        if sound_level > SOUND_THRESHOLD:
            if not self.current_event:
                self.current_event = {
                    'start_time': time.time(),
                    'max_level': sound_level
                }
            elif sound_level > self.current_event['max_level']:
                self.current_event['max_level'] = sound_level
        else:
            if self.current_event:
                duration = time.time() - self.current_event['start_time']
                if duration >= MIN_EVENT_DURATION:
                    event = {
                        'duration': duration,
                        'max_level': self.current_event['max_level']
                    }
                    self.current_event = None
                    return event
                self.current_event = None
        return None