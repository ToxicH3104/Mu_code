# temp.py (DS18B20 Manual Trigger)
from microbit import pin1
import onewire
import ds18x20
import time

class Sensor:
    STATE_IDLE = 0
    STATE_WAIT = 1

    def __init__(self):
        self.pin = pin1
        self.roms = []
        self.state = self.STATE_IDLE
        self.start_time = 0
        self.temp_cache = 0.0
        
        try:
            self.ow = onewire.OneWire(self.pin)
            self.ds = ds18x20.DS18X20(self.ow)
            self.scan()
        except:
            pass

    def scan(self):
        try:
            self.roms = self.ds.scan()
        except:
            self.roms = []

    def start(self):
        """
        [新功能] 发起一次温度转换
        """
        if not self.roms:
            self.scan()
            return

        if self.state == self.STATE_IDLE:
            try:
                self.ds.convert_temp()
                self.start_time = time.ticks_ms()
                self.state = self.STATE_WAIT
            except:
                pass

    def tick(self):
        """
        [后台引擎] 等待 750ms
        """
        if self.state == self.STATE_WAIT:
            if time.ticks_diff(time.ticks_ms(), self.start_time) > 750:
                try:
                    t = self.ds.read_temp(self.roms[0])
                    self.temp_cache = t
                except:
                    pass
                self.state = self.STATE_IDLE

    def read(self):
        return self.temp_cache