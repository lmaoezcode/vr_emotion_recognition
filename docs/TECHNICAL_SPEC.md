# Tài liệu Kỹ thuật: Hệ thống Nhận diện Cảm xúc VR v2.0

Tài liệu này cung cấp thông tin chi tiết về các thuật toán và kiến trúc hệ thống phục vụ cho việc làm báo cáo bài tập lớn và thiết kế slide thuyết trình.

## 1. Kiến trúc hệ thống (System Architecture)

Hệ thống hoạt động theo mô hình **Producer-Consumer** sử dụng đa luồng (Multi-threading):
- **Producer (Python):** Thu nhận hình ảnh từ Webcam, trích xuất đặc trưng và nhận diện cảm xúc.
- **Consumer (Unity):** Nhận dữ liệu qua UDP và điều khiển Avatar.

### Luồng xử lý (Data Flow):
1. **Camera Stream:** Thu frame BGR từ OpenCV.
2. **Face Mesh (MediaPipe):** Trích xuất tọa độ 468 điểm landmark. (Chạy real-time trên luồng chính).
3. **Emotion AI (DeepFace):** Sử dụng mạng CNN sâu để phân tích cảm xúc từ khuôn mặt. (Chạy luồng phụ để không block FPS).
4. **Networking:** Đóng gói JSON và gửi qua UDP.
5. **Unity Driver:** Giải mã JSON và áp dụng `Mathf.Lerp` để làm mượt biểu cảm Avatar.

## 2. Công nghệ Emotion AI (CNN)

Dự án sử dụng thư viện **DeepFace**, một framework mạnh mẽ cho nhận diện khuôn mặt và cảm xúc.

### Bảng so sánh mô hình (Dành cho báo cáo):

| Tiêu chí | MiniXception (Lightweight) | DeepFace (VGG-Face/CNN) |
| :--- | :--- | :--- |
| **Độ chính xác** | Trung bình (65-70%) | **Cao (>85%)** |
| **Độ phức tạp** | Thấp (Khoảng 2.1M params) | Cao (Phức tạp hơn) |
| **Tốc độ (FPS)** | Rất nhanh (30-60 FPS) | Trung bình (10-20 FPS) |
| **Khả năng chịu lỗi** | Dễ bị nhiễu do ánh sáng | **Bền bỉ hơn với sự thay đổi góc mặt** |

**Quyết định:** Chọn mô hình sâu của DeepFace kết hợp với kỹ thuật **Asynchronous Inference** để vừa đảm bảo độ chính xác (Accuracy), vừa giữ được sự mượt mà (Smoothness) của chuyển động landmarks.

## 3. Các đặc trưng biểu cảm (Hand-crafted Features & Dynamic Calibration)

Ngoài cảm xúc tổng quát, hệ thống tính toán 7 chỉ số biểu cảm (Micro-expressions) dựa trên tọa độ landmarks:

1. **Mouth Open:** Tỷ lệ khoảng cách giữa hai môi trong.
2. **Smile:** Khoảng cách giữa khóe miệng trái `61` và phải `291`.
3. **Brow Raise:** Trung bình khoảng cách từ chân mày tới đỉnh mắt.
4. **Brow Furrow:** Khoảng cách giữa hai đầu chân mày trong. Kích hoạt khi chân mày co lại (dấu hiệu tức giận).
5. **Mouth Dip:** Áp dụng phương pháp **Nose-centric Geometric Algorithm**. So sánh tỷ lệ Euclidean từ chóp mũi đến 2 mép miệng so với từ chóp mũi đến giữa môi dưới. Phương pháp này cung cấp đặc tính **Pitch-Invariant** (miễn nhiễm góc ngẩng đầu), đảm bảo chỉ nhận diện đúng hành động trĩu mép (Sadness).
6. **Eye Blink:** Sử dụng **EAR (Eye Aspect Ratio)** theo công thức chuẩn.

### Công nghệ Dynamic Calibration (Tự động đo lường độ nhạy)
Được kích hoạt bằng phím `[C]`, AI sẽ học và ghi nhớ tỉ lệ khoảng cách xương mặt của người dùng ở trạng thái Neutral (Bình thường) trong 30 frames liên tiếp. Hệ thống sau đó áp dụng hệ số khuếch đại (Scaler) động so với mốc Zero mới, đảm bảo mọi khuôn mặt hẹp hay chuyển động cơ mỏng nhất (Micro-expression) đều dễ dàng chạm ngưỡng 1.0 (Blendshape Max).

## 4. Công nghệ Asian Face Adaptation (Score Boosting)

Sử dụng mạng CNN DeepFace (`backend='opencv'`) để quét toàn bộ bức ảnh thay vì cắt ROI hẹp, giữ nguyên khả năng Face Alignment tinh vi của OpenCV. 
Đồng thời, áp dụng thuật toán bù trừ **Score Boosting**: Kết hợp trực tiếp dữ liệu cơ diện (Landmark) vào mạng Nơ-ron. Ví dụ: Nếu DeepFace phân vân cảm xúc Sad chỉ đạt 20%, nhưng tín hiệu `mouth_dip` từ MediaPipe lớn hơn 0.2, hệ thống sẽ tự động Boost thêm % vào biến Sad giúp nó lật kèo thành Dominant Emotion. Phương pháp này khắc phục hoàn toàn điểm yếu dữ liệu huấn luyện (Training Data) bị lệch về khuôn mẫu phương Tây của DeepFace.

## 5. Giao thức truyền tin (UDP Payload)

```json
{
  "face_detected": true,
  "emotion": "sad",
  "emotion_score": 0.94,
  "mouth_open": 0.12,
  "smile": 0.05,
  "brow_raise": 0.00,
  "brow_furrow": 0.35,
  "mouth_dip": 0.85,
  "eye_blink_left": 0.0,
  "eye_blink_right": 0.0,
  "pitch_head": 12.5,
  "yaw_head": -5.2,
  "roll_head": 1.1,
  "fps": 28.5
}
```
