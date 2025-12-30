import time
from microbit import pin0

class OneWire:
    def __init__(self, pin):
        self.pin = pin
        self.pin.write_digital(1)

    def reset(self):
        self.pin.write_digital(0)
        time.sleep_us(480)
        self.pin.write_digital(1)
        time.sleep_us(60)
        status = not self.pin.read_digital()
        time.sleep_us(420)
        return status

    def write_bit(self, value):
        self.pin.write_digital(0)
        if value:
            time.sleep_us(1)
            self.pin.write_digital(1)
            time.sleep_us(60)
        else:
            time.sleep_us(60)
            self.pin.write_digital(1)
            time.sleep_us(1)

    def read_bit(self):
        self.pin.write_digital(0)
        time.sleep_us(1)
        self.pin.write_digital(1)
        time.sleep_us(15)
        value = self.pin.read_digital()
        time.sleep_us(45)
        return value

    def write_byte(self, value):
        for i in range(8):
            self.write_bit(value & 1)
            value >>= 1

    def read_byte(self):
        value = 0
        for i in range(8):
            if self.read_bit():
                value |= 1 << i
        return value

    def select_rom(self, rom):
        self.reset()
        self.write_byte(0x55)
        for i in range(8):
            self.write_byte(rom[i])

    def scan(self):
        devices = []
        diff = 65
        rom = False
        for i in range(0xff):
            rom, diff = self._search_rom(rom, diff)
            if rom:
                devices += [rom]
            if diff == 0:
                break
        return devices

    def _search_rom(self, l_rom, diff):
        if not self.reset():
            return None, 0
        self.write_byte(0xF0)
        if not l_rom:
            l_rom = bytearray(8)
        rom = bytearray(8)
        next_diff = 0
        b_range = 64
        x = 0
        i = 0
        while i < 64:
            b_range -= 1
            if diff > b_range:
                b = (l_rom[i >> 3] >> (i & 7)) & 1
            else:
                b = 2
            
            # read 2 bits
            bit0 = self.read_bit()
            bit1 = self.read_bit()

            if bit0 and bit1:
                return None, 0
            if not bit0 and not bit1:
                if diff == b_range or (b and diff != b_range):
                    b = 1
                    next_diff = b_range
                else:
                    b = 0
            elif not bit0:
                b = 0
            else:
                b = 1
            
            self.write_bit(b)
            if b:
                rom[i >> 3] |= 1 << (i & 7)
            i += 1
        return rom, next_diff