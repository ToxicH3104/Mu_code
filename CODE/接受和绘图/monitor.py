import serial
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation
import collections
import time
import os
from datetime import datetime

# ================= 配置参数 =================
COM_PORT = 'COM6'   # Windows 端口 (请确认你的端口号)
BAUD_RATE = 115200  # Micro:bit 默认波特率
MAX_POINTS = 50     # 窗口显示多少个数据点
# ===========================================

# ================= CSV 日志配置 =================
LOG_DIR = os.path.dirname(os.path.abspath(__file__))
LOG_FILE = os.path.join(LOG_DIR, f"sensor_log_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv")

# 创建日志文件并写入表头
with open(LOG_FILE, 'w', encoding='utf-8') as f:
    f.write("timestamp,datetime,node_id,temperature,humidity,light,rain\n")
print(f"📝 日志文件: {LOG_FILE}")
# ===========================================

# 使用 deque 自动管理长度 (先进先出)
x_data = collections.deque(maxlen=MAX_POINTS)
temp_data = collections.deque(maxlen=MAX_POINTS)
light_data = collections.deque(maxlen=MAX_POINTS)
rain_data = collections.deque(maxlen=MAX_POINTS)

# 用于去重 (防止重复打印同一条数据)
last_raw_line = ""

# 初始化绘图窗口
fig, ax1 = plt.subplots(figsize=(10, 6))
fig.canvas.manager.set_window_title('Micro:bit Environmental Monitor')

# 打开串口
try:
    ser = serial.Serial(COM_PORT, BAUD_RATE, timeout=0.1)
    ser.reset_input_buffer() # 关键：清空之前的缓存垃圾
    print(f"✅ 成功连接到 {COM_PORT}")
    print("⏳ 等待数据中... (数据变化时图表会自动更新)")
except Exception as e:
    print(f"❌ 串口错误: {e}")
    print("提示：请检查 COM 口是否正确，或是否被 Mu Editor 占用了！")
    exit()

def parse_line(line):
    """解析串口数据，返回字典"""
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
    
    # === 1. 读取串口数据 ===
    has_new_data = False
    while ser.in_waiting:
        try:
            raw_bytes = ser.readline()
            sensor_data, raw_str = parse_line(raw_bytes)
            
            # 有效性检查
            if not sensor_data:
                continue

            # 软件去重 
            if raw_str == last_raw_line:
                continue
            
            # 更新去重缓存
            last_raw_line = raw_str
            print(f"📡 New Event: {raw_str}") # 打印有效数据
            
            # === CSV 日志写入 ===
            with open(LOG_FILE, 'a', encoding='utf-8') as f:
                now = datetime.now()
                f.write(f"{now.timestamp()},{now.strftime('%Y-%m-%d %H:%M:%S')},"
                        f"{sensor_data.get('ID', 0)},{sensor_data.get('T', 0)},"
                        f"{sensor_data.get('H', 0)},{sensor_data.get('L', 0)},"
                        f"{sensor_data.get('W', 0)}\n")
            
            # === [核心修复] 数据严格同步入队 ===
            # 1. 先算 X 轴 (计数)
            current_index = x_data[-1] + 1 if x_data else 0
            
            # 2. 同时添加所有数据，确保长度一致
            x_data.append(current_index)
            temp_data.append(sensor_data.get('T', 0))
            light_data.append(sensor_data.get('L', 0)) # L 对应 Light
            rain_data.append(sensor_data.get('W', 0))  # W 对应 Rain
            
            has_new_data = True
            
        except Exception as e:
            print(f"Parse Error: {e}")

    # 只有当有数据更新时，才重绘
    if has_new_data and len(x_data) > 0:
        # === 2. 绘图逻辑 (双 Y 轴核心代码) ===
        
        # 清除旧图
        ax1.cla()
        
        # 获取或创建右边的 Y 轴 (ax2)
        if not hasattr(ax1, 'twin'):
            ax1.twin = ax1.twinx()
        ax2 = ax1.twin
        ax2.cla() # 清除右轴旧图

        # --- 绘制左轴 (温度) ---
        l1, = ax1.plot(x_data, temp_data, color='red', linestyle='-', marker='o', label='Temp (°C)')
        
        ax1.set_xlabel('Event Count')
        ax1.set_ylabel('Temperature (°C)', color='red', fontweight='bold')
        ax1.tick_params(axis='y', labelcolor='red')
        ax1.grid(True, linestyle='--', alpha=0.3)

        # --- 绘制右轴 (光照 & 雨滴) ---
        l2, = ax2.plot(x_data, light_data, color='orange', linestyle='-', marker='x', label='Light (Lux)')
        l3, = ax2.plot(x_data, rain_data, color='blue', linestyle='--', marker='.', label='Rain (AD)')
        
        ax2.set_ylabel('Light & Rain (Level)', color='blue', fontweight='bold')
        ax2.tick_params(axis='y', labelcolor='blue')
        
        # --- 合并图例 ---
        lines = [l1, l2, l3]
        labels = [l.get_label() for l in lines]
        ax1.legend(lines, labels, loc='upper left')

        # --- 标题与范围 ---
        ax1.set_title('Real-time Environmental Monitor (Dual Axis)')
        # 自动调整 X 轴范围
        ax1.set_xlim(min(x_data), max(x_data) + 1 if len(x_data) > 1 else 1)

# 启动动画 (cache_frame_data=False 解决警告)
ani = FuncAnimation(fig, update, interval=200, cache_frame_data=False) 

plt.tight_layout()
plt.show()