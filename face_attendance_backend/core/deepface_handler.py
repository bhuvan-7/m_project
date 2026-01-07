import cv2
import numpy as np
import logging
import threading
# from deepface import DeepFace  <-- Moved to methods to prevent startup hang

logger = logging.getLogger(__name__)

class DeepFaceHandler:
    """
    Singleton Handler for DeepFace operations.
    Enforces RetinaFace detection and ArcFace embeddings.
    """
    _instance = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(DeepFaceHandler, cls).__new__(cls)
            cls._instance.initialized = False
        return cls._instance
        
    def __init__(self):
        if self.initialized:
            return
            
        logger.info("Initializing DeepFaceHandler...")
        self.lock = threading.Lock() # Thread lock for TF operations
        
        # Pre-load models to speed up first inference
        # This might take time on startup but good for runtime
        try:
            # We don't need to explicitly "load" them as DeepFace loads lazy,
            # but we can run a dummy inference to warm up
            pass
        except Exception as e:
            logger.error(f"DeepFace init warning: {e}")
        
        self.initialized = True
        
    def get_aligned_face(self, img_bgr):
        """
        Detects and aligns face using RetinaFace.
        Returns the cropped face (RGB, normalized 0-1 or raw depending on deepface output).
        Actually DeepFace.extract_faces returns a list of dictionaries.
        We want the 'face' key which is the aligned crop.
        
        Args:
            img_bgr: Input image in BGR format (OpenCV default)
            
        Returns:
            face_img_bgr: The cropped, aligned face in BGR 0-255 uint8 format, or None
        """
        try:
            # DeepFace expects RGB usually, but handles BGR if we are careful.
            # actually extract_faces expects RGB path or numpy array (RGB or BGR?)
            # DeepFace internal uses cv2 (BGR) then converts to RGB.
            # Let's pass BGR as is, but be mindful of output.
            
            # DeepFace.extract_faces returns floating point faces (0-1) by default? 
            # No, let's check doc/behavior. usually it returns normalized.
            # We need to deny normalization to get raw pixels for saving.
            
            # "Do not use openness or any classical detector" -> detector_backend = 'retinaface'
            from deepface import DeepFace
            
            with self.lock:
                faces = DeepFace.extract_faces(
                    img_path=img_bgr,
                    detector_backend="retinaface",
                    enforce_detection=False,
                    align=True,
                    grayscale=False
                )
            
            if not faces:
                return None
                
            # Filter confident faces? extract_faces returns all
            # faces is list of dict: {'face': np.array, 'facial_area': dict, 'confidence': float}
            
            # Get largest face if multiple
            # Area = w * h
            largest_face = max(faces, key=lambda x: x['facial_area']['w'] * x['facial_area']['h'])
            
            # check confidence if keys exist (retinaface usually returns high quality)
            # if largest_face['confidence'] < 0.9: return None # Optional strictness
            
            face_arr = largest_face['face']
            
            # face_arr is usually normalized 0-1 RGB if extract_faces is standard
            # We need to convert back to 0-255 BGR for cv2 saving
            
            # Handle potential float types or different ranges
            if face_arr.dtype == np.uint8:
                 pass # already 0-255
            elif face_arr.max() <= 1.0:
                face_arr = (face_arr * 255).astype(np.uint8)
            else:
                face_arr = face_arr.astype(np.uint8)
                
            # Convert RGB to BGR for OpenCV
            if face_arr.shape[-1] == 3:
                face_arr = cv2.cvtColor(face_arr, cv2.COLOR_RGB2BGR)
                
            return face_arr
            
        except Exception as e:
            logger.error(f"DeepFace Detection Error: {e}")
            return None

    def get_embedding(self, face_bgr):
        """
        Generates 512-D embedding using ArcFace.
        Expects a CROPPED, ALIGNED face image (BGR).
        """
        try:
            # DeepFace.represent expects specific input
            # detector_backend="skip" means "this is already a face"
            
            # DeepFace expects BGR numpy array if passed as array (similar to cv2)
            # It will handle BGR->RGB conversion internally.
            
            from deepface import DeepFace
            
            with self.lock:
                embeddings = DeepFace.represent(
                    img_path=face_bgr,
                    model_name="ArcFace",
                    enforce_detection=False,
                    detector_backend="skip",
                    align=False, # Already aligned
                    normalization="ArcFace" # Very important for matching
                )
            
            if embeddings:
                return embeddings[0]["embedding"]
            return None
            
        except Exception as e:
            logger.error(f"DeepFace Embedding Error: {e}")
            return None

# Global instance
_deepface_handler = DeepFaceHandler()

def get_deepface_handler():
    return _deepface_handler
