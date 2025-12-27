# light.py
from microbit import i2c, sleep

class Sensor:
    def __init__(self):
        self.addr = 0x23

    def read(self):
        try:
            # 发送 0x20 单次，高精度
            i2c.write(self.addr, bytes([0x20]))
            
            # 阻塞 150ms
            sleep(150)
            
            # 数据传输以2字节形式进行 防止数据过大 High byte 8位在前 Low byte 8位在后
            data = i2c.read(self.addr, 2)
            val = (data[0] << 8) | data[1]
            return int(val / 1.2)
            
        except OSError:
            return -1