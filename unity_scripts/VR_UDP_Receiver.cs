using UnityEngine;
using System;
using System.Net;
using System.Net.Sockets;
using System.Text;
using System.Threading;

namespace VR_Emotion_AI
{
    /// <summary>
    /// Script nhận dữ liệu UDP từ Python Backend và giải mã JSON.
    /// Script này nên được gắn vào một GameObject trống trong Scene.
    /// </summary>
    public class VR_UDP_Receiver : MonoBehaviour
    {
        [Header("Network Settings")]
        public int port = 8765;
        public bool showDebugLog = false;

        [Header("Latest Data")]
        public FaceData currentData = new FaceData();

        private UdpClient udpClient;
        private Thread receiveThread;
        private bool isRunning = false;

        // Cấu trúc dữ liệu khớp với JSON từ Python
        [Serializable]
        public class FaceData
        {
            public bool face_detected;
            public string emotion;
            public float emotion_score;
            public float mouth_open;
            public float smile;
            public float brow_raise;
            public float brow_furrow;
            public float mouth_dip;
            public float eye_blink_left;
            public float eye_blink_right;
            public float pitch_head;
            public float yaw_head;
            public float roll_head;
            public float fps;
        }

        void Start()
        {
            // Bắt đầu luồng nhận dữ liệu
            isRunning = true;
            receiveThread = new Thread(new ThreadStart(ReceiveData));
            receiveThread.IsBackground = true;
            receiveThread.Start();
            Debug.Log($"[UDP] Started listening on port {port}");
        }

        private void ReceiveData()
        {
            udpClient = new UdpClient(port);
            IPEndPoint anyIP = new IPEndPoint(IPAddress.Any, 0);

            while (isRunning)
            {
                try
                {
                    byte[] data = udpClient.Receive(ref anyIP);
                    string text = Encoding.UTF8.GetString(data);

                    if (showDebugLog) Debug.Log($"[UDP] Received: {text}");

                    // Giải mã JSON ngay trong luồng này (Thread-safe với JsonUtility)
                    FaceData newData = JsonUtility.FromJson<FaceData>(text);
                    
                    // Cập nhật vào biến chính (Lưu ý: Unity Main Thread sẽ đọc biến này)
                    currentData = newData;
                }
                catch (Exception e)
                {
                    if (isRunning) Debug.LogError($"[UDP] Error: {e.Message}");
                }
            }
        }

        void OnDisable()
        {
            isRunning = false;
            if (udpClient != null) udpClient.Close();
            if (receiveThread != null) receiveThread.Abort();
        }

        void OnApplicationQuit()
        {
            isRunning = false;
            if (udpClient != null) udpClient.Close();
        }
    }
}
