# VR Emotion Recognition 2.0 (Emotion AI)

Dự án nhận diện biểu cảm khuôn mặt và cảm xúc thời gian thực phục vụ cho đồng bộ hóa Avatar trong môi trường VR. 
Đây là phiên bản nâng cấp (2.0) tập trung vào độ chính xác cao và cấu trúc module chuyên nghiệp.

## 🌟 Tính năng mới (v2.0)

- **DeepFace Engine:** Nhận diện cảm xúc với độ chính xác cao dùng mô hình CNN sâu.
- **Asian Face Adaptation (Score Boosting):** Khắc phục lỗi dữ liệu phương Tây, tăng cường độ nhạy nhận diện mỉm cười và nhíu mày cho người Châu Á.
- **Dynamic Ratio Calibration:** Nhấn phím `[C]` để AI tự động học kích thước xương mặt (Neutral State), từ đó scale (khuếch đại) độ nhạy của biểu cảm cho từng cá nhân cụ thể.
- **Pitch-Invariant Geometry:** Thuật toán tính độ trễ môi (Mouth Dip) cải tiến lấy mũi làm tâm, miễn nhiễm với sai số do cúi/ngẩng đầu.
- **Asynchronous Inference:** Chạy nhận diện cảm xúc luồng riêng để giữ FPS ổn định.
- **Data Logging:** Tự động ghi lại lịch sử biểu cảm phục vụ phân tích.
- **Unity 6 Support:** Script C# tối ưu cho phiên bản Unity mới nhất.
- **Modular Structure:** Phân tách rõ ràng giữa Tracking, AI và Networking.

## 📁 Cấu trúc thư mục

- `core/`: Thuật toán xử lý AI và Face Tracking.
- `network/`: Module truyền tải dữ liệu qua UDP.
- `logs/`: Lưu trữ dữ liệu cảm xúc đã ghi.
- `unity_scripts/`: Mã nguồn tích hợp vào Unity.
- `docs/`: Tài liệu kỹ thuật và hướng dẫn báo cáo.

## 🚀 Hướng dẫn nhanh

### 1. Cài đặt môi trường Python
Yêu cầu Python 3.10 để đạt độ ổn định tốt nhất.

```powershell
# Tạo môi trường ảo (khuyến nghị)
python -m venv venv
.\venv\Scripts\activate

# Cài đặt thư viện
pip install -r requirements.txt
```

### 2. Chạy chương trình
```powershell
python main.py
```

### 3. Tích hợp Unity
- Sao chép các file trong `unity_scripts/` vào dự án Unity 6.
- Gắn script `VR_UDP_Receiver` vào một GameObject.
- Gắn `AvatarExpressionDriver` vào Avatar của bạn.

## 👥 Nhóm phát triển
- **AI & Python Logic:** Antigravity (AI Assistant) & [Tên của bạn]
- **Avatar & Unity Integration:** [Tên người phụ trách Unity]
- **Documentation & Report:** [Tên người phụ trách báo cáo]

---
*Dự án phục vụ môn học Công nghệ Đa phương tiện.*
