import socket
import json
from typing import Any, Dict

class UdpStreamer:
    """
    Module gửi dữ liệu biểu cảm khuôn mặt qua giao thức UDP.
    Sử dụng định dạng JSON để dễ dàng tích hợp với Unity.
    """
    
    def __init__(self, host: str = "127.0.0.1", port: int = 8765):
        self.host = host
        self.port = port
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        print(f"[Network] Khởi tạo UDP Streamer tại {host}:{port}")

    def send_data(self, data: Dict[str, Any]):
        """
        Gửi dữ liệu dưới dạng JSON qua UDP.
        """
        try:
            # Chuyển data sang chuỗi JSON và encode sang bytes
            message = json.dumps(data).encode('utf-8')
            self.sock.sendto(message, (self.host, self.port))
        except Exception as e:
            print(f"[Network] Lỗi gửi dữ liệu UDP: {e}")

    def __del__(self):
        """Đóng socket khi object bị hủy."""
        self.sock.close()
