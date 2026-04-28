# Hướng dẫn Tích hợp Unity (Dành cho thành viên phụ trách Avatar)

Tài liệu này hướng dẫn cách sử dụng các script C# có sẵn để điều khiển Avatar trong Unity 6.

## 1. Chuẩn bị trong Unity
- Đảm bảo dự án của bạn là **Unity 6** (hoặc 2022+).
- Sao chép 2 file vào thư mục `Scripts/` trong dự án:
  - `VR_UDP_Receiver.cs`
  - `AvatarExpressionDriver.cs`

## 2. Thiết lập nhận dữ liệu
1. Tạo một GameObject trống (Empty Object), đặt tên là `UDP_Manager`.
2. Gắn script `VR_UDP_Receiver` vào `UDP_Manager`.
3. Giữ nguyên port mặc định là `8765` (trừ khi thay đổi trong Python).

## 3. Điều khiển Avatar
1. Chọn GameObject chứa Avatar của bạn (đảm bảo Avatar có **SkinnedMeshRenderer** với các Blendshapes).
2. Gắn script `AvatarExpressionDriver` vào GameObject này.
3. Kéo thả `UDP_Manager` vào ô **Data Receiver**.
4. Kéo thả mesh của Avatar (có blendshapes) vào ô **Target Mesh**.
5. Kéo thả Xương Đầu (thường là xương **Head** trong Armature) vào ô **Head Bone**.

## 4. Cấu hình Mappings (Quan trọng)
Trong phần **Blendshape Mappings** trên Inspector, bạn nhấn dấu `+` để thêm các ánh xạ sau:

| Source Feature | Blendshape Name (Tên trong Mesh của bạn) | Multiplier |
| :--- | :--- | :--- |
| **MouthOpen** | `JawOpen` hoặc `mouthOpen` | 100 |
| **Smile** | `mouthSmile` hoặc `Smile` | 100 |
| **BrowRaise** | `browOuterUp` hoặc `BrowRaise` | 100 |
| **EyeBlinkLeft** | `eyeBlinkLeft` | 100 |
| **EyeBlinkRight** | `eyeBlinkRight` | 100 |

*Lưu ý: Tên Blendshape phải chính xác tuyệt đối với tên trong file 3D của Avatar.*

## 5. Tinh chỉnh
- **Smooth Speed:** Tăng giá trị này (ví dụ 25-30) nếu muốn Avatar phản ứng tức thì. Giảm đi (10-15) nếu muốn Avatar chuyển động mượt mà, từ tốn hơn.
- **Multiplier:** Nếu biểu cảm của Avatar bị quá đà hoặc quá yếu, hãy chỉnh thông số này.
- **Head Rotation Settings:** 
  - Nếu đầu Avatar xoay ngược hướng (ví dụ bạn quay sang trái nhưng Avatar quay sang phải), hãy đổi dấu giá trị tương ứng trong **Head Rotation Multiplier** (ví dụ từ `1` thành `-1`).
  - **Head Smooth Speed:** Điều chỉnh độ nhạy khi xoay đầu.

## 6. Khắc phục sự cố
- **Không thấy Avatar nhúc nhích:** 
  - Kiểm tra xem chương trình Python đã chạy chưa.
  - Kiểm tra Firewall của Windows có chặn port `8765` không.
  - Tích chọn **Show Debug Log** trong `VR_UDP_Receiver` để xem dữ liệu có về tới Unity không.
