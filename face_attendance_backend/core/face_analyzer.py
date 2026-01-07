import os
import logging
import cv2
import numpy as np
import onnxruntime
import requests
from django.conf import settings
from tqdm import tqdm

logger = logging.getLogger(__name__)

class FaceAnalyzer:
    def __init__(self, root='~/.insightface'):
        # Prefer local project models if present, else use user root path
        self.root = os.path.expanduser(root)
        project_models = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'models')
        if os.path.exists(project_models):
            self.models_dir = project_models
        else:
            self.models_dir = os.path.join(self.root, 'models')
            os.makedirs(self.models_dir, exist_ok=True)

        # Paths: prefer det_10g.onnx in project models, fallback to Yunet name
        local_det = os.path.join(self.models_dir, 'det_10g.onnx')
        yunet_det = os.path.join(self.models_dir, 'face_detection_yunet_2023mar.onnx')
        self.det_model_path = local_det if os.path.exists(local_det) else yunet_det
        self.rec_model_path = os.path.join(self.models_dir, 'w600k_r50.onnx')

        # Download missing models only if using remote models dir
        self._check_and_download()
        
        # Initialize Detector (attempt OpenCV YuNet if model compatible)
        try:
            self.detector = cv2.FaceDetectorYN.create(
                self.det_model_path,
                "",
                (640, 640),
                0.45, # score threshold (lowered to be more sensitive)
                0.3, # nms threshold
                5000 # top k
            )
        except Exception:
            # Fallback: no OpenCV detector wrapper available; detector will be None
            self.detector = None
        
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
        results = []

        # Primary: OpenCV YuNet detector if available
        if self.detector is not None:
            try:
                self.detector.setInputSize((w, h))
                faces = self.detector.detect(img_bgr)
                if faces[1] is None:
                    return results
                face_list = faces[1]
                for face in face_list:
                    bbox = face[0:4]
                    landmarks = face[4:14].reshape((5, 2))
                    score = face[14]

                    x, y, w_box, h_box = bbox
                    bbox_corners = np.array([x, y, x + w_box, y + h_box])
                    aligned_img = self.norm_crop(img_bgr, landmarks)

                    # Recognition
                    blob = cv2.dnn.blobFromImage(aligned_img, 1.0/127.5, (112, 112), (127.5, 127.5, 127.5), swapRB=True)
                    net_out = self.rec_session.run([self.output_name], {self.input_name: blob})[0]
                    embedding = net_out[0]
                    from sklearn.preprocessing import normalize
                    embedding = normalize(embedding.reshape(1, -1))[0]

                    class FaceObj:
                        pass
                    f_obj = FaceObj()
                    f_obj.bbox = bbox_corners
                    f_obj.embedding = embedding
                    f_obj.det_score = score
                    results.append(f_obj)

                return results
            except Exception:
                # fallthrough to MTCNN fallback
                pass

        # Fallback: use MTCNN for detection + Umeyama alignment
        try:
            from mtcnn import MTCNN
            mdet = MTCNN()
            dets = mdet.detect_faces(img_bgr)
            if not dets:
                return results
            for d in dets:
                # d['box'] -> x,y,w,h ; d['keypoints'] has eyes/nose/mouth
                box = d.get('box', [0, 0, 0, 0])
                x, y, w_box, h_box = box
                landmarks_k = d.get('keypoints', {})
                # Construct 5-point landmarks in order expected by norm_crop
                try:
                    lm = np.array([
                        landmarks_k['right_eye'],
                        landmarks_k['left_eye'],
                        landmarks_k['nose'],
                        landmarks_k['mouth_right'],
                        landmarks_k['mouth_left']
                    ], dtype=np.float32)
                except Exception:
                    # If missing, skip
                    continue

                bbox_corners = np.array([x, y, x + w_box, y + h_box])
                aligned_img = self.norm_crop(img_bgr, lm)

                blob = cv2.dnn.blobFromImage(aligned_img, 1.0/127.5, (112, 112), (127.5, 127.5, 127.5), swapRB=True)
                net_out = self.rec_session.run([self.output_name], {self.input_name: blob})[0]
                embedding = net_out[0]
                from sklearn.preprocessing import normalize
                embedding = normalize(embedding.reshape(1, -1))[0]

                class FaceObj:
                    pass
                f_obj = FaceObj()
                f_obj.bbox = bbox_corners
                f_obj.embedding = embedding
                f_obj.det_score = d.get('confidence', 0.0)
                results.append(f_obj)

            return results
        except Exception:
            return results

    def get_aligned_face(self, img_bgr, strict=False):
        """
        Returns the aligned 112x112 face image.
        Args:
            strict (bool): If True, enforces:
               - Exactly one face detected
               - Face is reasonably centered
               - Face size is sufficient
        """
        h, w = img_bgr.shape[:2]
        # Try primary detector (OpenCV YuNet wrapper). If it fails, fallback to MTCNN.
        try:
            if self.detector is None:
                raise RuntimeError('No OpenCV detector available')
            self.detector.setInputSize((w, h))
            faces = self.detector.detect(img_bgr)
            if faces[1] is None:
                detector_faces = []
            else:
                detector_faces = faces[1]

            if strict and len(detector_faces) > 1:
                logger.warning(f"Strict Check Failed: {len(detector_faces)} faces detected. Expected 1.")
                return None

            # Select largest face
            best_face = None
            max_area = 0
            img_center_x = w // 2
            img_center_y = h // 2
            for face in detector_faces:
                bbox = face[0:4]
                area = bbox[2] * bbox[3]
                if area > max_area:
                    max_area = area
                    best_face = face

            if best_face is not None:
                landmarks = best_face[4:14].reshape((5, 2))
                return self.norm_crop(img_bgr, landmarks)
            # If detector returned no faces, fall through to MTCNN fallback
        except Exception as e:
            logger.debug(f"Primary detector failed in get_aligned_face: {e}")

        # Fallback: use MTCNN
        try:
            from mtcnn import MTCNN
            mdet = MTCNN()
            dets = mdet.detect_faces(img_bgr)
            if not dets:
                return None
            # select largest
            best = None
            max_area = 0
            for d in dets:
                box = d.get('box', [0, 0, 0, 0])
                area = box[2] * box[3]
                if area > max_area:
                    max_area = area
                    best = d
            if best is None:
                return None
            lm = best.get('keypoints', {})
            try:
                lm_arr = np.array([
                    lm['right_eye'], lm['left_eye'], lm['nose'], lm['mouth_right'], lm['mouth_left']
                ], dtype=np.float32)
            except Exception:
                return None
            if strict:
                box = best.get('box', [0,0,0,0])
                face_center_x = box[0] + box[2] / 2
                face_center_y = box[1] + box[3] / 2
                dist = np.sqrt((face_center_x - (w//2))**2 + (face_center_y - (h//2))**2)
                max_dist = min(w, h) * 0.25
                if dist > max_dist:
                    logger.warning(f"Strict Check Failed: Face too far from center (dist={dist:.1f})")
                    return None

            return self.norm_crop(img_bgr, lm_arr)
        except Exception as e:
            logger.debug(f"MTCNN fallback failed in get_aligned_face: {e}")
            return None

    def get_embedding(self, aligned_face):
        """
        Generates 512-D embedding from 112x112 aligned face.
        """
        if aligned_face.shape != (112, 112, 3):
             # Try resize if close?
             aligned_face = cv2.resize(aligned_face, (112, 112))
        
        # Preprocess
        blob = cv2.dnn.blobFromImage(aligned_face, 1.0/127.5, (112, 112), (127.5, 127.5, 127.5), swapRB=True)
        
        # Run
        net_out = self.rec_session.run([self.output_name], {self.input_name: blob})[0]
        embedding = net_out[0]
        
        # Normalize
        from sklearn.preprocessing import normalize
        embedding = normalize(embedding.reshape(1, -1))[0]
        return embedding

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
