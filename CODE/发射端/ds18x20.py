import time

class DS18X20:
    def __init__(self, onewire):
        self.onewire = onewire
        self.buf = bytearray(9)

    def scan(self):
        return [rom for rom in self.onewire.scan() if rom[0] == 0x10 or rom[0] == 0x28]

    def convert_temp(self):
        self.onewire.reset()
        self.onewire.write_byte(0xcc)
        self.onewire.write_byte(0x44)

    def read_scratch(self, rom):
        self.onewire.select_rom(rom)
        self.onewire.write_byte(0xbe)
        for i in range(9):
            self.buf[i] = self.onewire.read_byte()
        return self.buf

    def write_scratch(self, rom, buf):
        self.onewire.select_rom(rom)
        self.onewire.write_byte(0x4e)
        self.onewire.write_byte(buf[0])
        self.onewire.write_byte(buf[1])
        self.onewire.write_byte(buf[2])

    def read_temp(self, rom):
        buf = self.read_scratch(rom)
        if rom[0] == 0x10:
            if buf[1] & 0x80:
                buf[1] = -buf[1]
            t = buf[0] >> 1 | buf[1] << 7
            t = t - 0.25 + (buf[7] - buf[6]) / buf[7]
        else:
            t = buf[1] << 8 | buf[0]
            if t & 0x8000:
                t = -((t ^ 0xffff) + 1)
            t = t / 16
        return t