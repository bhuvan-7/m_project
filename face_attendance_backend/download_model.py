import urllib.request
import os

url = "https://github.com/deepinsight/insightface/releases/download/v0.7/w600k_r50.onnx"
output_path = r"c:\Users\Bhuvan M\m_project\face_attendance_backend\core\models\w600k_r50.onnx"

print(f"Downloading w600k_r50.onnx from GitHub...")
print(f"URL: {url}")
print(f"This may take a few minutes (file is ~166MB)...\n")

def download_progress(block_num, block_size, total_size):
    downloaded = block_num * block_size
    percent = min(100, (downloaded / total_size) * 100)
    mb_downloaded = downloaded / (1024 * 1024)
    mb_total = total_size / (1024 * 1024)
    print(f"\rProgress: {percent:.1f}% ({mb_downloaded:.1f}MB / {mb_total:.1f}MB)", end='')

try:
    urllib.request.urlretrieve(url, output_path, reporthook=download_progress)
    print(f"\n\n✅ Download complete!")
    
    # Verify file size
    file_size = os.path.getsize(output_path)
    file_size_mb = file_size / (1024 * 1024)
    print(f"File size: {file_size_mb:.2f}MB")
    
    if file_size < 1000000:  # Less than 1MB
        print("⚠️  WARNING: File seems too small, might be corrupted!")
    else:
        print("✅ File size looks good!")
        
except Exception as e:
    print(f"\n❌ Download failed: {e}")
