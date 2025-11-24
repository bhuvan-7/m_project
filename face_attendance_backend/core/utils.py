# core/utils.py
import base64
import cv2
import numpy as np

def _save_base64_image(b64_str, save_path):
    """
    Saves a base64 encoded image to disk.
    """
    img_bytes = base64.b64decode(b64_str)
    img_array = np.frombuffer(img_bytes, np.uint8)
    img = cv2.imdecode(img_array, cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError(f"Failed to decode base64 image for {save_path}")
    cv2.imwrite(save_path, img)
    return save_path

def _decode_base64_to_cv2(b64_str):
    """
    Decodes a base64 string directly to an OpenCV image (numpy array).
    """
    img_bytes = base64.b64decode(b64_str)
    img_array = np.frombuffer(img_bytes, np.uint8)
    img = cv2.imdecode(img_array, cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError("Failed to decode base64 string to image")
    return img
