---
title: Micro:bit 分布式环境监测系统开发全录
date: 2025-12-27 16:00:00
tags: [Micro:bit, 嵌入式, 物联网, 踩坑记录]
categories: [Project Showcase]
---

## 📖 摘要 (Abstract)

> 本项目旨在构建一个基于 **Micro:bit V2** 的低功耗分布式环境监测系统（Distributed Environmental Monitoring System）。

开发过程经历两个截然不同但紧密关联的阶段：
1.  **硬件磨合期 (The Hardware Purgatory)**：遭遇电压冲突、信号干扰、单总线时序异常，通过“验尸级”排查揭示了共地问题和 P0 引脚陷阱。
2.  **架构重构期 (The Software Renaissance)**：摒弃阻塞编程，首创基于 **“齿轮模型” (Gear Model)** 的非阻塞调度架构，实现了 10Hz 极速响应与 0.5Hz 传感器保护的平衡。

---

## 第一部分：硬件炼狱 
**—— 我们是如何烧掉传感器并学会看原理图的**

### 1.1 项目初衷与硬件选型

我们的目标是搭建一个能够监测 **温度、湿度、光照、雨滴** 的气象站节点，并通过无线电（Radio）回传数据。

| 硬件模块 | 选型型号 | 选用理由 |
| :--- | :--- | :--- |
| **主控** | Micro:bit V2.0 | 板载资源丰富，支持 MicroPython。 |
| **温湿度** | DHT11 | 成本低，但严苛的时序要求是最大挑战。 |
| **雨滴** | MH-RD | 模拟电压输出，原理简单直观。 |
| **光照** | BH1750 (I2C) | 直接输出 Lux 数值，精度高于光敏电阻。 |
| **显示** | SSD1306 OLED | I2C 接口，足以显示多行数据。 |
| **电源** | 锂电池/充电宝 | 便携，但也引入了多电压域共存的复杂性。 |

### 1.2 崩溃的开始：DHT11 的“静默”与“乱码”

#### 1.2.1 供电电压的博弈 (The Voltage Game)
查阅 Datasheet 发现，DHT11 推荐电压 **3.5V - 5.5V**，而 Micro:bit 逻辑电平为 **3.3V**。

* **尝试 A (3.3V 供电)：** 失败。线损导致实际电压不足，传感器无法驱动。
* **尝试 B (5V 充电宝供电)：** 读数依然为 0。

**深度排查 - 未共地 (Ground Loop)**
Micro:bit 由电脑 USB 供电，传感器由充电宝供电。两者的 GND 电位不同，导致信号无法识别。

**修正：** 使用跳线将面包板两侧的 GND 导轨强制连通，统一全系统电位基准。



#### 1.2.2 诡异的“660”数值与悬空引脚
在调试雨滴传感器时，串口监视器死锁在 **660附近 (约 2.1V)**。

> **真相：悬空引脚 (Floating Pin)**
> Micro:bit 的 ADC 引脚具有极高输入阻抗。当引脚未连接时，它像天线一样捕捉电磁干扰或漏电流，导致读数漂移到中点。

**工程价值：** 一旦读到 "660"，我就知道——**物理连接断了**。

#### 1.2.3 Micro:bit V2 的 P0 引脚陷阱
为了布线方便，我曾将 DHT11 接在 **P0**，结果永远读不出数据。

* **原因：** V2 版本的 P0 引脚并联了 **蜂鸣器**。
* **原理：** 蜂鸣器电路形成了 **低通滤波器**，吃掉了 DHT11 高速信号的上升沿，导致波形畸变。

**P0 是高速数字传感器的“禁区”**

### 1.3 硬件调试的收获

1.  **P0 禁区**：永远不要把时序敏感设备（DHT11, WS2812）接在 P0。
2.  **共地**：多电源系统必须物理共地。
3.  **悬空**：读到莫名其妙的固定值（如 660），先查接线，别改代码。

---

## 第二部分：软件重生
**—— “齿轮模型”与节能架构**

### 2.1 需求
我们需要同时满足：
1.  **极速响应**：OLED 反馈延迟 < 0.1秒 (10Hz)。
2.  **传感器保护**：DHT11 采样率 < 1Hz (避免发热死机)。
3.  **系统节能**：无操作 2秒后自动熄灭 OLED，数值未变化不发送无线电不现实oled。

如果是简单的 `sleep(2000)`，系统会卡顿；如果全速运行，传感器会浪费电力甚至挂掉。

### 2.2 核心架构：“齿轮模型” (The Gear Model)
我们首创了一种非阻塞时间片轮转架构。将主循环 `while True` 视为高速旋转的 **主轴**，各模块是不同传动比的 **齿轮**。

* ⚙️ **主轴 (10Hz)**：动力源，全速空转，检测突发事件。
* ⚙️ **一级小齿轮 (光/雨, 1:1)**：主轴转一圈测一次，保证 **零延迟**。
* ⚙️ **二级大齿轮 (DHT11, 1:20)**：每 2000ms 啮合一次，保护慢速传感器。
* ⚙️ **延时离合齿轮 (OLED)**：倒计时触发，用完即走。
* ⚙️ **独立后台齿轮 (心跳灯, 1:30)**：每 3000ms 闪烁，指示系统存活。

### 2.3 代码实现精读

```python [main.py 核心逻辑片段]
# 计时器初始化
now = 0                # 通用齿轮
last_dht_time = 0      # DHT11 专用齿轮
last_heartbeat = 0     # 心跳专用齿轮
oled_off_time = 0      # 熄屏倒计时
is_oled_on = False

while True:
        try:
            now = running_time()
            
            # 快速齿轮 (每圈都做) 光照和雨滴
            lux_val = my_light.read()
            rain_val = my_water.read()
            
            # 慢速齿轮 (2秒一次) DHT11
            if now - last_dht_time > 2000:
                t, h = my_dht.read()
                # 只有读到有效值才更新缓存 否则用上次的 错误用板载温度
                if t != 0 or h != 0:
                    current_temp = t
                    current_hum = h
                elif current_temp == 0:
                    current_temp = temperature()
                
                last_dht_time = now # 重置计时
            
            temp = current_temp
            hum = current_hum

            # 变化检测齿轮
            change_lux  = abs(lux_val - last_lux) > TH_LUX
            change_rain = abs(rain_val - last_rain) > TH_RAIN
            change_temp = abs(temp - last_temp) > TH_TEMP
            change_hum  = abs(hum - last_hum) > TH_HUM
            
            # 如果有变化则发送
            if change_lux or change_rain or change_temp or change_hum:
                
                # 组包
                # 发送三遍确保收到
                # 唤醒 OLED
                ...
                # 设定 2 秒后熄灭
                oled_off_time = now + 2000
                is_oled_on = True
                # 更新基准值

            # Oled 自动熄屏齿轮 （2秒无变化后熄灭）
            if is_oled_on and now > oled_off_time:
                oled.fill(0)
                oled.show()
                set_oled_power(oled, False)
                is_oled_on = False
            
            # 心跳齿轮 (3秒一次)
            if now - last_heartbeat > 3000:
                display.on()
                display.set_pixel(2, 2, 5) 
                sleep(100)
                display.clear()
                display.off()
                last_heartbeat = now
            
            # 主循环延时
            sleep(500)
```

示意图如下（因为我不会画图所以用ai生成了，有中等问题，以后再说吧）

<img src="/images/microbit.png" width="80%" style="display: block; margin: 0 auto;">


2.4 节能效果分析与工程价值

通过这套架构，我们实现了真正的 **“按需计算” (On-Demand Computing)**：

* **无线电节能**：只有环境变化时才发射，静默期无线电处于待机状态，功耗极低。这大幅减少了无线信道的拥堵。
* **显示节能**：OLED 仅在交互时点亮，演示阶段50%以上，实用阶段90%的时间处于黑屏休眠，延长了屏幕寿命和电池续航。
* **传感器节能**：DHT11 处于低频工作模式，避免无效功耗和自发热。

> 这种架构不仅适用于 Micro:bit，对于任何单线程、资源受限的嵌入式系统（如 Arduino, ESP8266）都具有通用的参考价值。

---

## 第三部分：最终成果与系统状态

经过软硬件的深度重构，目前的系统已经实现了 **演示** 的稳定性。

### 3.1 硬件连接 (Final Wiring Layout)

{% note success %}
我们最终确定的接线方案规避了所有已知的硬件陷阱：
{% endnote %}

* **P1**: **DHT11 Data** (5V 供电 + 共地) —— 避开了 P0 蜂鸣器干扰，使用 5V 增强信号驱动能力。
* **P2**: **雨滴传感器 AO** (5V 供电 + 共地) —— 利用了剩余的模拟口，虽然 Micro:bit ADC 只能读到 3.3V，但在演示场景下足够区分“干”与“湿”。
* **P19/P20**: **I2C 总线** (OLED + BH1750) —— 标准的 I2C 接口，多设备并联。
* **P0**: **悬空** （不接传感器)。

### 3.2 软件清单 (Software Stack)

* `main.py`: 核心调度器，实现了齿轮模型。
* `dht11.py`: 包含校验和验证的严谨驱动，确保数据真实可靠。
* `light.py`: 采用 0x20 单次测量模式的节能驱动。
* `water.py`: 基础模拟量读取驱动。
* `ssd1306.py`: 带有兼容层和内置字库的屏幕驱动，解决了显示乱码和倒置问题。

---

## 第四部分：未来展望 (Future Improvements)

虽然系统已稳定运行，但在 **极致节能** 和 **传感器寿命** 方面，仍有优化空间。这也展示了我们对工程极限的持续追求。

### 💡 传感器电源管理的终极方案：GPIO 动态供电

#### 1. 当前痛点 (The Pain Point)
目前的雨滴传感器（MH-RD）采用 **5V 常供电** 模式。
* **能耗问题**：作为一个电阻性负载，只要接通电源，它就无时无刻不在消耗电流。
* **寿命问题**：最严重的是 **电化学腐蚀 (Electrochemical Corrosion)**。当感应板上有水且持续通电时，会形成微型电解池，加速金手指镀层的氧化和剥落。实测在常供电下，寿命仅为 1-2 周。

#### 2. 拟定解决方案 (Proposed Solution)

我们计划引入 **GPIO 动态供电 (GPIO-based Power Gating)** 机制。

{% note info %}
**原理与逻辑流：**
利用 Micro:bit 的闲置 GPIO 引脚（如 P8）作为电源正极，而非直接接电源轨。

1.  **平时**：P8 输出 **低电平 (0V)**。传感器断电，功耗为 0，电化学反应彻底停止。
2.  **采样瞬间**：
    * `pin8.write_digital(1)` (供电)
    * `sleep(10)` (等待电场建立稳定)
    * `val = pin2.read_analog()` (读取数据)
    * `pin8.write_digital(0)` (断电)
{% endnote %}

**预期收益：**
* 传感器功耗降低 **99%**（从 24小时耗电变为每天仅耗电几秒）。
* 探头寿命延长 **5-10倍**（从几周延长至几个月甚至几年）。

**现实冲突：**

* 为什么这次不做？因为microbit的GPIO输出是3.3V电压，无法满足雨滴传感器的需求。

---

## 结语

从点亮一个 LED 到构建一个具备任务调度、电源管理和无线通讯的物联网节点，提升了我对计算机系统原理的理解和电子工程基础的实践能力。

## 代码

具体代码在GitHub仓库