import time
import grovepi

# 1. Define ports
buzzer = 8
button = 4

# 2. Configure pin modes
grovepi.pinMode(buzzer, "OUTPUT")
grovepi.pinMode(button, "INPUT")  # button wired between D4 and GND

print("Buzzer will toggle on/off every second.")
print("Press the button on D4 to stop the buzzer permanently.\n")

try:
    while True:
        # read button (1 when pressed on GrovePi)
        try:
            btn_state = grovepi.digitalRead(button)
        except IOError:
            print("Button read error, retrying…")
            continue

        if btn_state == 1:
            # button pressed → turn buzzer off and exit loop
            grovepi.digitalWrite(buzzer, 0)
            print("Button pressed! Buzzer OFF. Exiting loop.")
            break

        # button not pressed → continue toggling buzzer
        grovepi.digitalWrite(buzzer, 1)
        print("Buzzer ON")
        time.sleep(1)

        grovepi.digitalWrite(buzzer, 0)
        print("Buzzer OFF")
        time.sleep(1)

except KeyboardInterrupt:
    print("Interrupted by user.")

finally:
    # ensure buzzer is off on exit
    grovepi.digitalWrite(buzzer, 0)
    print("Cleanup complete, buzzer OFF.")
