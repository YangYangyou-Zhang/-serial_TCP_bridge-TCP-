项目名称
串口TCP桥 (Serial TCP Bridge)
归属于OpenIPIS子项目 Belongs to the OpenIPIS sub-project

项目描述
该项目是一个用于将串口数据转发到TCP接口服务器或创建本地TCP服务器以提供串口与TCP转换连接的工具。当前版本主要用于解决在某些地面站通过USB连接ELRS时导致高频头重启断连的问题。
Project Description
This project is a tool designed to forward serial port data to a TCP interface server or create a local TCP server to provide a conversion connection between serial port and TCP. The current version is primarily aimed at addressing the issue of high-frequency head restart and disconnection that occurs when connecting ELRS via USB in certain ground stations.

安装依赖
在运行项目前，请确保安装了以下Python库：
pyserial
可以通过以下命令安装依赖：
pip install pyserial
注意：tkinter通常是Python标准库的一部分，无需单独安装。
Install dependencies
Before running the project, please ensure that the following Python libraries are installed:
pyserial
You can install dependencies using the following command:
pip install pyserial
Note: tkinter is usually part of the Python standard library and does not require separate installation.

功能说明
打开串口：用户可以选择串口设备及其参数（如波特率、数据位、停止位、校验位等），并根据工作模式启动与TCP服务器的连接或监听。
数据转发：在串口与TCP服务器之间双向转发数据。
状态显示：通过UI界面显示当前的工作状态。
工作模式：
监听模式：创建本地TCP服务器，等待TCP客户端连接。
发送模式：主动连接到远程TCP服务器，转发串口数据。
Functional Description
Open serial port: Users can select the serial port device and its parameters (such as baud rate, data bits, stop bits, parity bits, etc.), and initiate a connection or listen to the TCP server according to the working mode.
Data forwarding: Bidirectionally forwarding data between the serial port and the TCP server.
Status display: Display the current working status through the UI interface.
Working mode:
Listening mode: Create a local TCP server and wait for TCP client connections.
Sending mode: Actively connect to a remote TCP server and forward serial port data.

使用方法
中文使用方法
运行程序。程序将会打开一个GUI界面。
选择串口设备及其参数。
设置TCP连接参数。
根据需要选择工作模式（监听或发送）。
点击“打开”按钮启动数据转发。
可以通过“刷新串口”按钮刷新可用串口列表。
点击“关闭”按钮停止数据转发。
English Usage Method
Run the program. A GUI interface will be opened.
Select the serial port device and its parameters.
Set the TCP connection parameters.
Choose the operation mode (listen or send) according to your needs.
Click the “Open” button to start data forwarding.
You can click the “Refresh Serial Port” button to refresh the list of available serial ports.
Click the “Close” button to stop data forwarding.

注意事项
确保串口设备已正确连接，并在系统中显示。
根据实际应用场景设置正确的TCP端口号和目标IP地址。
如果在监听模式下运行，确保没有其他服务占用指定的TCP端口。
Precautions
Ensure that the serial device is properly connected and displayed in the system.
Set the correct TCP port number and target IP address according to the actual application scenario.
If running in listening mode, ensure that no other services are occupying the specified TCP port.