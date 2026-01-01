import os
import cv2
import numpy as np
import onnxruntime
from django.conf import settings

class ArcFaceHandler:
    def __init__(self, model_path=None, ctx_id=0):
        if model_path is None:
            model_path = os.path.join(settings.BASE_DIR, "models", "w600k_r50.onnx")
        
        self.model_path = model_path
        if not os.path.exists(self.model_path):
            raise FileNotFoundError(f"ArcFace model not found at {self.model_path}")

        providers = ['CPUExecutionProvider']
        # If CUDA is available and requested, we could add it, but fallback to CPU safe for dev
        self.session = onnxruntime.InferenceSession(self.model_path, providers=providers)
        
        input_cfg = self.session.get_inputs()[0]
        self.input_name = input_cfg.name
        self.input_shape = input_cfg.shape  # Usually [1, 3, 112, 112]
        self.output_name = self.session.get_outputs()[0].name

    def preprocess(self, face_img):
        """
        Preprocess standard ArcFace input:
        1. Resize to 112x112
        2. RGB
        3. Transpose to CHW
        4. Normalize (x - 127.5) / 128.0
        """
        if face_img is None:
            return None
            
        img = cv2.resize(face_img, (112, 112))
        img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        
        img = np.transpose(img, (2, 0, 1)) # HWC -> CHW
        img = np.expand_dims(img, axis=0)  # Add batch dim -> BCHW
        
        # Normalize
        img = (img.astype(np.float32) - 127.5) / 128.0
        return img

    def get_embedding(self, face_img):
        """
        Get 512D embedding for a cropped face image.
        Returns normalized numpy array (512,) or None.
        """
        input_blob = self.preprocess(face_img)
        if input_blob is None:
            return None
        
        # Run inference
        results = self.session.run([self.output_name], {self.input_name: input_blob})
        embedding = results[0][0] # First batch
        
        # L2 Normalize
        norm = np.linalg.norm(embedding)
        if norm > 0:
            embedding = embedding / norm
            
        return embedding

