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
    """ Obtain the absolute path of resources, 
    supporting both the development environment and 
    the PyInstaller packaging environment """
    if hasattr(sys, '_MEIPASS'):  # packaging environment
        base_path = sys._MEIPASS
    else:  # development environment
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)

class SerialTcpBridge:
    def __init__(self, ui_callback=None):
        self.ser = None
        self.tcp_socket = None
        self.running = False
        self.mode = "listen"  # Default listen mode   "listen"/"send"
        self.ui_callback = ui_callback
        self.connection_thread = None
        self.forward_thread = None

    def open(self, port, baudrate, bytesize, stopbits, parity, tcp_port, ip=None):
        try:
            # Open serial port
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
            
            # Start TCP connection/listening thread
            self.connection_thread = threading.Thread(
                target=self._handle_connection if self.mode == "send" else self._handle_listening,
                daemon=True
            )
            self.connection_thread.start()
            
            return True, "Serial port opened"
        except Exception as e:
            return False, f"Serial port error: {str(e)}"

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
        return "All connections closed"

    def set_mode(self, mode):
        self.mode = mode

    def _handle_listening(self):
        """Listen mode: wait for TCP connection"""
        server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server.bind(('0.0.0.0', self.tcp_port))

        while self.running:
            try:
                server.listen(1)
                if self.ui_callback:
                    self.ui_callback("status", f"Waiting for TCP connection: {self.tcp_port}")
                conn, addr = server.accept()
                if self.ui_callback:
                    self.ui_callback("status", f"Connected: {addr[0]}:{addr[1]}")
                
                self.tcp_socket = conn
                self._start_forwarding()
                
                # Wait for connection interruption
                while self.running and self.forward_thread.is_alive():
                    time.sleep(0.5)
                    
                if self.ui_callback:
                    self.ui_callback("status", "TCP connection closed")
                    
            except Exception as e:
                if self.ui_callback and self.running:
                    self.ui_callback("status", f"Listen error: {str(e)}")
                time.sleep(1)
        server.close()

    def _handle_connection(self):
        """Send mode: actively connect to TCP server"""
        while self.running:
            try:
                if self.ui_callback:
                    self.ui_callback("status", f"Connecting: {self.ip}:{self.tcp_port}")
                
                self.tcp_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                self.tcp_socket.connect((self.ip, self.tcp_port))
                
                if self.ui_callback:
                    self.ui_callback("status", f"Connected: {self.ip}:{self.tcp_port}")
                
                self._start_forwarding()
                
                # Only wait for forwarding thread to complete, no longer send heartbeat
                while self.running and self.forward_thread and self.forward_thread.is_alive():
                    time.sleep(0.5)
                
                if self.ui_callback and self.running:
                    self.ui_callback("status", "TCP connection closed, reconnecting...")
                    
            except Exception as e:
                if self.ui_callback and self.running:
                    self.ui_callback("status", f"Connection error: {str(e)}, retrying in 5 seconds")
                time.sleep(5)

                
    def _start_forwarding(self):
        """Start data forwarding thread"""
        self.forward_thread = threading.Thread(target=self._forward_data, daemon=True)
        self.forward_thread.start()

    def _forward_data(self):
        """Forward data between serial and TCP"""
        try:
            while self.running and self.ser and self.ser.is_open and self.tcp_socket:
                # Serial -> TCP
                if self.ser.in_waiting > 0:
                    data = self.ser.read(self.ser.in_waiting)
                    self.tcp_socket.sendall(data)           
                # TCP -> Serial
                if self.tcp_socket in select.select([self.tcp_socket], [], [], 0.1)[0]:
                    data = self.tcp_socket.recv(4096)
                    if data:
                        self.ser.write(data)
        except Exception as e:
            if self.ui_callback:
                self.ui_callback("status", f"Forward error: {str(e)}")


class SerialTcpBridgeUI:
    def __init__(self, root):
        self.root = root
        self.bridge = SerialTcpBridge(ui_callback=self.update_ui)
        self.root.title("Serial-TCP Bridge")
        self.root.geometry("350x450")
        try:
            self.root.iconbitmap(resource_path("BL1.ico"))
        except:
            pass
        
        # Create main frame
        mainframe = ttk.Frame(root, padding="10")
        mainframe.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # Serial parameters
        ttk.Label(mainframe, text="Serial Parameters (manual input allowed)").grid(row=0, column=0, columnspan=2, sticky=tk.W)
        
        # Port
        ttk.Label(mainframe, text="Port:").grid(row=1, column=0, sticky=tk.W)
        self.port_var = tk.StringVar()
        self.port_combobox = ttk.Combobox(mainframe, textvariable=self.port_var, width=15)
        self.port_combobox.grid(row=1, column=1, sticky=tk.W)
        
        # Baudrate
        ttk.Label(mainframe, text="Baudrate:").grid(row=2, column=0, sticky=tk.W)
        self.baudrate_var = tk.StringVar(value="460800")
        baudrates = ["300", "600", "1200", "2400", "4800", "9600", "14400", "19200", "38400", "57600", "115200", "230400", "460800"]
        ttk.Combobox(mainframe, textvariable=self.baudrate_var, values=baudrates, width=15).grid(row=2, column=1, sticky=tk.W)
        
        # Data bits
        ttk.Label(mainframe, text="Data bits:").grid(row=3, column=0, sticky=tk.W)
        self.bytesize_var = tk.StringVar(value="8")
        bytesizes = ["5", "6", "7", "8"]
        ttk.Combobox(mainframe, textvariable=self.bytesize_var, values=bytesizes, width=15).grid(row=3, column=1, sticky=tk.W)
        
        # Stop bits
        ttk.Label(mainframe, text="Stop bits:").grid(row=4, column=0, sticky=tk.W)
        self.stopbits_var = tk.StringVar(value="1")
        stopbits = ["1", "1.5", "2"]
        ttk.Combobox(mainframe, textvariable=self.stopbits_var, values=stopbits, width=15).grid(row=4, column=1, sticky=tk.W)
        
        # Parity
        ttk.Label(mainframe, text="Parity:").grid(row=5, column=0, sticky=tk.W)
        self.parity_var = tk.StringVar(value="N")
        parities = ["N", "E", "O", "M", "S"]
        ttk.Combobox(mainframe, textvariable=self.parity_var, values=parities, width=15).grid(row=5, column=1, sticky=tk.W)
        
        # TCP parameters
        ttk.Label(mainframe, text="TCP Parameters").grid(row=6, column=0, columnspan=2, sticky=tk.W, pady=(10, 0))
        
        # Operation mode
        self.mode_var = tk.StringVar(value="listen")
        mode_frame = ttk.Frame(mainframe)
        mode_frame.grid(row=7, column=0, columnspan=2, sticky=tk.W)
        ttk.Radiobutton(mode_frame, text="Listen Mode", variable=self.mode_var, value="listen", command=self.toggle_mode).pack(side=tk.LEFT)
        ttk.Radiobutton(mode_frame, text="Send Mode", variable=self.mode_var, value="send", command=self.toggle_mode).pack(side=tk.LEFT)
        
        # TCP port
        ttk.Label(mainframe, text="TCP Port:").grid(row=8, column=0, sticky=tk.W)
        self.tcp_port_var = tk.StringVar(value="5760")
        ttk.Entry(mainframe, textvariable=self.tcp_port_var, width=18).grid(row=8, column=1, sticky=tk.W)
        
        # Target IP (only shown in send mode)
        self.ip_frame = ttk.Frame(mainframe)
        ttk.Label(self.ip_frame, text="Target IP:").grid(row=0, column=0, sticky=tk.W)
        self.ip_var = tk.StringVar(value="127.0.0.1")
        ttk.Entry(self.ip_frame, textvariable=self.ip_var, width=15).grid(row=0, column=1, sticky=tk.W)
        self.toggle_mode()  # Initially hide IP field
        
        # Operation buttons
        button_frame = ttk.Frame(mainframe)
        button_frame.grid(row=10, column=0, columnspan=2, pady=10)
        
        self.btn_open = ttk.Button(button_frame, text="Open", command=self.toggle_connection)
        self.btn_open.pack(side=tk.LEFT, padx=5)
        
        ttk.Button(button_frame, text="Refresh Ports", command=self.refresh_ports).pack(side=tk.LEFT, padx=5)
        
        # Status display
        self.status_var = tk.StringVar(value="Ready")
        ttk.Label(mainframe, textvariable=self.status_var, wraplength=300).grid(row=11, column=0, columnspan=2, sticky=tk.W, pady=5)
        self.status_var2 = tk.StringVar(value="PORTS")
        ttk.Label(mainframe, textvariable=self.status_var2, wraplength=300).grid(row=12, column=0, columnspan=2, sticky=tk.W, pady=5)
        # Bind window close event
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

        self.refresh_ports()
        
    def toggle_mode(self):
        """Toggle operation mode display"""
        if self.mode_var.get() == "send":
            self.ip_frame.grid(row=9, column=0, columnspan=2, sticky=tk.W)
        else:
            self.ip_frame.grid_forget()
            
        # Update bridge mode
        self.bridge.set_mode(self.mode_var.get())
    
    def refresh_ports(self):
        """Refresh available serial ports list"""
        if(True):
            ports_info = []
            for port in serial.tools.list_ports.comports():
                # Combine port number and description
                description = f"{port.device} - {port.description}"
                # If description is empty, only show port number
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
        """Open/Close connection"""
        if self.btn_open.cget('text') == "Open":
            # Get parameters
            port = self.port_var.get()
            try:
                baudrate = int(self.baudrate_var.get())
                bytesize = int(self.bytesize_var.get())
                stopbits = float(self.stopbits_var.get())
                parity = self.parity_var.get()
                tcp_port = int(self.tcp_port_var.get())
                ip = self.ip_var.get() if self.mode_var.get() == "send" else None
            except ValueError:
                self.status_var.set("Parameter error: Please check input values")
                return
                
            # Open connection
            success, msg = self.bridge.open(
                port, baudrate, bytesize, stopbits, parity, 
                tcp_port, ip
            )
            
            if success:
                self.btn_open.config(text="Close")
                self.status_var.set(msg)
            else:
                self.status_var.set(msg)
        else:
            msg = self.bridge.close()
            self.status_var.set(msg)
            self.btn_open.config(text="Open")
    
    def update_ui(self, element, message):
        """Update UI interface"""
        if element == "status":
            self.status_var.set(message)
    
    def on_close(self):
        """Clean up resources when closing window"""
        if self.btn_open.cget('text') == "Close":
            self.bridge.close()
        self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    app = SerialTcpBridgeUI(root)
    root.mainloop()
