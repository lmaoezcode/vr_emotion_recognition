using UnityEngine;
using System.Collections.Generic;

namespace VR_Emotion_AI
{
    /// <summary>
    /// Script điều khiển biểu cảm Avatar dựa trên dữ liệu nhận được.
    /// Gắn script này trực tiếp vào GameObject chứa SkinnedMeshRenderer (thường là Body/Head của Avatar).
    /// </summary>
    public class AvatarExpressionDriver : MonoBehaviour
    {
        [Header("References")]
        public VR_UDP_Receiver dataReceiver;
        public SkinnedMeshRenderer targetMesh;
        public Transform headBone;

        [Header("Animation Settings")]
        [Range(1f, 50f)]
        public float smoothSpeed = 15f; // Tốc độ làm mượt chuyển động

        [Header("Head Rotation Settings")]
        public Vector3 headRotationMultiplier = new Vector3(1, -1, -1);
        public float headSmoothSpeed = 10f;

        [Header("Blendshape Mappings")]
        [Tooltip("Ánh xạ từ tên biến của Python sang tên Blendshape trong Unity")]
        public List<ExpressionMap> mappings = new List<ExpressionMap>();

        [System.Serializable]
        public class ExpressionMap
        {
            public enum SourceFeature { MouthOpen, Smile, BrowRaise, BrowFurrow, MouthDip, EyeBlinkLeft, EyeBlinkRight }
            public SourceFeature source;
            public string blendshapeName;
            public float multiplier = 100f; // Thường Unity dùng thang 0-100 cho Blendshape
        }

        private Dictionary<int, float> targetValues = new Dictionary<int, float>();

        void Start()
        {
            if (targetMesh == null) targetMesh = GetComponent<SkinnedMeshRenderer>();
            
            // Tìm và lưu ID của các Blendshape để truy cập nhanh hơn (tối ưu hiệu năng)
            foreach (var map in mappings)
            {
                int index = targetMesh.sharedMesh.GetBlendShapeIndex(map.blendshapeName);
                if (index != -1)
                {
                    targetValues[index] = 0f;
                }
                else
                {
                    Debug.LogWarning($"[Driver] Không tìm thấy Blendshape: {map.blendshapeName}");
                }
            }
        }

        void Update()
        {
            if (dataReceiver == null || targetMesh == null) return;

            var data = dataReceiver.currentData;
            if (!data.face_detected) return;

            // 1. Cập nhật giá trị đích (Target) từ dữ liệu nhận được
            foreach (var map in mappings)
            {
                int index = targetMesh.sharedMesh.GetBlendShapeIndex(map.blendshapeName);
                if (index == -1) continue;

                float rawValue = GetValueFromSource(map.source, data);
                targetValues[index] = rawValue * map.multiplier;
            }

            // 2. Áp dụng làm mượt (Smoothing) và gán vào Mesh
            foreach (var kvp in targetValues)
            {
                float currentVal = targetMesh.GetBlendShapeWeight(kvp.Key);
                float smoothedVal = Mathf.Lerp(currentVal, kvp.Value, Time.deltaTime * smoothSpeed);
                targetMesh.SetBlendShapeWeight(kvp.Key, smoothedVal);
            }

            // 3. Cập nhật xoay đầu (Head Rotation)
            if (headBone != null)
            {
                Quaternion targetRot = Quaternion.Euler(
                    data.pitch_head * headRotationMultiplier.x,
                    data.yaw_head * headRotationMultiplier.y,
                    data.roll_head * headRotationMultiplier.z
                );
                headBone.localRotation = Quaternion.Slerp(headBone.localRotation, targetRot, Time.deltaTime * headSmoothSpeed);
            }
        }

        private float GetValueFromSource(ExpressionMap.SourceFeature source, VR_UDP_Receiver.FaceData data)
        {
            switch (source)
            {
                case ExpressionMap.SourceFeature.MouthOpen: return data.mouth_open;
                case ExpressionMap.SourceFeature.Smile: return data.smile;
                case ExpressionMap.SourceFeature.BrowRaise: return data.brow_raise;
                case ExpressionMap.SourceFeature.BrowFurrow: return data.brow_furrow;
                case ExpressionMap.SourceFeature.MouthDip: return data.mouth_dip;
                case ExpressionMap.SourceFeature.EyeBlinkLeft: return data.eye_blink_left;
                case ExpressionMap.SourceFeature.EyeBlinkRight: return data.eye_blink_right;
                default: return 0;
            }
        }
    }
}
