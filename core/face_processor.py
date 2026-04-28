import cv2
import mediapipe as mp
import numpy as np
from typing import Dict, List, Tuple, Any

# Khởi tạo MediaPipe Face Mesh
mp_face_mesh = mp.solutions.face_mesh

class FaceProcessor:
    """
    Lớp xử lý hình ảnh khuôn mặt để trích xuất các landmark và tính toán biểu cảm.
    Sử dụng MediaPipe Face Mesh với 468 điểm landmark.
    """
    
    # Chỉ số các điểm landmark quan trọng (indices)
    # Tham khảo: https://github.com/google/mediapipe/blob/master/mediapipe/modules/face_geometry/data/canonical_face_model_uv_visualization.png
    LEFT_EYE = [33, 160, 158, 133, 153, 144]
    RIGHT_EYE = [362, 385, 387, 263, 373, 380]
    MOUTH_INNER_TOP = 13
    MOUTH_INNER_BOTTOM = 14
    MOUTH_LEFT = 61
    MOUTH_RIGHT = 291
    LIPS_OUTER_TOP = 0
    LIPS_OUTER_BOTTOM = 17
    LEFT_BROW_TOP = 105
    RIGHT_BROW_TOP = 334
    CHIN = 152
    FOREHEAD = 10
    # Các điểm hỗ trợ bổ sung cho Angry/Sad
    BROW_INNER_L = 107
    BROW_INNER_R = 336
    MOUTH_CORNER_L = 61
    MOUTH_CORNER_R = 291
    LOWER_LIP_CENTER = 17

    def __init__(self, min_detection_confidence=0.5, min_tracking_confidence=0.5):
        self.face_mesh = mp_face_mesh.FaceMesh(
            max_num_faces=1,
            refine_landmarks=True,
            min_detection_confidence=min_detection_confidence,
            min_tracking_confidence=min_tracking_confidence
        )
        
        # Ma trận điểm 3D mẫu trên khuôn mặt Canonical Face
        self.face_3d = np.array([
            [0.0, 0.0, 0.0],            # Mũi (1)
            [0.0, -330.0, -65.0],       # Cằm (152)
            [-225.0, 170.0, -135.0],    # Khóe mắt trái (33)
            [225.0, 170.0, -135.0],     # Khóe mắt phải (263)
            [-150.0, -150.0, -125.0],   # Khóe miệng trái (61)
            [150.0, -150.0, -125.0]     # Khóe miệng phải (291)
        ], dtype=np.float64)

        # Biến phục vụ Smoothing và Calibration
        self.smoothing_factor = 0.3 # Mức cân bằng như yêu cầu
        self.prev_expressions = {}
        self.neutral_offsets = {}
        self.is_calibrating = False
        self.calibration_samples = []
        self.max_samples = 30 # Khoảng 1 giây nếu chạy 30 FPS

    def process_frame(self, frame_rgb: np.ndarray) -> Tuple[bool, Dict[str, float], Dict[str, float], Any]:
        """
        Xử lý một frame hình ảnh và trả về các chỉ số biểu cảm, trục xoay đầu và raw landmarks.
        """
        results = self.face_mesh.process(frame_rgb)
        
        if not results.multi_face_landmarks:
            return False, {}, {}, None

        face_landmarks_proto = results.multi_face_landmarks[0]
        landmarks = face_landmarks_proto.landmark
        
        # Lấy kích thước ảnh thật để tính PnP
        img_h, img_w, _ = frame_rgb.shape
        
        # Chuyển đổi landmark sang list tọa độ (x, y) để dễ tính toán
        points = [(l.x, l.y) for l in landmarks]
        
        if len(points) < 468:
            return False, {}, {}, None
        
        # Độ cao khuôn mặt dùng để chuẩn hóa (normalization) các khoảng cách
        face_height = self._distance(points[self.FOREHEAD], points[self.CHIN])
        
        # 1. Độ mở của miệng (Mouth Open)
        # Tính bằng khoảng cách giữa môi trên và môi dưới bên trong
        mouth_gap = self._distance(points[self.MOUTH_INNER_TOP], points[self.MOUTH_INNER_BOTTOM])
        mouth_open = self._clamp((mouth_gap / face_height - 0.02) / 0.12)

        # 2. Độ cười (Smile)
        # Tính bằng khoảng cách giữa hai khóe miệng
        mouth_width = self._distance(points[self.MOUTH_LEFT], points[self.MOUTH_RIGHT])
        # Nhạy hơn: tỷ lệ lúc bình thường khoảng 0.25 (châu á nhỏ hơn), khi cười mỉm là 0.30
        smile = self._clamp((mouth_width / face_height - 0.25) / 0.08)

        # 3. Độ nhướng chân mày (Brow Raise)
        # Tính trung bình khoảng cách từ chân mày tới điểm cao nhất của mắt
        # Ở đây dùng đơn giản là khoảng cách từ trán tới điểm giữa chân mày (giả định)
        brow_height_l = self._distance(points[self.LEFT_BROW_TOP], points[self.LEFT_EYE[1]])
        brow_height_r = self._distance(points[self.RIGHT_BROW_TOP], points[self.RIGHT_EYE[1]])
        brow_avg = (brow_height_l + brow_height_r) / 2.0
        # Hạ base xuống 0.16 và khoảng chia nhỏ lại 0.04 để nhạy hơn
        brow_raise = self._clamp((brow_avg / face_height - 0.16) / 0.04)

        # 4 & 5. Độ nháy mắt (Eye Blink)
        # Sử dụng Eye Aspect Ratio (EAR)
        left_ear = self._calculate_ear(self.LEFT_EYE, points)
        right_ear = self._calculate_ear(self.RIGHT_EYE, points)
        
        # Chuyển EAR thành độ nhắm mắt (0: mở, 1: nhắm)
        eye_blink_left = self._clamp((0.30 - left_ear) / 0.15)
        eye_blink_right = self._clamp((0.30 - right_ear) / 0.15)
        
        # 6. Cau mày (Brow Furrow) - Dùng cho Angry
        # Tính khoảng cách giữa hai đầu chân mày trong
        brow_furrow_dist = self._distance(points[self.BROW_INNER_L], points[self.BROW_INNER_R])
        # Nâng Threshold lên 0.13 (phù hợp người nét rộng) và chia cho 0.03 để ghi nhận cả những cái nhíu nhẹ
        brow_furrow = self._clamp((0.13 - brow_furrow_dist / face_height) / 0.03)

        # 7. Khóe miệng trĩu (Mouth Corner Dip) - Dùng cho Sad
        # (Nose-centric Algorithm): Tính khoảng cách Euclidean từ chóp mũi (1) đến khóe miệng và chóp môi dưới
        corner_to_nose_l = self._distance(points[self.MOUTH_CORNER_L], points[1])
        corner_to_nose_r = self._distance(points[self.MOUTH_CORNER_R], points[1])
        lip_to_nose = self._distance(points[self.LOWER_LIP_CENTER], points[1])
        
        corner_to_nose_avg = (corner_to_nose_l + corner_to_nose_r) / 2.0
        
        # Tỉ lệ Khoảng cách Mép Miệng vs Khoảng cách tâm môi
        # Khi ngẩng cằm, tỉ lệ này không đổi (Pitch Invariant)
        # Khi buồn, mép miệng kéo xuống làm góc mở xa mũi hơn -> tỉ lệ tăng lên!
        dip_ratio = corner_to_nose_avg / (lip_to_nose + 1e-6)
        
        # Kích hoạt khi dip_ratio vượt giới hạn thông thường (khoảng 0.82)
        mouth_dip = self._clamp((dip_ratio - 0.82) / 0.08)

        expressions = {
            "mouth_open": round(mouth_open, 3),
            "smile": round(smile, 3),
            "brow_raise": round(brow_raise, 3),
            "brow_furrow": round(brow_furrow, 3),
            "mouth_dip": round(mouth_dip, 3),
            "eye_blink_left": round(eye_blink_left, 3),
            "eye_blink_right": round(eye_blink_right, 3)
        }

        # --- XỬ LÝ CALIBRATION ---
        if self.is_calibrating:
            self.calibration_samples.append(expressions)
            if len(self.calibration_samples) >= self.max_samples:
                # Tính trung bình để làm mốc Neutral
                for key in expressions.keys():
                    self.neutral_offsets[key] = sum(s[key] for s in self.calibration_samples) / len(self.calibration_samples)
                self.is_calibrating = False
                self.calibration_samples = []
                print(f"[Processor] Calibration complete. Offsets: {self.neutral_offsets}")

        # --- ÁP DỤNG OFFSET & SMOOTHING ---
        final_expressions = {}
        for key, val in expressions.items():
            # 1. Trừ đi offset (Cân chỉnh về 0)
            offset = self.neutral_offsets.get(key, 0.0)
            adjusted_val = self._clamp(val - offset)
            
            # 2. Làm mượt bằng EMA
            prev_val = self.prev_expressions.get(key, adjusted_val)
            smoothed_val = self.smoothing_factor * adjusted_val + (1 - self.smoothing_factor) * prev_val
            
            final_expressions[key] = round(smoothed_val, 3)
            self.prev_expressions[key] = smoothed_val

        # --- HEAD POSE ESTIMATION ---
        # Lấy tọa độ pixel thật của 6 điểm neo
        face_2d = np.array([
            (points[1][0] * img_w, points[1][1] * img_h),       # Mũi
            (points[152][0] * img_w, points[152][1] * img_h),   # Cằm
            (points[33][0] * img_w, points[33][1] * img_h),     # Mắt trái
            (points[263][0] * img_w, points[263][1] * img_h),   # Mắt phải
            (points[61][0] * img_w, points[61][1] * img_h),     # Miệng trái
            (points[291][0] * img_w, points[291][1] * img_h)    # Miệng phải
        ], dtype=np.float64)

        # Trọng tâm ống kính máy ảnh ước lượng
        focal_length = 1 * img_w
        cam_matrix = np.array([
            [focal_length, 0, img_w / 2],
            [0, focal_length, img_h / 2],
            [0, 0, 1]
        ], dtype=np.float64)
        dist_matrix = np.zeros((4, 1), dtype=np.float64)

        # Giải bài toán PnP
        success, rot_vec, trans_vec = cv2.solvePnP(self.face_3d, face_2d, cam_matrix, dist_matrix)
        
        # Chuyển véc-tơ xoay (rotation vector) thành góc Euler
        rmat, _ = cv2.Rodrigues(rot_vec)
        angles, _, _, _, _, _ = cv2.RQDecomp3x3(rmat)

        # angles[0]: pitch (cúi/ngửa), angles[1]: yaw (xoay ngang), angles[2]: roll (nghiêng)
        # Phụ thuộc vào trục tọa độ của 3d model, chúng ta scale góc cho phù hợp.
        pitch = angles[0] * 360
        yaw = angles[1] * 360
        roll = angles[2] * 360

        head_pose = {
            "pitch_head": round(pitch, 2),
            "yaw_head": round(yaw, 2),
            "roll_head": round(roll, 2)
        }

        return True, final_expressions, head_pose, face_landmarks_proto

    def request_calibration(self):
        """Kích hoạt quá trình lấy mẫu cân chỉnh."""
        self.is_calibrating = True
        self.calibration_samples = []
        print("[Processor] Starting calibration...")

    def _distance(self, p1: Tuple[float, float], p2: Tuple[float, float]) -> float:
        """Tính khoảng cách Euclide giữa 2 điểm."""
        return ((p1[0] - p2[0])**2 + (p1[1] - p2[1])**2)**0.5

    def _calculate_ear(self, eye_indices: List[int], points: List[Tuple[float, float]]) -> float:
        """
        Tính toán Eye Aspect Ratio (EAR) để nhận diện nháy mắt.
        Công thức: (dist(P2,P6) + dist(P3,P5)) / (2 * dist(P1,P4))
        """
        p = [points[i] for i in eye_indices]
        v1 = self._distance(p[1], p[5])
        v2 = self._distance(p[2], p[4])
        h = self._distance(p[0], p[3])
        return (v1 + v2) / (2.0 * h + 1e-6)

    def _clamp(self, value: float, min_val=0.0, max_val=1.0) -> float:
        """Giới hạn giá trị trong khoảng [min, max]."""
        return max(min_val, min(max_val, value))
