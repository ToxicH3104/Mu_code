# main.py
from microbit import *
import radio
import ssd1306
import light
import water
import temp
# import dht11  # 旧代码

# 阈值设定
TH_TEMP = 0.5   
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
    # radio.on() 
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
    # my_dht = dht11.Sensor() # 旧代码
    my_temp = temp.Sensor()   
    
    NODE_ID = 1
    
    # 计时器
    now = 0                
    # last_dht_time = 0    # 旧代码
    last_temp_trigger = 0
    last_lux_trigger = 0  
    last_heartbeat = 0     
    oled_off_time = 0      
    is_oled_on = False

    # VRR 变频控制器
    high_perf_mode_until = 0 # 高频率模式截止时间

    # 缓存值
    current_temp = 0
    current_hum = 0
    
    # 开机预读取
    try:
        # 手动启动一次测量
        my_light.start(); my_temp.start()
        sleep(1000)  
        my_light.tick(); my_temp.tick() # 收割数据
        
        last_lux = my_light.read()
        last_rain = my_water.read()
        # t_init, h_init = my_dht.read() # 旧代码
        t_init = my_temp.read()

        last_temp = t_init if t_init != 0 else temperature()

    except:
        last_lux = 0; last_rain = 0; last_temp = 0; last_hum = 0

    print("System Running (Level 5: VRR + LazyRadio)")

    while True:
        try:
            now = running_time()
            
            # VRR 变频核心
            if now < high_perf_mode_until:
                current_sleep = 20 
            else:
                current_sleep = 200 
            
            # 后台引擎滴答
            my_light.tick()
            my_temp.tick()
            
            # 触发控制
            if now - last_lux_trigger > 1000:
                my_light.start()
                last_lux_trigger = now
                
            if now - last_temp_trigger > 2000:
                my_temp.start()
                last_temp_trigger = now
            
            # 数据采集 读取cache 
            lux_val = my_light.read()
            rain_val = my_water.read()
            
            # if now - last_dht_time > 2000: ... # 旧代码
            t = my_temp.read()
            
            if t != 0:
                current_temp = t
                current_hum = 0
            elif current_temp == 0:
                current_temp = temperature()
            
            temp = current_temp
            hum = current_hum

            # 变化检测
            change_lux  = abs(lux_val - last_lux) > TH_LUX
            change_rain = abs(rain_val - last_rain) > TH_RAIN
            change_temp = abs(temp - last_temp) > TH_TEMP
            # change_hum  = abs(hum - last_hum) > TH_HUM # 旧代码
            
            # 如果有变化，系统进入 50Hz 持续 7秒
            if change_lux or change_rain or change_temp:
                high_perf_mode_until = now + 7000 
            
            # 如果有变化则发送
            if change_lux or change_rain or change_temp:
                
                # 组包
                msg = "ID:{},T:{:.1f},H:{},L:{},W:{}".format(NODE_ID, temp, hum, lux_val, rain_val)

                # 惰性无线电发送 瞬间开启
                radio.on()
                
                # 快速发送三遍
                for _ in range(3):
                    radio.send(msg)
                    sleep(10)
                
                # 发完即关
                radio.off()
                
                # 唤醒 OLED
                set_oled_power(oled, True)
                oled.fill(0)
                oled.text("CHANGE", 10, 0)
                oled.text("L:{} W:{}".format(lux_val, rain_val), 0, 16)
                oled.text("T:{:.1f}".format(temp), 0, 32)
                oled.text("Sent", 0, 48)
                oled.show()
                
                # 设定 2 秒后熄灭 但在VRR模式下，屏幕亮的时候肯定是高性能模式，不卡
                oled_off_time = now + 2000
                is_oled_on = True
                
                # 更新基准值
                last_lux = lux_val
                last_rain = rain_val
                last_temp = temp
                last_hum = hum

            # Oled 自动熄屏齿轮
            if is_oled_on and now > oled_off_time:
                oled.fill(0)
                oled.show()
                set_oled_power(oled, False)
                is_oled_on = False
            
            # 心跳齿轮 (3秒一次)
            if now - last_heartbeat > 3000:
                display.on()
                display.set_pixel(2, 2, 5) 
                sleep(50)
                display.clear()
                display.off() # 闪完关掉 display 驱动以省电
                last_heartbeat = now
            
            # 主循环延时 动态时间
            sleep(current_sleep)

        except Exception as e:
            pass

if __name__ == '__main__':
    main()


# 原来的 DHT11 代码备份

# import dht11
# my_dht = dht11.Sensor()
# last_dht_time = 0
#
# if now - last_dht_time > 2000:
#     t, h = my_dht.read()
#     if t != 0 or h != 0:
#         current_temp = t
#         current_hum = h
#     elif current_temp == 0:
#         current_temp = temperature()
#     last_dht_time = now