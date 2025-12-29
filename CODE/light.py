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
        
        # 上电先“阻塞”测一次，防止开机拿到0
        try:
            i2c.write(self.addr, bytes([0x20]))
            sleep(180)
            data = i2c.read(self.addr, 2)
            val = (data[0] << 8) | data[1]
            self.lux_cache = int(val / 1.2)
        except:
            pass

    def start(self):
        """
        [新功能] 由主程序手动调用，发起一次测量
        """
        # 只有空闲时才接新单子，防止重复触发
        if self.state == self.STATE_IDLE:
            try:
                i2c.write(self.addr, bytes([0x20]))
                self.start_time = time.ticks_ms()
                self.state = self.STATE_WAIT
            except:
                pass

    def tick(self):
        """
        [后台引擎] 负责检查时间到了没
        """
        if self.state == self.STATE_WAIT:
            # 检查是否过了 150ms
            if time.ticks_diff(time.ticks_ms(), self.start_time) > 150:
                try:
                    # 数据传输以2字节形式进行 防止数据过大 High byte 8位在前 Low byte 8位在后
                    data = i2c.read(self.addr, 2)
                    val = (data[0] << 8) | data[1]
                    self.lux_cache = int(val / 1.2)
                except:
                    pass
                # 测完收工，回到空闲状态，等待下一次 main 来 start
                self.state = self.STATE_IDLE

    def read(self):
        # 永远秒回最新的缓存值
        return self.lux_cache