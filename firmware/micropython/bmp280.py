"""Driver mínimo do BMP280 (I2C) para MicroPython. Compensação em inteiros (fórmulas do datasheet Bosch)."""
import struct
import time

_CHIP_IDS = (0x56, 0x57, 0x58)  # BMP280 (0x60 seria BME280, que é outro sensor)


class BMP280:
    def __init__(self, i2c, addr=0x76):
        self.i2c = i2c
        self.addr = addr
        chip = i2c.readfrom_mem(addr, 0xD0, 1)[0]
        if chip not in _CHIP_IDS:
            raise OSError("BMP280 nao encontrado (chip id 0x%02x)" % chip)
        self._read_calibration()
        i2c.writeto_mem(addr, 0xE0, b"\xB6")  # reset
        time.sleep_ms(10)
        i2c.writeto_mem(addr, 0xF5, bytes([(0b101 << 5) | (0b010 << 2)]))  # standby 1 s, filtro IIR x4
        i2c.writeto_mem(addr, 0xF4, bytes([(0b010 << 5) | (0b101 << 2) | 0b11]))  # T x2, P x16, modo normal
        time.sleep_ms(50)

    def _read_calibration(self):
        raw = self.i2c.readfrom_mem(self.addr, 0x88, 24)
        (self.t1, self.t2, self.t3, self.p1, self.p2, self.p3, self.p4, self.p5, self.p6, self.p7,
         self.p8, self.p9) = struct.unpack("<HhhHhhhhhhhh", raw)

    def read(self):
        """Devolve (temperatura em °C, pressão em hPa)."""
        d = self.i2c.readfrom_mem(self.addr, 0xF7, 6)
        adc_p = (d[0] << 12) | (d[1] << 4) | (d[2] >> 4)
        adc_t = (d[3] << 12) | (d[4] << 4) | (d[5] >> 4)
        return self.compensate(adc_t, adc_p)

    def compensate(self, adc_t, adc_p):
        var1 = (((adc_t >> 3) - (self.t1 << 1)) * self.t2) >> 11
        var2 = (((((adc_t >> 4) - self.t1) * ((adc_t >> 4) - self.t1)) >> 12) * self.t3) >> 14
        t_fine = var1 + var2
        temp_c = ((t_fine * 5 + 128) >> 8) / 100

        var1 = t_fine - 128000
        var2 = var1 * var1 * self.p6
        var2 = var2 + ((var1 * self.p5) << 17)
        var2 = var2 + (self.p4 << 35)
        var1 = ((var1 * var1 * self.p3) >> 8) + ((var1 * self.p2) << 12)
        var1 = (((1 << 47) + var1) * self.p1) >> 33
        if var1 == 0:
            raise OSError("BMP280: calibracao invalida")
        p = 1048576 - adc_p
        p = (((p << 31) - var2) * 3125) // var1
        var1 = (self.p9 * (p >> 13) * (p >> 13)) >> 25
        var2 = (self.p8 * p) >> 19
        p = ((p + var1 + var2) >> 8) + (self.p7 << 4)
        return temp_c, (p / 256) / 100  # Pa (Q24.8) -> hPa
