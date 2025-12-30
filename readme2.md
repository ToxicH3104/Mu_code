---
title: Micro:bit 分布式环境监测系统开发改进
date: 2025-12-30 16:00:00
tags: [Micro:bit, 嵌入式, 优化]
categories: [Project Showcase]
---
# Micro:bit 超低功耗异步环境监测系统 (Ultra-Low Power Async Monitor)

**Project Status**: Level 5 (Final Optimized)  
**Target**: 极致的能效比 (Energy Efficiency) 与 实时响应 (Real-time Responsiveness) 的完美平衡。

## 项目简介

本项目是一个基于 Micro:bit 的环境监测节点。  
项目从最基础的循环发送，经过 5 个阶段的迭代，最终实现了一个基于 Tick 时间片调度、动态变频 (VRR) 和 硬件级电源管理 的高可用系统。

**最终实现**：
- 响应速度：从 2Hz (Level 2) 提升至 50Hz (Level 5)。
- 待机功耗：从 ~40mA 降低至 <1mA (理论极限)。

## 迭代演进路线图 (Iteration Roadmap)

### Level 1: 暴力轮询 (The Naive Polling)
- **状态**：原始版本。
- **逻辑**：while True 死循环，无脑读取传感器，无脑发送无线电。
- **缺陷**：严重的数据冗余，极高的功耗，毫无架构可言。

### Level 2: 异步齿轮架构 (The "Gear" Logic)
- **核心革新**：引入 "齿轮" (Gear/Timer) 概念与 变化检测 (Delta Check)。
- **硬件环境**：仅使用 板载传感器 (Internal Temp)，尚未引入 DS18B20。
- **实现**：
  - 设定 sleep(500)，将系统“降频”至 2Hz。
  - 引入 last_temp, last_lux 对比机制，只有数据发生变化（超过阈值）才发送无线电。
- **意义**：迈出了“节能”的第一步，从“一直喊”变成了“有事才喊”。

### Level 3: 读写分离与缓存 (Read Cache & Manual Tick)
- **核心革新**：引入 缓存一致性 (Cache Coherency) 思想。
- **背景**：引入外部 I2C 光照传感器，读取耗时较长 (150ms)。
- **实现**：
  - 将“测量”与“读取”解耦。后台 tick() 负责在空闲时更新缓存。
  - 主程序 read() 操作复杂度降为 O(1)，直接读取内存变量，不再阻塞。
  - 主频提升，响应速度开始加快。

### Level 4: 惰性无线电 (Lazy Radio)
- **核心革新**：针对硬件功耗大户的 电源门控 (Power Gating)。
- **实现**：
  - 发现无线电 (Radio) 即使在不发数据时也有 13mA 的底噪。
  - 重构通信逻辑：平时彻底关闭无线电硬件，仅在触发发送事件的那 100ms 瞬间开启。
- **成果**：待机电流出现断崖式下跌 (16mA → 3mA)。

### Level 5: 动态变频与深度休眠 (VRR & Deep Sleep) - Final
- **核心革新**：引入 DVFS (动态频率缩放) 与 外设深度管理。
- **硬件升级**：正式集成 DS18B20 (1-Wire) 与 水位传感器，并解决单线协议时序问题。
- **实现**：
  - VRR 引擎: 系统在 5Hz (巡航) 和 50Hz (战斗) 两种频率间根据事件自动切换。既保证了静默时的极致省电，又保证了交互时的丝滑响应。
  - All-in-One: 重构驱动层，解决嵌入式文件系统空间不足 (OSError: 28) 问题。
  - Sensor Deep Sleep: 每次 I2C 通信结束后，强制发送 Power Down 指令，切断外设电路。

## 核心技术亮点

1. **软件架构**：非阻塞状态机 (Non-blocking FSM)  
   彻底抛弃了传统的 sleep() 阻塞等待外设的方式，改为基于时间戳的非阻塞状态机。  
   核心思想：  
   - 每个 tick 只检查当前时间与起始时间的差值  
   - 只有当时间差超过预设等待周期（WAIT_TIME）时，才执行实际的缓存更新操作  
   - 这样主循环永远不会卡住，系统保持响应性  

   （原伪代码逻辑简述：如果 current_time - start_time > WAIT_TIME，则执行 update_cache()，表示“只有时间到了才干活”）

2. **可视化终端 (PC上位机)**  
   配套编写了基于 Python + Matplotlib 的监控脚本，主要解决以下问题：  
   - **双轴动态绘图 (Dual Y-Axis)**：完美处理温度（20°C 级别）和光照（1000Lux 级别）量纲差异巨大的显示需求，避免曲线重叠或比例失真。  
   - **数据对齐队列**：针对不同传感器数据包到达时间存在微小偏差的情况，使用队列机制进行时间戳对齐，确保绘图数据同步，不会出现报错或错位。

##  最终硬件清单 (Hardware)

- **MCU**：BBC Micro:bit V2 (nRF52833)  
- **External Sensors**：  
  - **Temp**：DS18B20 (1-Wire 接口，连接 P1 Pin)  
  - **Light**：BH1750 (I²C 接口)  
  - **Water**：Analog Resistive 模拟电阻式水位传感器 (连接 P2 Pin)  
- **Output**：  
  - SSD1306 OLED 显示屏  
  - Serial Monitor（串口监视器，用于调试和数据查看）

##  总结 (Conclusion)

本项目不仅是一个简单的传感器读取程序，更是一次对**嵌入式系统调度策略**的深入实践。  

从 Level 2 的简单延时机制，到 Level 5 的动态变频（VRR）与深度休眠，我们成功地在只有 **16KB RAM** 的资源极度受限的 Micro:bit 设备上，实现了**高性能**与**超低功耗**的统一。

这是一个典型的“在约束中寻找极致平衡”的嵌入式工程案例，证明了即使在低端硬件上，也能通过架构设计和电源管理策略达到现代 IoT 级别的能效表现。