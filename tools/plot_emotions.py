import sys
sys.stdout.reconfigure(encoding='utf-8')
import pandas as pd
import matplotlib.pyplot as plt
import glob
import os

def plot_latest_log():
    # Tìm file log mới nhất
    list_of_files = glob.glob('logs/*.csv')
    if not list_of_files:
        list_of_files = glob.glob('../logs/*.csv')
        
    if not list_of_files:
        print("Không tìm thấy tệp log nào.")
        return

    latest_file = max(list_of_files, key=os.path.getctime)
    print(f"Đang xử lý tệp: {latest_file}")

    # Đọc dữ liệu
    try:
        df = pd.read_csv(latest_file)
    except Exception as e:
        print(f"Lỗi khi đọc file CSV: {e}")
        return
        
    if df.empty or 'emotion' not in df.columns:
        print("Tệp CSV trống hoặc không đúng định dạng.")
        return
        
    # Tính phần trăm thời gian của mỗi cảm xúc
    emotion_counts = df['emotion'].value_counts()
    
    # Thiết lập biểu đồ trực quan
    plt.style.use('dark_background')
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 6))
    
    # Biểu đồ tròn
    # Gán màu cố định cho các cảm xúc thông dụng
    color_map = {
        'happy': '#ff9999',
        'sad': '#66b3ff',
        'neutral': '#99ff99',
        'angry': '#ffcc99',
        'surprise': '#c2c2f0',
        'fear': '#ffb3e6',
        'disgust': '#ff6666'
    }
    colors = [color_map.get(e, '#ffffff') for e in emotion_counts.index]
    
    ax1.pie(emotion_counts, labels=emotion_counts.index, autopct='%1.1f%%', 
            startangle=90, colors=colors, textprops={'color':"w", 'weight':'bold'})
    ax1.set_title('Phan cuc Cam xuc (Emotion Distribution)', color='white', weight='bold')

    # Biểu đồ tiến trình thời gian (điểm số của cảm xúc trội nhất)
    # Rút gọn nhãn thời gian để không bị rối
    time_labels = df['timestamp'].tolist()
    scores = df['score'].tolist()
    step = max(1, len(time_labels) // 10)
    
    ax2.plot(time_labels, scores, color='#00ffcc', linewidth=2)
    ax2.fill_between(time_labels, scores, color='#00ffcc', alpha=0.3)
    ax2.set_xticks(time_labels[::step])
    ax2.set_xticklabels(time_labels[::step], rotation=45)
    ax2.set_title('Do tu tin theo Thoi gian (Confidence Score)', color='white', weight='bold')
    ax2.set_ylim(0, 1.1)
    ax2.grid(True, linestyle='--', alpha=0.3)
    
    plt.tight_layout()
    output_path = latest_file.replace('.csv', '.png')
    plt.savefig(output_path, dpi=150, bbox_inches='tight')
    print(f"Đã lưu hình ảnh biểu đồ tại: {output_path}")

if __name__ == "__main__":
    plot_latest_log()
