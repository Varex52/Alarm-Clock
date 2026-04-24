import smbus
import time
from config import DISPLAY_RGB_ADDR, DISPLAY_TEXT_ADDR

bus = smbus.SMBus(1)

class LCDDisplay:
    def __init__(self):
        self.setRGB(0, 128, 255)
        
    def setRGB(self, r, g, b):
        bus.write_byte_data(DISPLAY_RGB_ADDR,0,0)
        bus.write_byte_data(DISPLAY_RGB_ADDR,1,0)
        bus.write_byte_data(DISPLAY_RGB_ADDR,0x08,0xaa)
        bus.write_byte_data(DISPLAY_RGB_ADDR,4,r)
        bus.write_byte_data(DISPLAY_RGB_ADDR,3,g)
        bus.write_byte_data(DISPLAY_RGB_ADDR,2,b)
        
    def textCommand(self, cmd):
        try:
            bus.write_byte_data(DISPLAY_TEXT_ADDR, 0x80, cmd)
        except Exception as e:
            print(f"Command error: {e}")

    def setText(self, text):
        try:
            self.textCommand(0x01)
            time.sleep(0.05)
            self.textCommand(0x08 | 0x04)
            self.textCommand(0x28)
            time.sleep(0.05)
            
            count = 0
            row = 0
            for c in text:
                if c == '\n' or count == 16:
                    count = 0
                    row += 1
                    if row == 2:
                        break
                    self.textCommand(0xc0)
                    if c == '\n':
                        continue
                count += 1
                bus.write_byte_data(DISPLAY_TEXT_ADDR, 0x40, ord(c))
        except Exception as e:
            print(f"Text display error: {e}")