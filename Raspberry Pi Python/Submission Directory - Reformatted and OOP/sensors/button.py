import grovepi
import time

BUTTON = 3

class Button:
    def __init__(self):
        grovepi.pinMode(BUTTON, "INPUT")
        self.last_press_time = 0
        self.debounce_delay = 0.3
    
    def is_pressed(self):
        """Returns True if button is pressed (with debounce)"""
        try:
            current_state = not grovepi.digitalRead(BUTTON)
            current_time = time.time()
            
            if current_state and (current_time - self.last_press_time) > self.debounce_delay:
                self.last_press_time = current_time
                return True
            return False
        except Exception as e:
            print(f"Button error: {e}")
            return False