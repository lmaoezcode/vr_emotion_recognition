import os
os.environ['TF_CPP_MIN_LOG_LEVEL'] = '2'  # Ẩn log của TensorFlow
os.environ['TF_ENABLE_ONEDNN_OPTS'] = '0'

import sys
sys.stdout.reconfigure(encoding='utf-8')
import cv2
import time
import threading
from collections import deque
import mediapipe as mp
import logging
import traceback
from datetime import datetime

# Tạo thư mục log nếu chưa có
if not os.path.exists('logs'):
    os.makedirs('logs')

# ---------------------------------------------------------
# HỆ THỐNG LOGGING CHUYÊN NGHIỆP (Dual-Log System)
# ---------------------------------------------------------
if not os.path.exists('logs'):
    os.makedirs('logs')

formatter = logging.Formatter('%(asctime)s - %(levelname)s - [%(name)s] %(message)s')

# Logger 1: Chẩn đoán Camera
camera_logger = logging.getLogger("Hardware")
h1 = logging.FileHandler('logs/camera_diagnostics.log', encoding='utf-8')
h1.setFormatter(formatter)
camera_logger.addHandler(h1)
camera_logger.setLevel(logging.INFO)

# Logger 2: Vận hành ứng dụng (Bao gồm ghi lỗi hệ thống)
app_logger = logging.getLogger("System")
h2 = logging.FileHandler('logs/app_sessions.log', encoding='utf-8')
h2.setFormatter(formatter)
app_logger.addHandler(h2)
app_logger.setLevel(logging.INFO)

def handle_exception(exc_type, exc_value, exc_traceback):
    """Bắt và ghi lại mọi lỗi Crash vào file log thay vì chỉ hiện ở Terminal."""
    if issubclass(exc_type, KeyboardInterrupt):
        sys.__excepthook__(exc_type, exc_value, exc_traceback)
        return
    app_logger.critical("HỆ THỐNG CRASH! Lỗi chưa xử lý:", exc_info=(exc_type, exc_value, exc_traceback))

sys.excepthook = handle_exception

mp_drawing = mp.solutions.drawing_utils
mp_drawing_styles = mp.solutions.drawing_styles
from core.face_processor import FaceProcessor
from core.emotion_engine import EmotionEngine
from network.streamer import UdpStreamer

class VREmotionApp:
    """
    Ứng dụng chính điều phối việc tracking khuôn mặt, nhận diện cảm xúc 
    và truyền dữ liệu sang Unity.
    """
    
    def __init__(self):
        app_logger.info("=== KHỞI TẠO PHIÊN LÀM VIỆC MỚI ===")
        # Khởi tạo các module
        self.processor = FaceProcessor()
        self.emotion_engine = EmotionEngine(enable_logging=False)
        self.streamer = UdpStreamer(host="127.0.0.1", port=8765)
        app_logger.info(f"Mạng: {self.streamer.host}:{self.streamer.port}")
        
        # Biến trạng thái
        self.running = False
        self.frame = None
        self.expressions = None # Lưu expressions để luồng Emotion truy cập
        self.latest_payload = {}
        
        # Biến để tính toán FPS trung bình
        self.fps_queue = deque(maxlen=30)
        
        # Khởi tạo luồng cho Emotion AI (vì DeepFace chạy khá nặng)
        self.emotion_thread = threading.Thread(target=self._emotion_worker, daemon=True)

    def _emotion_worker(self):
        """Luồng chạy ngầm để nhận diện cảm xúc mà không gây lag camera."""
        while self.running:
            if self.frame is not None:
                # Copy frame để tránh xung đột dữ liệu
                frame_to_analyze = self.frame.copy()
                # Truyền kèm expressions mới nhất để filter
                self.emotion_engine.analyze_frame(frame_to_analyze, self.expressions)
            
            # Nghỉ một chút để giảm tải CPU (khoảng 5-10 lần/giây là đủ cho cảm xúc)
            time.sleep(0.1)

    def run(self):
        """Chạy vòng lặp chính với cơ chế quét camera chống lỗi cao cấp."""
        print("[App] Đang quét thiết bị Camera...")
        camera_logger.info("Bắt đầu quy trình quét Camera đa tầng.")
        
        cap = None
        # Quét Camera với độ ưu tiên Backend trên Windows
        backends = [cv2.CAP_DSHOW, cv2.CAP_MSMF, cv2.CAP_ANY]
        
        for cam_index in range(3):
            if cap is not None: break
            
            for api in backends:
                camera_logger.info(f"Thử Camera index {cam_index} với API {api}")
                temp_cap = cv2.VideoCapture(cam_index, api)
                
                if temp_cap.isOpened():
                    # Cấu hình nhanh để "đánh thức" camera
                    temp_cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
                    temp_cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
                    temp_cap.set(cv2.CAP_PROP_FPS, 30)
                    
                    # Đọc thử liên tục 5 frame để kiểm tra độ ổn định
                    success_count = 0
                    for _ in range(5):
                        ret, _ = temp_cap.read()
                        if ret: success_count += 1
                        time.sleep(0.1)
                    
                    if success_count >= 2: # Ít nhất 2 frame thành công
                        camera_logger.info(f"CHẤP NHẬN: Camera {cam_index} hoạt động qua API {api}")
                        app_logger.info(f"Camera được chọn: Index {cam_index} (API:{api})")
                        cap = temp_cap
                        break
                    else:
                        camera_logger.warning(f"LOẠI BỎ: Camera {cam_index} không trả về dữ liệu hình ảnh.")
                
                temp_cap.release()

        if cap is None or not cap.isOpened():
            err_msg = "Không tìm thấy bất kỳ Camera nào đang hoạt động!"
            print(f"[Error] {err_msg}")
            camera_logger.error(err_msg)
            app_logger.error(err_msg)
            return

        self.running = True
        self.emotion_thread.start()
        
        print("[App] Hệ thống sẵn sàng!")
        print("[App] Nhấn 'Q' để thoát.")
        
        prev_time = 0
        retry_count = 0
        
        try:
            while cap.isOpened():
                success, image = cap.read()
                if not success:
                    retry_count += 1
                    camera_logger.warning(f"Rớt frame hình ảnh ({retry_count}/15)")
                    if retry_count > 15:
                        camera_logger.error("Kết nối vật lý với Camera bị ngắt.")
                        break
                    time.sleep(0.01)
                    continue
                else:
                    retry_count = 0

                # Lấy kích thước ảnh ngay từ đầu để dùng cho HUD/Calibration
                img_h, img_w, _ = image.shape

                # Quay gương hình ảnh cho tự nhiên
                image = cv2.flip(image, 1)
                self.frame = image  # Cập nhật frame cho luồng Emotion
                
                # 1. Xử lý Landmark Tracking (Chạy mỗi frame - Rất nhanh)
                rgb_image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
                detected, expressions, head_pose, landmarks = self.processor.process_frame(rgb_image)
                self.expressions = expressions 
                
                # Trong mọi trường hợp, tiếp tục gửi toàn bộ frame cho DeepFace
                # để OpenCV tự căn chỉnh (Align) thay vì cắt thủ công dễ sai lệch
                
                # 3. Lấy cảm xúc mới nhất từ luồng phụ
                emotion, emotion_score = self.emotion_engine.get_latest()
                
                # 3. Tính toán FPS (sử dụng FPS trung bình)
                curr_time = time.time()
                instant_fps = 1 / (curr_time - prev_time) if (curr_time - prev_time) > 0 else 0
                prev_time = curr_time
                self.fps_queue.append(instant_fps)
                fps = sum(self.fps_queue) / len(self.fps_queue) if len(self.fps_queue) > 0 else 0
                
                # 4. Đóng gói dữ liệu gửi sang Unity
                if detected:
                    payload = {
                        "face_detected": True,
                        "emotion": emotion,
                        "emotion_score": emotion_score,
                        "fps": round(fps, 1),
                        **expressions, # Giải nén mouth_open, smile, etc.
                        **head_pose    # Giải nén pitch_head, yaw_head, roll_head
                    }
                else:
                    payload = {
                        "face_detected": False,
                        "emotion": "neutral",
                        "emotion_score": 0.0,
                        "fps": round(fps, 1),
                        "pitch_head": 0.0,
                        "yaw_head": 0.0,
                        "roll_head": 0.0
                    }
                
                self.streamer.send_data(payload)
                
                # 5. Hiển thị Giao diện HUD chuyên nghiệp (Futuristic Scanning UI)
                if detected:
                    # HIỂN THỊ THÔNG SỐ (Professional Styling - KHÔNG LỚP PHỦ XÁM)
                    y = 35
                    line_h = 28
                    font = cv2.FONT_HERSHEY_DUPLEX
                    
                    # Cấu hình màu sắc Cảm xúc
                    emo_colors = {
                        "happy": (0, 255, 0),     # Xanh lá
                        "sad": (255, 100, 50),    # Xanh dương
                        "angry": (0, 0, 255),     # Đỏ
                        "fear": (200, 0, 200),    # Tím
                        "surprise": (0, 255, 255),# Vàng
                        "neutral": (200, 200, 200),
                        "disgust": (0, 150, 0)
                    }
                    status_color = emo_colors.get(emotion.lower(), (255, 255, 255))

                    # Tiêu đề hệ thống
                    cv2.putText(image, "BIOMETRIC SCAN V2.0", (15, y), cv2.FONT_HERSHEY_TRIPLEX, 0.7, (0, 255, 255), 2)
                    y += 45
                    
                    # Nhóm: Emotion AI
                    cv2.putText(image, "[ EMOTION AI ]", (10, y), font, 0.5, (200, 200, 200), 1)
                    y += 25
                    cv2.putText(image, f"Status: {emotion.upper()}", (20, y), font, 0.6, status_color, 2)
                    y += line_h
                    cv2.putText(image, f"Confidence: {emotion_score:.2%}", (20, y), font, 0.6, (255, 255, 255), 1)
                    y += 40

                    # Nhóm: Micro-Expressions (văn bản)
                    cv2.putText(image, "[ MICRO-EXPRESSIONS ]", (10, y), font, 0.5, (200, 200, 200), 1)
                    y += 25
                    cv2.putText(image, f"Smile: {expressions['smile']:.2f}", (20, y), font, 0.5, (255, 255, 0), 1)
                    y += line_h
                    cv2.putText(image, f"Mouth Open: {expressions['mouth_open']:.2f}", (20, y), font, 0.5, (255, 255, 0), 1)
                    y += line_h
                    cv2.putText(image, f"Brows Raise: {expressions['brow_raise']:.2f}", (20, y), font, 0.5, (255, 255, 0), 1)
                    y += line_h
                    cv2.putText(image, f"Brows Furrow: {expressions['brow_furrow']:.2f}", (20, y), font, 0.5, (255, 255, 0), 1)
                    y += line_h
                    cv2.putText(image, f"Mouth Dip: {expressions['mouth_dip']:.2f}", (20, y), font, 0.5, (255, 255, 0), 1)
                    y += 40

                    # Nhóm: Head Pose (Orientation)
                    cv2.putText(image, "[ HEAD ORIENTATION ]", (10, y), font, 0.5, (200, 200, 200), 1)
                    y += 25
                    cv2.putText(image, f"Pitch: {head_pose['pitch_head']:.1f}", (20, y), font, 0.5, (255, 255, 255), 1)
                    y += line_h
                    cv2.putText(image, f"Yaw  : {head_pose['yaw_head']:.1f}", (20, y), font, 0.5, (255, 255, 255), 1)
                    y += line_h
                    cv2.putText(image, f"Roll : {head_pose['roll_head']:.1f}", (20, y), font, 0.5, (255, 255, 255), 1)
                    
                    # SYSTEM INFOS (Dưới góc)
                    cv2.putText(image, f"SYS FPS: {fps:.1f}", (10, 415), font, 0.5, (0, 255, 255), 1)
                    cv2.putText(image, "HOTKEY: [C] CALIBRATE", (10, 440), font, 0.5, (255, 255, 0), 1)
                    cv2.putText(image, "HOTKEY: [Q] EXIT", (10, 465), font, 0.5, (0, 0, 255), 1)

                    # HIỂN THỊ TRẠNG THÁI CALIBRATION
                    if self.processor.is_calibrating:
                        # Tạo hiệu ứng nhấp nháy cho chữ Calibrating
                        if int(time.time() * 2) % 2 == 0:
                            cv2.putText(image, "CALIBRATING...", (img_w // 2 - 100, img_h // 2), font, 1.0, (0, 255, 255), 2)
                        cv2.rectangle(image, (img_w // 2 - 110, img_h // 2 + 20), (img_w // 2 + 110, img_h // 2 + 40), (255, 255, 255), 1)
                        progress = len(self.processor.calibration_samples) / self.processor.max_samples
                        cv2.rectangle(image, (img_w // 2 - 110, img_h // 2 + 20), (img_w // 2 - 110 + int(220 * progress), img_h // 2 + 40), (0, 255, 255), -1)

                # Luôn vẽ Face Mesh nếu có detected để tăng tính VR (Realistic)
                if detected and landmarks:
                    mp_drawing.draw_landmarks(
                        image=image,
                        landmark_list=landmarks,
                        connections=mp.solutions.face_mesh.FACEMESH_TESSELATION,
                        landmark_drawing_spec=None,
                        connection_drawing_spec=mp_drawing_styles.get_default_face_mesh_tesselation_style()
                    )                 

                cv2.imshow('VR Emotion AI v2.0 - PROFESSIONAL HUD', image)
                
                key = cv2.waitKey(5) & 0xFF
                if key == ord('q'):
                    break
                elif key == ord('c'):
                    self.processor.request_calibration()
                    
        finally:
            self.running = False
            if cap is not None:
                cap.release()
            cv2.destroyAllWindows()
            
            avg_fps = sum(self.fps_queue) / len(self.fps_queue) if self.fps_queue else 0
            app_logger.info(f"PHIÊN KẾT THÚC. FPS trung bình: {avg_fps:.1f}")
            print("[App] Đã đóng ứng dụng.")

if __name__ == "__main__":
    try:
        app = VREmotionApp()
        app.run()
    except Exception as e:
        app_logger.error(f"Lỗi khởi động ứng dụng: {e}")
        app_logger.error(traceback.format_exc())
        print(f"[Fatal Error] Đã xảy ra lỗi nghiêm trọng. Kiểm tra logs/app_sessions.log để biết chi tiết.")
