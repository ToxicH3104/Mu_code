# main.py
from microbit import *
import radio
import ssd1306
import light
import water
import dht11

# 阈值设定
TH_TEMP = 1    
TH_HUM  = 3    
TH_LUX  = 50   
TH_RAIN = 50   

# Oled 控制
def set_oled_power(oled, on):
    try:
        if on: oled.write_cmd(0xAF) 
        else: oled.write_cmd(0xAE)
    except: pass

def main():
    # 无线电初始化
    radio.on()
    radio.config(group=8)
    
    # Oled 初始化
    oled = ssd1306.SSD1306_I2C(128, 64)
    oled.fill(0)
    oled.show()
    set_oled_power(oled, False) # 默认休眠
    
    # 板载 LED 初始化
    display.clear()
    display.off() 

    # 传感器初始化
    my_light = light.Sensor()
    my_water = water.Sensor()
    my_dht = dht11.Sensor()
    NODE_ID = 1
    
    # 计时器
    now = 0                # 通用齿轮
    last_dht_time = 0      # DHT11 专用齿轮
    last_heartbeat = 0     # 心跳专用齿轮
    oled_off_time = 0      # 熄屏倒计时
    is_oled_on = False

    # 缓存值
    current_temp = 0
    current_hum = 0
    
    # 开机预读取
    try:
        last_lux = my_light.read()
        last_rain = my_water.read()
        t_init, h_init = my_dht.read()
        last_temp = t_init if t_init != 0 else temperature()
        last_hum = h_init
    except:
        last_lux = 0
        last_rain = 0
        last_temp = 0
        last_hum = 0

    print("System Running")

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
                msg = "ID:{},T:{},H:{},L:{},W:{}".format(NODE_ID, temp, hum, lux_val, rain_val)

                # 发送三遍确保收到
                for _ in range(3):
                    radio.send(msg)
                    sleep(20)
                
                # 唤醒 OLED
                set_oled_power(oled, True)
                oled.fill(0)
                oled.text("CHANGE", 10, 0)
                oled.text("L:{} W:{}".format(lux_val, rain_val), 0, 16)
                oled.text("T:{} H:{}".format(temp, hum), 0, 32)
                oled.text("Sent", 0, 48)
                oled.show()
                
                # 设定 2 秒后熄灭
                oled_off_time = now + 2000
                is_oled_on = True
                
                # 更新基准值
                last_lux = lux_val
                last_rain = rain_val
                last_temp = temp
                last_hum = hum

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

        except Exception as e:
            pass

if __name__ == '__main__':
    main()