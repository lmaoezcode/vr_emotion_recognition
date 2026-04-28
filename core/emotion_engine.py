import os
import time
import pandas as pd
from datetime import datetime
from threading import Lock
from typing import Dict, Tuple

try:
    from deepface import DeepFace
except ImportError:
    DeepFace = None

class EmotionEngine:
    """
    Module nhận diện cảm xúc sử dụng mô hình CNN (DeepFace).
    Đã tinh giản tối đa để đảm bảo độ chính xác và tốc độ nguyên bản.
    """
    
    def __init__(self, log_dir: str = "logs", enable_logging: bool = False):
        self.enable_logging = enable_logging
        self.log_dir = log_dir
        self.current_emotion = "neutral"
        self.current_score = 0.0
        
        # Biến phục vụ ổn định cảm xúc (Balanced Stabilization)
        self._candidate_emotion = "neutral"
        self._candidate_count = 0
        self._stabilize_frames = 3 # Mức 3 giúp mượt mà hơn trong Unity mà vẫn nhạy bén
        
        self._lock = Lock()
        
        if not os.path.exists(log_dir):
            os.makedirs(log_dir)
            
        self.log_file = os.path.join(
            log_dir, f"emotion_log_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        )
        if self.enable_logging:
            pd.DataFrame(columns=["timestamp", "emotion", "score"]).to_csv(self.log_file, index=False)

    def analyze_frame(self, frame_bgr, expressions: Dict[str, float] = None) -> Tuple[str, float]:
        """
        Nhận diện cảm xúc từ một frame (BGR).
        Giữ nguyên logic của DeepFace để đảm bảo độ chính xác của mô hình.
        """
        if DeepFace is None:
            return "neutral", 0.0
            
        try:
            results = DeepFace.analyze(
                frame_bgr, 
                actions=['emotion'], 
                enforce_detection=False, 
                detector_backend='opencv', 
                silent=True
            )
            
            if results:
                res = results[0]
                raw_scores = res['emotion']
                
                # Áp dụng bù trừ Asian Face Adaptation (Kết hợp tinh túy của CNN và Landmark)
                adapted_emotion, score = self._apply_asian_face_adaptation(raw_scores, expressions)
                
                with self._lock:
                    # Bộ lọc ổn định cực mỏng để tránh nhảy cảm xúc quá gắt
                    if adapted_emotion == self._candidate_emotion:
                        self._candidate_count += 1
                    else:
                        self._candidate_emotion = adapted_emotion
                        self._candidate_count = 1
                        
                    # Cập nhật ngay lập tức nếu độ tin cậy cực cao hoặc đạt ngưỡng ổn định
                    if self._candidate_count >= self._stabilize_frames or score > 0.7:
                        self.current_emotion = adapted_emotion
                        self.current_score = score
                
                if self.enable_logging:
                    self._log_data(adapted_emotion, score)
                    
                return adapted_emotion, score
        except Exception as e:
            # Không in lỗi quá nhiều để tránh lag console
            pass
            
        return self.current_emotion, self.current_score

    def _apply_asian_face_adaptation(self, raw_scores: Dict[str, float], expressions: Dict[str, float]) -> Tuple[str, float]:
        """
        Điều chỉnh trọng số (Boost) các cảm xúc dựa trên đặc điểm cấu trúc khuôn mặt Châu Á
        và kết hợp với các chỉ số Micro-expressions từ MediaPipe.
        (Score Boosting Algorithm)
        """
        scores = raw_scores.copy()
        if not expressions:
            dominant = max(scores, key=scores.get)
            return dominant, scores[dominant] / 100.0

        # Mức độ nhạy (Boost Multipliers)
        # DeepFace tính điểm theo thang 100%. Ví dụ: Nếu smile = 0.5, bonus = 0.5 * 40 = 20%
        
        # 1. Asian Smile Boost
        if expressions.get('smile', 0) > 0.3:
            scores['happy'] += (expressions['smile'] * 40.0)

        # 2. Asian Anger Boost (Nhíu mày)
        if expressions.get('brow_furrow', 0) > 0.2:
            scores['angry'] += (expressions['brow_furrow'] * 50.0)

        # 3. Asian Sadness Boost (Khóe miệng trĩu)
        if expressions.get('mouth_dip', 0) > 0.2:
            scores['sad'] += (expressions['mouth_dip'] * 50.0)

        # 4. Asian Surprise Boost (Rướn mày + Mở miệng)
        if expressions.get('brow_raise', 0) > 0.3 and expressions.get('mouth_open', 0) > 0.2:
            scores['surprise'] += (expressions['brow_raise'] * 40.0)
            
        # 5. Fear Boost (Mở miệng + Nhíu/rướn mày phức hợp)
        if expressions.get('mouth_open', 0) > 0.3 and expressions.get('brow_furrow', 0) > 0.2:
            scores['fear'] += (expressions['mouth_open'] * 30.0)

        # Xác định cảm xúc mới sau khi Boost
        dominant_emotion = max(scores, key=scores.get)
        
        # Tính toán lại Score (thang điểm 0 - 1.0)
        total = sum(scores.values())
        final_score = scores[dominant_emotion] / total if total > 0 else 0.0
        
        return dominant_emotion, final_score

    def _log_data(self, emotion: str, score: float):
        """Ghi dữ liệu cảm xúc vào file CSV."""
        new_entry = {
            "timestamp": datetime.now().strftime("%H:%M:%S.%f")[:-3],
            "emotion": emotion,
            "score": round(score, 4)
        }
        df = pd.DataFrame([new_entry])
        df.to_csv(self.log_file, mode='a', header=False, index=False)

    def get_latest(self) -> Tuple[str, float]:
        """Lấy kết quả nhận diện gần nhất."""
        with self._lock:
            return self.current_emotion, self.current_score
