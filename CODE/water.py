# water.py 
from microbit import pin2

class Sensor:
    def __init__(self):
        self.pin = pin2

    def read(self):
        # 数值越小 = 越湿
        return self.pin.read_analog()