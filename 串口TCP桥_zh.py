import tkinter as tk
from tkinter import ttk
import serial
import serial.tools.list_ports
import socket
import select
import threading
import time

import sys
import os
def resource_path(relative_path):
    """ 获取资源的绝对路径，支持开发环境和PyInstaller打包环境 """
    if hasattr(sys, '_MEIPASS'):  # 打包环境
        base_path = sys._MEIPASS
    else:  # 开发环境
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)

class SerialTcpBridge:
    def __init__(self, ui_callback=None):
        self.ser = None
        self.tcp_socket = None
        self.running = False
        self.mode = "listen"  # 默认监听模式   "listen"/"send"
        self.ui_callback = ui_callback
        self.connection_thread = None
        self.forward_thread = None

    def open(self, port, baudrate, bytesize, stopbits, parity, tcp_port, ip=None):
        try:
            # 打开串口
            self.ser = serial.Serial(
                port=port,
                baudrate=baudrate,
                bytesize=bytesize,
                stopbits=stopbits,
                parity=parity,
                timeout=1
            )
            self.tcp_port = tcp_port
            self.ip = ip
            self.running = True
            
            # 启动TCP连接/监听线程
            self.connection_thread = threading.Thread(
                target=self._handle_connection if self.mode == "send" else self._handle_listening,
                daemon=True
            )
            self.connection_thread.start()
            
            return True, "串口已打开"
        except Exception as e:
            return False, f"串口错误: {str(e)}"

    def close(self):
        self.running = False
        if self.tcp_socket:
            try:
                self.tcp_socket.close()
            except:
                pass
        if self.ser and self.ser.is_open:
            try:
                self.ser.close()
            except:
                pass
        return "已关闭所有连接"

    def set_mode(self, mode):
        self.mode = mode

    def _handle_listening(self):
        """监听模式：等待TCP连接"""
        server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server.bind(('0.0.0.0', self.tcp_port))
        
        while self.running:
            try:
                server.listen(1)
                if self.ui_callback:
                    self.ui_callback("status", f"等待TCP连接: {self.tcp_port}")
                conn, addr = server.accept()
                if self.ui_callback:
                    self.ui_callback("status", f"已连接: {addr[0]}:{addr[1]}")
                
                self.tcp_socket = conn
                self._start_forwarding()
                
                # 等待连接中断
                while self.running and self.forward_thread.is_alive():
                    time.sleep(0.5)
                    
                if self.ui_callback:
                    self.ui_callback("status", "TCP连接断开")
                    
            except Exception as e:
                if self.ui_callback and self.running:
                    self.ui_callback("status", f"监听错误: {str(e)}")
                time.sleep(1)
        server.close()

    def _handle_connection(self):
        """发送模式：主动连接TCP服务器"""
        while self.running:
            try:
                if self.ui_callback:
                    self.ui_callback("status", f"连接中: {self.ip}:{self.tcp_port}")
                
                self.tcp_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                self.tcp_socket.connect((self.ip, self.tcp_port))
                
                if self.ui_callback:
                    self.ui_callback("status", f"已连接: {self.ip}:{self.tcp_port}")
                
                self._start_forwarding()
                
                # 只等待转发线程完成，不再发送心跳包
                while self.running and self.forward_thread and self.forward_thread.is_alive():
                    time.sleep(0.5)
                
                if self.ui_callback and self.running:
                    self.ui_callback("status", "TCP连接断开，尝试重连...")
                    
            except Exception as e:
                if self.ui_callback and self.running:
                    self.ui_callback("status", f"连接错误: {str(e)}，5秒后重试")
                time.sleep(5)

                
    def _start_forwarding(self):
        """启动数据转发线程"""
        self.forward_thread = threading.Thread(target=self._forward_data, daemon=True)
        self.forward_thread.start()

    def _forward_data(self):
        """在串口和TCP之间转发数据"""
        try:
            while self.running and self.ser and self.ser.is_open and self.tcp_socket:
                # 串口 -> TCP
                if self.ser.in_waiting > 0:
                    data = self.ser.read(self.ser.in_waiting)
                    self.tcp_socket.sendall(data)           
                # TCP -> 串口
                if self.tcp_socket in select.select([self.tcp_socket], [], [], 0.1)[0]:
                    data = self.tcp_socket.recv(4096)
                    if data:
                        self.ser.write(data)
        except Exception as e:
            if self.ui_callback:
                self.ui_callback("status", f"转发错误: {str(e)}")


class SerialTcpBridgeUI:
    def __init__(self, root):
        self.root = root
        self.bridge = SerialTcpBridge(ui_callback=self.update_ui)
        self.root.title("串口TCP桥")
        self.root.geometry("350x450")
        try:
            self.root.iconbitmap(resource_path("BL1.ico"))
        except:
            pass
        
        # 创建主框架
        mainframe = ttk.Frame(root, padding="10")
        mainframe.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # 串口参数设置
        ttk.Label(mainframe, text="串口参数(可手动输入)").grid(row=0, column=0, columnspan=2, sticky=tk.W)
        
        # 串口号
        ttk.Label(mainframe, text="串口号:").grid(row=1, column=0, sticky=tk.W)
        self.port_var = tk.StringVar()
        self.port_combobox = ttk.Combobox(mainframe, textvariable=self.port_var, width=15)
        self.port_combobox.grid(row=1, column=1, sticky=tk.W)
        
        # 波特率
        ttk.Label(mainframe, text="波特率:").grid(row=2, column=0, sticky=tk.W)
        self.baudrate_var = tk.StringVar(value="460800")
        baudrates = ["300", "600", "1200", "2400", "4800", "9600", "14400", "19200", "38400", "57600", "115200", "230400", "460800"]
        ttk.Combobox(mainframe, textvariable=self.baudrate_var, values=baudrates, width=15).grid(row=2, column=1, sticky=tk.W)
        
        # 数据位
        ttk.Label(mainframe, text="数据位:").grid(row=3, column=0, sticky=tk.W)
        self.bytesize_var = tk.StringVar(value="8")
        bytesizes = ["5", "6", "7", "8"]
        ttk.Combobox(mainframe, textvariable=self.bytesize_var, values=bytesizes, width=15).grid(row=3, column=1, sticky=tk.W)
        
        # 停止位
        ttk.Label(mainframe, text="停止位:").grid(row=4, column=0, sticky=tk.W)
        self.stopbits_var = tk.StringVar(value="1")
        stopbits = ["1", "1.5", "2"]
        ttk.Combobox(mainframe, textvariable=self.stopbits_var, values=stopbits, width=15).grid(row=4, column=1, sticky=tk.W)
        
        # 校验位
        ttk.Label(mainframe, text="校验位:").grid(row=5, column=0, sticky=tk.W)
        self.parity_var = tk.StringVar(value="N")
        parities = ["N", "E", "O", "M", "S"]
        ttk.Combobox(mainframe, textvariable=self.parity_var, values=parities, width=15).grid(row=5, column=1, sticky=tk.W)
        
        # TCP参数设置
        ttk.Label(mainframe, text="TCP参数").grid(row=6, column=0, columnspan=2, sticky=tk.W, pady=(10, 0))
        
        # 工作模式
        self.mode_var = tk.StringVar(value="listen")
        mode_frame = ttk.Frame(mainframe)
        mode_frame.grid(row=7, column=0, columnspan=2, sticky=tk.W)
        ttk.Radiobutton(mode_frame, text="监听模式", variable=self.mode_var, value="listen", command=self.toggle_mode).pack(side=tk.LEFT)
        ttk.Radiobutton(mode_frame, text="发送模式", variable=self.mode_var, value="send", command=self.toggle_mode).pack(side=tk.LEFT)
        
        # TCP端口
        ttk.Label(mainframe, text="TCP端口:").grid(row=8, column=0, sticky=tk.W)
        self.tcp_port_var = tk.StringVar(value="5760")
        ttk.Entry(mainframe, textvariable=self.tcp_port_var, width=18).grid(row=8, column=1, sticky=tk.W)
        
        # TCP目标IP (仅在发送模式显示)
        self.ip_frame = ttk.Frame(mainframe)
        ttk.Label(self.ip_frame, text="目标IP:").grid(row=0, column=0, sticky=tk.W)
        self.ip_var = tk.StringVar(value="127.0.0.1")
        ttk.Entry(self.ip_frame, textvariable=self.ip_var, width=15).grid(row=0, column=1, sticky=tk.W)
        self.toggle_mode()  # 初始隐藏IP框
        
        # 操作按钮
        button_frame = ttk.Frame(mainframe)
        button_frame.grid(row=10, column=0, columnspan=2, pady=10)
        
        self.btn_open = ttk.Button(button_frame, text="打开", command=self.toggle_connection)
        self.btn_open.pack(side=tk.LEFT, padx=5)
        
        ttk.Button(button_frame, text="刷新串口", command=self.refresh_ports).pack(side=tk.LEFT, padx=5)
        
        # 状态显示
        self.status_var = tk.StringVar(value="就绪")
        ttk.Label(mainframe, textvariable=self.status_var, wraplength=300).grid(row=11, column=0, columnspan=2, sticky=tk.W, pady=5)
        self.status_var2 = tk.StringVar(value="PORTS")
        ttk.Label(mainframe, textvariable=self.status_var2, wraplength=300).grid(row=12, column=0, columnspan=2, sticky=tk.W, pady=5)
        # 绑定窗口关闭事件
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

        self.refresh_ports()
        
    def toggle_mode(self):
        """切换工作模式显示"""
        if self.mode_var.get() == "send":
            self.ip_frame.grid(row=9, column=0, columnspan=2, sticky=tk.W)
        else:
            self.ip_frame.grid_forget()
            
        # 更新桥接模式
        self.bridge.set_mode(self.mode_var.get())
    
    def refresh_ports(self):
        """刷新可用串口列表"""
        if(True):
            ports_info = []
            for port in serial.tools.list_ports.comports():
                # 组合端口号和描述
                description = f"{port.device} - {port.description}"
                # 如果描述为空，只显示端口号
                if not port.description or port.description == "n/a":
                    description = port.device
                ports_info.append(description)
                print(description)
            self.status_var2.set(str(ports_info))
            #self.port_combobox['values'] = ports_info
        if(True):
            ports = [port.device for port in serial.tools.list_ports.comports()]
            self.port_combobox['values'] = ports
            if ports and not self.port_var.get():
                self.port_var.set(ports[0])
    
    def toggle_connection(self):
        """打开/关闭连接"""
        if self.btn_open.cget('text') == "打开":
            # 获取参数
            port = self.port_var.get()
            try:
                baudrate = int(self.baudrate_var.get())
                bytesize = int(self.bytesize_var.get())
                stopbits = float(self.stopbits_var.get())
                parity = self.parity_var.get()
                tcp_port = int(self.tcp_port_var.get())
                ip = self.ip_var.get() if self.mode_var.get() == "send" else None
            except ValueError:
                self.status_var.set("参数错误: 请检查输入值")
                return
                
            # 打开连接
            success, msg = self.bridge.open(
                port, baudrate, bytesize, stopbits, parity, 
                tcp_port, ip
            )
            
            if success:
                self.btn_open.config(text="关闭")
                self.status_var.set(msg)
            else:
                self.status_var.set(msg)
        else:
            msg = self.bridge.close()
            self.status_var.set(msg)
            self.btn_open.config(text="打开")
    
    def update_ui(self, element, message):
        """更新UI界面"""
        if element == "status":
            self.status_var.set(message)
    
    def on_close(self):
        """关闭窗口时清理资源"""
        if self.btn_open.cget('text') == "关闭":
            self.bridge.close()
        self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    app = SerialTcpBridgeUI(root)
    root.mainloop()
