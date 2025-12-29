# main.py
from microbit import *
import radio
import ssd1306
import light
import water
# import dht11   <-- [原有代码] 注释掉
import temp    # <-- [新增] 导入 DS18B20 驱动

# 阈值设定
TH_TEMP = 0.35  # [修改] DS18B20 精度高，阈值设低一点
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
    # my_dht = dht11.Sensor()  <-- [原有代码] 注释掉
    my_temp = temp.Sensor()    # <-- [新增]
    
    NODE_ID = 1
    
    # 计时器
    now = 0                # 通用齿轮
    # last_dht_time = 0    <-- [原有代码] 注释掉
    last_temp_trigger = 0  # [新增] 温度触发计时器
    last_lux_trigger = 0   # [新增] 光照触发计时器
    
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
        
        # t_init, h_init = my_dht.read()  <-- [原有代码] 注释掉
        t_init, = my_temp.read()   # <-- [新增]
        
        last_temp = t_init if t_init != 0 else temperature()
    except:
        last_lux = 0
        last_rain = 0
        last_temp = 0

    print("System Running (Manual Trigger Mode)")

    while True:
        try:
            now = running_time()
            
            # === [新增] 后台引擎 ===
            # 必须每圈都运行，它们负责检查“时间到了没”
            my_light.tick()
            my_temp.tick()
            
            # === [新增] 主程序发号施令 (Start) ===
            
            # 1. 光照控制：每 1000ms 触发一次 (既不频繁，又利用了150ms)
            if now - last_lux_trigger > 1000:
                my_light.start()
                last_lux_trigger = now
                
            # 2. 温度控制：每 2000ms 触发一次
            if now - last_temp_trigger > 2000:
                my_temp.start()
                last_temp_trigger = now
                
            # === 数据采集 (Read) ===
            # 这里是瞬间完成的，读取的是 tick() 刚刚更新好的缓存
            lux_val = my_light.read()
            rain_val = my_water.read() # 水位传感器本来就快，直接读
            
            # 温度读取 (直接读缓存，什么时候读都有值)
            t = my_temp.read()
            
            if t != 0:
                current_temp = t
                current_hum = 0
            elif current_temp == 0:
                current_temp = temperature()
            
            temp = current_temp
            hum = current_hum

            # === 下面所有逻辑保持原样，完全不用动 ===
            
            # 变化检测齿轮
            change_lux  = abs(lux_val - last_lux) > TH_LUX
            change_rain = abs(rain_val - last_rain) > TH_RAIN
            change_temp = abs(temp - last_temp) > TH_TEMP
            # change_hum  = abs(hum - last_hum) > TH_HUM <-- [原有代码] 湿度没了
            
            # 如果有变化则发送
            if change_lux or change_rain or change_temp:
                
                # 组包
                msg = "ID:{},T:{:.1f},H:{},L:{},W:{}".format(NODE_ID, temp, hum, lux_val, rain_val)

                # 发送三遍确保收到
                for _ in range(3):
                    radio.send(msg)
                    sleep(20)
                
                # 唤醒 OLED
                set_oled_power(oled, True)
                oled.fill(0)
                oled.text("CHANGE", 10, 0)
                oled.text("L:{} W:{}".format(lux_val, rain_val), 0, 16)
                oled.text("T:{:.1f}".format(temp), 0, 32)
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
            # [关键] 现在的延时可以设很短，让 OLED 动画和无线电接收无比丝滑
            sleep(20)

        except Exception as e:
            pass

if __name__ == '__main__':
    main()