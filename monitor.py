import serial
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation
import collections
# 配置参数
COM_PORT = '/dev/cu.usbmodem11202'
BAUD_RATE = 115200
MAX_POINTS = 50  # 窗口显示多少个数据点

# 使用 deque 自动管理长度
x_data = collections.deque(maxlen=MAX_POINTS)
temp_data = collections.deque(maxlen=MAX_POINTS)
hum_data = collections.deque(maxlen=MAX_POINTS)
light_data = collections.deque(maxlen=MAX_POINTS)
rain_data = collections.deque(maxlen=MAX_POINTS)

# 用于去重
last_raw_line = ""

fig, (ax1, ax2) = plt.subplots(2, 1, sharex=True, figsize=(10, 8))
fig.suptitle('Micro:bit IoT Monitor (Event Driven)')

# 打开串口
try:
    ser = serial.Serial(COM_PORT, BAUD_RATE, timeout=0.1)
    ser.reset_input_buffer() # 关键：清空之前的缓存垃圾
    print(f"Connected to {COM_PORT}")
    print("Waiting for data... (Graph updates only on changes)")
except Exception as e:
    print(f"Serial Error: {e}")
    exit()

def parse_line(line):
    data = {}
    try:
        # 解码并去除首尾空格
        text = line.decode('utf-8', errors='ignore').strip()
        
        # 简单校验：必须包含 "ID" 和 "T" 才算有效数据包
        if "ID" not in text or "T" not in text:
            return None, text
            
        parts = text.split(',')
        for part in parts:
            if ':' in part:
                k, v = part.split(':')
                data[k.strip()] = float(v)
        return data, text
    except:
        return None, ""

def update(frame):
    global last_raw_line
    
    # 读取所有积压数据
    while ser.in_waiting:
        try:
            raw_bytes = ser.readline()
            sensor_data, raw_str = parse_line(raw_bytes)
            
            # 有效性检查
            if not sensor_data:
                continue

            # 软件去重 
            if raw_str == last_raw_line:
                print(f"Duplicate ignored: {raw_str}") 
                continue
            
            # 更新去重缓存
            last_raw_line = raw_str
            print(f"New Event: {raw_str}") # 打印有效数据
            
            # === 数据入队 ===
            # X轴：简单计数器，或者使用 sensor_data.get('ID') 如果你想看节点ID
            # 这里我们用当前数据点的序号
            current_index = x_data[-1] + 1 if x_data else 0
            x_data.append(current_index)
            
            temp_data.append(sensor_data.get('T', 0))
            hum_data.append(sensor_data.get('H', 0))
            light_data.append(sensor_data.get('L', 0))
            rain_data.append(sensor_data.get('W', 0))
            
        except Exception as e:
            print(f"Parse Error: {e}")


    if len(x_data) > 0:
        ax1.cla()
        ax2.cla()
        
        # 温湿度
        ax1.plot(x_data, temp_data, 'r-o', label='Temp (°C)')
        ax1.plot(x_data, hum_data, 'b-o', label='Humidity (%)')
        ax1.set_ylabel('Environment')
        ax1.set_title('Temperature & Humidity')
        ax1.legend(loc='upper left')
        ax1.grid(True, linestyle='--', alpha=0.5)
        
        # 光照 & 雨滴
        ax2.plot(x_data, light_data, 'orange', marker='o', label='Light (Lux)')
        ax2.plot(x_data, rain_data, 'green', marker='o', label='Rain (AD)')
        ax2.set_ylabel('Sensors')
        ax2.set_xlabel('Event Count (Not Time)')
        ax2.set_title('Light & Rain')
        ax2.legend(loc='upper left')
        ax2.grid(True, linestyle='--', alpha=0.5)
        
        # 让 X 轴自动调整范围
        ax2.set_xlim(min(x_data), max(x_data) + 1 if len(x_data) > 1 else 1)

ani = FuncAnimation(fig, update, interval=200) 
plt.tight_layout()
plt.show()