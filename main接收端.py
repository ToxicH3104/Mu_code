# Gateway
from microbit import *
import radio

# 初始化无线电
radio.on()
radio.config(group=8) 

# 115200 波特率
uart.init(baudrate=115200)

display.show("G") #Gateway

# 去重变量
last_msg = "" 

while True:

    msg = radio.receive()
    
    if msg:

        if msg != last_msg:
            print(msg)
            last_msg = msg # 更新记录
            
            # 有效数据亮 50 ms
            display.set_pixel(2, 2, 9)
            sleep(50)
            display.set_pixel(2, 2, 0)
        else:
            # 重复数据闪一下亮度3的光
            display.set_pixel(2, 2, 3) # 亮度3
            sleep(10)
            display.set_pixel(2, 2, 0)