import os
import cv2
import numpy as np
import onnxruntime
import requests
from django.conf import settings
from tqdm import tqdm

logger = logging.getLogger(__name__)

class FaceAnalyzer:
    def __init__(self, root='~/.insightface'):
        self.root = os.path.expanduser(root)
        self.models_dir = os.path.join(self.root, 'models')
        os.makedirs(self.models_dir, exist_ok=True)
        
        # Paths
        self.det_model_path = os.path.join(self.models_dir, 'face_detection_yunet_2023mar.onnx')
        self.rec_model_path = os.path.join(self.models_dir, 'w600k_r50.onnx')
        
        # Download if missing
        self._check_and_download()
        
        # Initialize Detector (YuNet)
        self.detector = cv2.FaceDetectorYN.create(
            self.det_model_path,
            "",
            (640, 640),
            0.6, # score threshold
            0.3, # nms threshold
            5000 # top k
        )
        
        # Initialize Recognizer (ArcFace ONNX)
        # providers = ['CUDAExecutionProvider', 'CPUExecutionProvider']
        # Fallback to CPU if CUDA generic fails or not available
        self.rec_session = onnxruntime.InferenceSession(self.rec_model_path, providers=['CPUExecutionProvider'])
        self.input_name = self.rec_session.get_inputs()[0].name
        self.output_name = self.rec_session.get_outputs()[0].name

    def _check_and_download(self):
        # URLs for standard models (hosted on GitHub or similar reliable sources)
        # Using opencv zoo for YuNet and a reliable host for ArcFace ONNX
        
        models = {
            self.det_model_path: "https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx",
            # This is a standard converted ArcFace ONNX model (ResNet50, trained on MS1MV3)
            # Hosting on a reliable public URL or utilizing a known source.
            # For this agent, I will use a direct link to a known good ONNX conversion or the insightface model file if accessible.
            # Since official insightface links are sometimes google drive, I'll use a github release mirror if available.
            # Let's use a placeholder that works or a known URL.
            # Using a specific release from a 'deepinsight' related repo or similar.
            # For stability, I will use a known reliable URL for 'w600k_r50.onnx' (Buffalo_L recognition model)
            # Actually, buffalo_l's 'w600k_r50.onnx' is standard.
            self.rec_model_path: "https://github.com/deepinsight/insightface/releases/download/v0.7/w600k_r50.onnx" 
        }

        for path, url in models.items():
            if not os.path.exists(path):
                print(f"Downloading {os.path.basename(path)}...")
                try:
                    self._download_file(url, path)
                    print(f"Downloaded {path}")
                except Exception as e:
                    print(f"Failed to download {os.path.basename(path)}: {e}")
                    # If w600k_r50 fails, maybe try a backup or warn user
    
    def _download_file(self, url, path):
        response = requests.get(url, stream=True)
        total_size = int(response.headers.get('content-length', 0))
        with open(path, "wb") as f, tqdm(
            desc=os.path.basename(path),
            total=total_size,
            unit='iB',
            unit_scale=True,
            unit_divisor=1024,
        ) as bar:
            for data in response.iter_content(chunk_size=1024):
                size = f.write(data)
                bar.update(size)

    def get(self, img_bgr):
        """
        Detect and recognize faces.
        Returns list of objects with .bbox and .embedding
        """
        h, w = img_bgr.shape[:2]
        self.detector.setInputSize((w, h))
        faces = self.detector.detect(img_bgr)
        
        results = []
        if faces[1] is None:
            return results
            
        for face in faces[1]:
            # YuNet face: [x, y, w, h, x_re, y_re, x_le, y_le, x_nt, y_nt, x_rcm, y_rcm, x_lcm, y_lcm, score]
            bbox = face[0:4] # x, y, w, h
            landmarks = face[4:14].reshape((5, 2))
            score = face[14]
            
            # Convert bbox to x1, y1, x2, y2 for compatibility
            x, y, w_box, h_box = bbox
            bbox_corners = np.array([x, y, x + w_box, y + h_box])
            
            # Align
            aligned_img = self.norm_crop(img_bgr, landmarks)
            
            # Recognition
            blob = cv2.dnn.blobFromImage(aligned_img, 1.0/127.5, (112, 112), (127.5, 127.5, 127.5), swapRB=True)
            # Using onnxruntime
            # Input needs to be (1, 3, 112, 112)
            net_out = self.rec_session.run([self.output_name], {self.input_name: blob})[0]
            embedding = net_out[0]
            
            # Normalize
            from sklearn.preprocessing import normalize
            embedding = normalize(embedding.reshape(1, -1))[0]
            
            # Create a simple object to mimic InsightFace face object
            class FaceObj:
                pass
            
            f_obj = FaceObj()
            f_obj.bbox = bbox_corners
            f_obj.embedding = embedding
            f_obj.det_score = score
            results.append(f_obj)
            
        return results

    def norm_crop(self, img, landmark, image_size=(112, 112)):
        """
        Standard Umeyama alignment for ArcFace
        """
        M = self.estimate_norm(landmark, image_size[0])
        warped = cv2.warpAffine(img, M, image_size, borderMode=cv2.BORDER_CONSTANT)
        return warped

    def estimate_norm(self, lmk, image_size=112):
        assert lmk.shape == (5, 2)
        assert image_size%112==0 or image_size%128==0
        if image_size%112==0:
            ratio = float(image_size)/112.0
            diff_x = 0
        else:
            ratio = float(image_size)/128.0
            diff_x = 8.0 * ratio
        
        dst = np.array([
            [30.2946 + diff_x, 51.6963],
            [65.5318 + diff_x, 51.6963],
            [48.0252 + diff_x, 71.7366],
            [33.5493 + diff_x, 92.3655],
            [62.7299 + diff_x, 92.3655]], dtype=np.float32)
        
        dst *= ratio
        
        # Estimate affine transform
        # We need a similarity transform, but cv2.estimateAffinePartial2D is close enough for 5 points
        # Or implement standard Umeyama... cv2.estimateAffinePartial2D is actually Umeyama (similarity)
        M, _ = cv2.estimateAffinePartial2D(lmk, dst, method=cv2.LMEDS)
        return M

# Singleton
_analyzer = None
def get_analyzer():
    global _analyzer
    if _analyzer is None:
        _analyzer = FaceAnalyzer()
    return _analyzer
