# Micro:bit Distributed Environmental Monitoring System: Full Development Record

The code in this repository is the improved Level 5 version; this document describes the earlier DHT11 version.

## Repository Files

| Path | Description |
| :--- | :--- |
| [`CODE/发射端/main.py`](CODE/发射端/main.py) | Transmitter main program: scheduling, change detection, radio transmission, OLED display |
| [`CODE/发射端/light.py`](CODE/发射端/light.py) | BH1750 light sensor driver |
| [`CODE/发射端/temp.py`](CODE/发射端/temp.py) | DS18B20 temperature reading; depends on `onewire.py` and `ds18x20.py` |
| [`CODE/发射端/onewire.py`](CODE/发射端/onewire.py) | 1-Wire bus driver |
| [`CODE/发射端/ds18x20.py`](CODE/发射端/ds18x20.py) | DS18x20-series driver |
| [`CODE/发射端/water.py`](CODE/发射端/water.py) | Rain sensor reading |
| [`CODE/发射端/ssd1306.py`](CODE/发射端/ssd1306.py) | OLED display driver |
| [`CODE/发射端/dht11.py`](CODE/发射端/dht11.py) | DHT11 driver; used by the old version, the current `main.py` no longer calls it |
| [`CODE/接受和绘图/main.py`](CODE/接受和绘图/main.py) | Receiver Micro:bit program: receives radio packets, de-duplicates, outputs over serial |
| [`CODE/接受和绘图/monitor.py`](CODE/接受和绘图/monitor.py) | PC-side real-time plotting; set `COM_PORT` to your own serial port before running |
| [`Fig_Out/Figure_1.png`](Fig_Out/Figure_1.png) | Monitoring curve screenshot |
| [`Fig_Out/image.png`](Fig_Out/image.png) | Standby current comparison across versions |
| [`Fig_Out/gear-model.svg`](Fig_Out/gear-model.svg) | Gear model diagram |

## Abstract

> This project builds a low-power distributed environmental monitoring system based on the **Micro:bit V2** (it is really just a small course project).

The development went through two distinct but closely linked phases:

1. **The Hardware Purgatory**: voltage conflicts, signal interference and 1-Wire timing anomalies. Brute-force trial and error (very brute force) revealed the common-ground problem and the P0 pin trap.
2. **The Software Renaissance**: dropping blocking programming, I introduced a non-blocking scheduling architecture called the **"Gear Model"** (the metaphor may be a stretch, but it was my inspiration at the time — I am not a mechanical engineer), balancing 10Hz fast response with 0.5Hz sensor protection.

---

## Part 1: Hardware Debugging

**— How we burned up sensors and learned to read schematics**

### 1.1 Project Goal and Hardware Selection

Our goal was to build a weather-station node that monitors **temperature, humidity, light and rain**, and sends data back over Radio.

| Module | Part | Why we chose it |
| :--- | :--- | :--- |
| **Controller** | Micro:bit V2.0 | Rich on-board resources, supports MicroPython. |
| **Temperature and humidity** | DHT11 | Low cost, but its strict timing is the biggest challenge. |
| **Rain** | MH-RD | Analog voltage output, simple and intuitive. |
| **Light** | BH1750 (I2C) | Outputs Lux directly; more accurate than a photoresistor. |
| **Display** | SSD1306 OLED | I2C interface, enough for several lines of text. |
| **Power** | Li-ion battery / power bank | Portable, but introduced the complexity of multiple voltage domains. |

### 1.2 DHT11's "Silence" and "Garbage": First-use Problems with the Temperature/Humidity Sensor

#### 1.2.1 Choosing the Supply Voltage

The datasheet says the DHT11 wants **3.5V - 5.5V**, while the Micro:bit logic level is **3.3V**. We tried two options and neither worked:

* **Attempt A (3.3V supply):** failed. Wire losses left the actual voltage too low to drive the sensor.
* **Attempt B (5V from a power bank):** the reading was still 0.

**After digging deeper we found the cause — no common ground.**

The Micro:bit was powered over USB from the computer, the sensor from a power bank. Their GND potentials differed, so the signal could not be recognised.

**Fix:** jumper the GND rails on both sides of the breadboard together so the whole system shares one ground reference.

#### 1.2.2 The Strange "660" Reading and Floating Pins

While debugging the rain sensor, the serial monitor got stuck near **660 (about 2.1V)**. After ruling out other variables and asking an AI:

> **Truth: floating pin.**
> Micro:bit ADC pins have very high input impedance. When a pin is unconnected it acts like an antenna, picking up electromagnetic interference or leakage current, and the reading drifts to mid-scale.

Once I understood this, whenever I read "660" I knew — **the physical connection is broken**.

#### 1.2.3 The Micro:bit V2 P0 Pin Trap

For easier wiring I once connected the DHT11 to **P0**, and it never read any data.

* **Cause:** on V2, **P0 is shared with the piezo buzzer**.
* **Why:** the buzzer circuit forms a **low-pass filter** that eats the fast rising edges of the DHT11 signal, distorting the waveform.

**P0 is a no-go zone for fast digital sensors.**

### 1.3 What Hardware Debugging Taught Us

1. **P0 is a no-go zone:** never put timing-sensitive devices (DHT11, WS2812) on P0.
2. **Common ground:** multi-supply systems must physically share ground.
3. **Floating pins:** if you read a strange fixed value (like 660), check the wiring first, not the code.

---

## Part 2: Software Design

**— The "Gear Model" and an energy-saving architecture**

### 2.1 Requirements

We needed to satisfy all of these at the same time:

1. **Fast response:** OLED feedback latency < 0.1 seconds (10Hz).
2. **Sensor protection:** DHT11 sampling rate < 1Hz (avoid self-heating and lock-ups).
3. **System energy saving:** automatically turn off the OLED after 2 seconds of inactivity; when values do not change, do not transmit radio and do not refresh the OLED.

A plain `sleep(2000)` would make the system sluggish and unable to reach the sampling rate; running at full speed would waste sensor power and could even kill the sensor.

### 2.2 Core Architecture: the "Gear Model"

I came up with a non-blocking time-slice scheduling architecture. Treat the main `while True` loop as a fast-spinning **drive shaft**, and each module as a **gear** with a different transmission ratio.

* ⚙️ **Drive shaft (10Hz):** the power source, spinning at full speed, watching for events.
* ⚙️ **Small gear (light/rain, 1:1):** measured once per shaft turn — **zero delay**.
* ⚙️ **Big gear (DHT11, 1:20):** engages every 2000ms to protect the slow sensor.
* ⚙️ **Delayed clutch gear (OLED):** triggers on a countdown, then leaves immediately.
* ⚙️ **Independent background gear (heartbeat LED, 1:30):** blinks every 3000ms to show the system is alive.

### 2.3 Code Walkthrough

```python
# Timer initialisation
now = 0                # general gear
last_dht_time = 0      # DHT11 gear
last_heartbeat = 0     # heartbeat gear
oled_off_time = 0      # display-off countdown
is_oled_on = False

while True:
        try:
            now = running_time()
        
            # Fast gears (every turn): light and rain
            lux_val = my_light.read()
            rain_val = my_water.read()
        
            # Slow gear (every 2000ms): DHT11
            if now - last_dht_time > 2000:
                t, h = my_dht.read()
                # Only update the cache on a valid reading; otherwise keep the
                # previous value, falling back to the on-board temperature
                if t != 0 or h != 0:
                    current_temp = t
                    current_hum = h
                elif current_temp == 0:
                    current_temp = temperature()
            
                last_dht_time = now # reset the timer
        
            temp = current_temp
            hum = current_hum

            # Change-detection gears
            change_lux  = abs(lux_val - last_lux) > TH_LUX
            change_rain = abs(rain_val - last_rain) > TH_RAIN
            change_temp = abs(temp - last_temp) > TH_TEMP
            change_hum  = abs(hum - last_hum) > TH_HUM
        
            # Send if anything changed
            if change_lux or change_rain or change_temp or change_hum:
            
                # Pack the message
                # Send three times to make sure it is received
                # Wake the OLED
                ...
                # Schedule display-off in 2 seconds
                oled_off_time = now + 2000
                is_oled_on = True
                # Update the baseline values

            # OLED auto-off gear (off after 2 seconds without change)
            if is_oled_on and now > oled_off_time:
                oled.fill(0)
                oled.show()
                set_oled_power(oled, False)
                is_oled_on = False
        
            # Heartbeat gear (every 3000ms)
            if now - last_heartbeat > 3000:
                display.on()
                display.set_pixel(2, 2, 5) 
                sleep(100)
                display.clear()
                display.off()
                last_heartbeat = now
        
            # Main loop delay
            sleep(500)
```

The diagram is below (drawn by Claude; gear sizes are not to scale):

![Gear model diagram](Fig_Out/gear-model.svg)

### 2.4 Energy-Saving Analysis and Engineering Value

With this architecture we achieved true **on-demand computing**:

* **Radio saving:** only transmits when the environment changes; between events the radio is idle and draws very little power. This also greatly reduces radio-channel congestion.
* **Display saving:** the OLED lights up only during interaction; it is black/sleeping more than 50% of the time in the demo and 90% in real use, extending screen life and battery runtime.
* **Sensor saving:** the DHT11 runs at a low frequency, avoiding wasted power and self-heating.

> This architecture is not only for the Micro:bit; it is also a useful reference for other single-threaded, resource-constrained embedded systems.

---

## Part 3: Final Result and System Status

After the hardware and software refactoring, the system now runs reliably for the demo.

### 3.1 Hardware Connections

> [!TIP]
> Our final wiring avoids every known hardware trap:

* **P1**: **DHT11 Data** (5V supply + common ground) — avoids the P0 buzzer interference and uses 5V for stronger drive.
* **P2**: **Rain sensor AO** (5V supply + common ground) — uses the spare analog pin; the Micro:bit ADC can only read 3.3V, but that is enough to tell "dry" from "wet" in a demo.
* **P19/P20**: **I2C bus** (OLED + BH1750) — standard I2C, devices in parallel.
* **P0**: **unconnected** (no sensor).

### 3.2 Software List

* `main.py`: the core scheduler implementing the Gear Model.
* `dht11.py`: a strict driver with checksum validation for reliable data.
* `light.py`: a power-saving driver using 0x20 one-shot measurement mode.
* `water.py`: a basic analog-read driver.
* `ssd1306.py`: a display driver with a compatibility layer and built-in font, fixing garbled and upside-down output.

---

## Part 4: Future Work

The system already runs reliably, but there is still room to improve **extreme energy efficiency** and **sensor lifetime**.

### The Ultimate Sensor Power Solution: GPIO Dynamic Power

#### Current Pain Points

The current rain sensor (MH-RD) uses a **permanent 5V supply**.

* **Power:** as a resistive load, it draws current the whole time it is connected.
* **Lifetime:** worst of all is **electrochemical corrosion**. With water on the sensing pad and power continuously applied, it forms a tiny electrolytic cell that accelerates oxidation and flaking of the gold-finger coating.

#### Proposed Solution

We plan to add a **GPIO dynamic power** mechanism.

> [!NOTE]
> **Principle and flow:**
> Use a spare Micro:bit GPIO pin (e.g. P8) as the positive supply, instead of connecting to the power rail.
>
> 1. **Normally:** P8 outputs **low (0V)**. The sensor is unpowered, power draw is 0, and electrochemistry stops completely.
> 2. **At the moment of sampling:**
>    * `pin8.write_digital(1)` (power on)
>    * `sleep(10)` (wait for the electric field to settle)
>    * `val = pin2.read_analog()` (read the data)
>    * `pin8.write_digital(0)` (power off)

**Expected gains:**

* Sensor power reduced by **99%** (from 24 hours of draw to a few seconds a day).
* Probe lifetime extended **5-10x** (from a few weeks to months or even years).

**Reality check:**

* Why not do it this time? Because the Micro:bit GPIO outputs 3.3V, which cannot meet the rain sensor's requirement.

---

## Closing

From lighting a single LED to building an IoT node with task scheduling, power management and wireless communication, this project improved my understanding of computer systems and my hands-on electronic engineering skills.

## Code

See [Repository Files](#repository-files) above for the path of each file.
