# light.py 
from microbit import i2c, sleep
import time

class Sensor:
    STATE_IDLE = 0
    STATE_WAIT = 1
    
    def __init__(self):
        self.addr = 0x23
        self.state = self.STATE_IDLE
        self.start_time = 0
        self.lux_cache = 0
        self.power_down() # 上电默认关机

    def power_down(self):
        try:
            i2c.write(self.addr, bytes([0x00])) 
        except: pass

    def start(self):
        if self.state == self.STATE_IDLE:
            try:
                i2c.write(self.addr, bytes([0x01])) # Power On
                i2c.write(self.addr, bytes([0x20])) # One Time High Res
                self.start_time = time.ticks_ms()
                self.state = self.STATE_WAIT
            except:
                pass

    def tick(self):
        if self.state == self.STATE_WAIT:
            # 等待 150ms 读取数据
            if time.ticks_diff(time.ticks_ms(), self.start_time) > 150:
                try:
                    # 数据传输以2字节形式进行 防止数据过大 High byte 8位在前 Low byte 8位在后
                    data = i2c.read(self.addr, 2)
                    val = (data[0] << 8) | data[1]
                    self.lux_cache = int(val / 1.2)
                    self.power_down() # 读完立刻断电，极致省电
                except:
                    pass
                self.state = self.STATE_IDLE

    def read(self):
        return self.lux_cache