# dht11.py
from microbit import pin14, sleep
from machine import time_pulse_us, disable_irq, enable_irq

class Sensor:
    def __init__(self):
        self.pin = pin14
        self.last_temp = 0
        self.last_hum = 0

    def read(self):
        # 唤醒
        self.pin.write_digital(1)
        sleep(1)
        self.pin.write_digital(0)
        sleep(25)
        self.pin.write_digital(1)
        self.pin.set_pull(self.pin.PULL_UP)
        
        irq_state = disable_irq()
        
        try:
            data = []
            for i in range(40):
                val = time_pulse_us(self.pin, 1, 200)
                if val > 60:
                    data.append(1)
                else:
                    data.append(0)
            
            enable_irq(irq_state)
            
            # 校验
            if len(data) == 40:
                h_i = self._bits_to_byte(data[0:8])
                h_d = self._bits_to_byte(data[8:16])
                t_i = self._bits_to_byte(data[16:24])
                t_d = self._bits_to_byte(data[24:32])
                check = self._bits_to_byte(data[32:40])
                
                if (h_i + h_d + t_i + t_d) & 0xFF == check:
                    if h_i != 0:
                        self.last_temp = t_i
                        self.last_hum = h_i
                        return t_i, h_i
        except:
            enable_irq(irq_state)
        
        # 失败返回 0,0
        return 0, 0

    def _bits_to_byte(self, bits):
        byte = 0
        for b in bits:
            byte = (byte << 1) | b
        return byte