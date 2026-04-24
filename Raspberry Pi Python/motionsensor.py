import time
import grovepi

# ——— CONFIG ———
buzzer        = 8   # Grove port D8
motionSensor  = 5   # Grove port D5

# ——— SETUP ———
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