import os
import cv2
import numpy as np
import onnxruntime
from sklearn.preprocessing import normalize

class ArcFaceEmbedder:
    """Simple wrapper for w600k_r50.onnx ArcFace model"""
    
    def __init__(self, model_path=None):
        if model_path is None:
            base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            model_path = os.path.join(base_dir, 'core', 'models', 'w600k_r50.onnx')
        
        if not os.path.exists(model_path):
            raise FileNotFoundError(f"ArcFace model not found at {model_path}")
        
        self.session = onnxruntime.InferenceSession(model_path, providers=['CPUExecutionProvider'])
        self.input_name = self.session.get_inputs()[0].name
        self.output_name = self.session.get_outputs()[0].name
    
    def get_embedding(self, face_img):
        """
        Generate embedding from a face image (should be 112x112 BGR).
        Returns normalized 512-D embedding.
        """
        # Ensure correct size
        if face_img.shape[:2] != (112, 112):
            face_img = cv2.resize(face_img, (112, 112))
        
        # Preprocess for ArcFace
        blob = cv2.dnn.blobFromImage(
            face_img, 
            1.0/127.5, 
            (112, 112), 
            (127.5, 127.5, 127.5), 
            swapRB=True
        )
        
        # Run inference
        net_out = self.session.run([self.output_name], {self.input_name: blob})[0]
        embedding = net_out[0]
        
        # Normalize
        embedding = normalize(embedding.reshape(1, -1))[0]
        return embedding
