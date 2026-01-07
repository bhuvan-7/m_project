
import os
import cv2
import numpy as np
import onnxruntime
import logging

logger = logging.getLogger(__name__)

class SCRFDHandler:
    def __init__(self, model_path=None):
        if model_path is None:
            # Default path
            base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            model_path = os.path.join(base_dir, 'core', 'models', 'det_10g.onnx')
            
        if not os.path.exists(model_path):
            raise FileNotFoundError(f"SCRFD model not found at {model_path}")

        self.session = onnxruntime.InferenceSession(model_path, providers=['CPUExecutionProvider'])
        self.input_name = self.session.get_inputs()[0].name
        
        # Anchors and Strides for 640x640 (default) or dynamic
        # Helper values
        self.center_cache = {}
        self.nms_thresh = 0.4
        self.conf_thresh = 0.3 # Lower threshold for Raw input

    def preprocess(self, img):
        """
        Resize to 640x640 and normalize.
        """
        # Resize to 640x640 with padding (letterbox)
        target_size = (640, 640)
        h, w = img.shape[:2]
        scale = min(target_size[0] / h, target_size[1] / w)
        nw, nh = int(w * scale), int(h * scale)
        
        resized = cv2.resize(img, (nw, nh))
        
        # Pad to 640x640
        det_img = np.zeros((target_size[0], target_size[1], 3), dtype=np.uint8)
        det_img[:nh, :nw] = resized
        
        # Formatting for ONNX
        # Raw input (0-255) as validated in debugging
        blob = cv2.dnn.blobFromImage(det_img, 1.0, target_size, (0, 0, 0), swapRB=True, crop=False)
        return blob, scale, nw, nh

    def detect(self, img):
        blob, scale, nw, nh = self.preprocess(img)
        
        outs = self.session.run(None, {self.input_name: blob})
        
        proposals = []
        
        # Post-process
        # outs structure depends on model export. 
        # Typically: stride 8 (score, bbox, kps), stride 16, stride 32
        # BUT det_10g.onnx layout is tricky.
        
        # Based on previous debugging:
        # We need to handle Flattened outputs and PLANAR layout.
        
        # Let's map outputs by stride based on shapes
        # 12800 rows -> stride 8 (640*640 / 8*8 / 1 * 2 anchors = 12800) -- Wait, standard is 2 anchors?
        # Check shapes:
        # (12800, 1) -> Score
        # (12800, 4) -> BBox
        # (12800, 10) -> KPS
        
        stride_map = {}
        
        for out in outs:
            rows = out.shape[0]
            cols = out.shape[1]
            
            # Determine Stride
            if rows == 12800: s = 8; hw=6400
            elif rows == 3200: s = 16; hw=1600
            elif rows == 800: s = 32; hw=400
            else: continue
            
            # Determine Type
            if cols == 1: type_ = 'score'
            elif cols == 4: type_ = 'bbox'
            elif cols == 10: type_ = 'kps'
            else: continue
            
            # Fix Planar Layout for BBox and KPS
            # If shape is (2*HW, C), it might be interleaved or planar.
            # Debugging showed Planar-ish behavior.
            # Let's try standard reshape assuming (Anchor, Grid) vs (Grid, Anchor) mismatch.
            
            # This logic was:
            # Reconstruct (2, HW, C) -> Transpose to (HW, 2, C) -> Flatten
            if type_ in ['bbox', 'kps']:
                try:
                    # View as Planar (Anchor-Major)
                    # out shape (12800, 4) -> (2, 6400, 4)
                    # We want (6400, 2, 4) -> (12800, 4)
                    planar = out.reshape(2, hw, cols)
                    interleaved = planar.transpose(1, 0, 2)
                    out = interleaved.reshape(-1, cols)
                except:
                    pass
            
            if s not in stride_map: stride_map[s] = {}
            stride_map[s][type_] = out

        # Generate proposals
        for stride, data in stride_map.items():
            if 'score' not in data or 'bbox' not in data: continue
            
            scores = data['score']
            bboxes = data['bbox']
            kpss = data.get('kps', None)
            
            # Filter by confidence
            idxs = np.where(scores > self.conf_thresh)[0]
            
            for idx in idxs:
                score = float(scores[idx])
                
                # Recover grid position
                # idx maps to (h, w, anchor_idx)
                # We flattened as (H*W, A) -> idx = (h*W + w)*A + a
                # Wait, we transposed to (HW, A). 
                # So idx // 2 = grid_idx. idx % 2 = anchor_idx.
                
                grid_idx = idx // 2
                row = grid_idx // (640 // stride)
                col = grid_idx % (640 // stride)
                
                # Anchor center
                # Fix: Add stride // 2 offset
                anchor_x = col * stride + (stride // 2)
                anchor_y = row * stride + (stride // 2)
                
                # Decode Box (l, t, r, b distance from anchor)
                bbox_pred = bboxes[idx]
                x1 = anchor_x - bbox_pred[0] * stride
                y1 = anchor_y - bbox_pred[1] * stride
                x2 = anchor_x + bbox_pred[2] * stride
                y2 = anchor_y + bbox_pred[3] * stride
                
                # Decode KPS
                kps = []
                if kpss is not None:
                    kps_pred = kpss[idx]
                    for k in range(5):
                        kx = anchor_x + kps_pred[2*k] * stride
                        ky = anchor_y + kps_pred[2*k+1] * stride
                        kps.append([kx, ky])
                
                # Map back to original image
                # Remove pad
                x1 = x1 / scale
                y1 = y1 / scale
                x2 = x2 / scale
                y2 = y2 / scale
                
                final_kps = []
                for kp in kps:
                    final_kps.append([kp[0] / scale, kp[1] / scale])
                
                proposals.append({
                    'bbox': [x1, y1, x2, y2],
                    'score': score,
                    'kps': final_kps
                })
        
        # NMS
        proposals.sort(key=lambda x: x['score'], reverse=True)
        keep = []
        while len(proposals) > 0:
            best = proposals.pop(0)
            keep.append(best)
            
            # IoU
            proposals = [p for p in proposals if self.iou(best['bbox'], p['bbox']) < self.nms_thresh]
            
        return keep

    def iou(self, b1, b2):
        xx1 = max(b1[0], b2[0])
        yy1 = max(b1[1], b2[1])
        xx2 = min(b1[2], b2[2])
        yy2 = min(b1[3], b2[3])
        
        w = max(0, xx2 - xx1)
        h = max(0, yy2 - yy1)
        inter = w * h
        
        area1 = (b1[2]-b1[0]) * (b1[3]-b1[1])
        area2 = (b2[2]-b2[0]) * (b2[3]-b2[1])
        
        return inter / (area1 + area2 - inter + 1e-6)

    def align_face(self, img, kps):
        # Standard ArcFace Alignment (Umeyama)
        dst = np.array([
            [30.2946, 51.6963],
            [65.5318, 51.6963],
            [48.0252, 71.7366],
            [33.5493, 92.3655],
            [62.7299, 92.3655]], dtype=np.float32)
        
        if len(kps) != 5: return None
        src = np.array(kps, dtype=np.float32)
        
        # If image is 112x112, scale dst
        # Default dst is for 112x112
        
        M, _ = cv2.estimateAffinePartial2D(src, dst)
        warped = cv2.warpAffine(img, M, (112, 112))
        return warped
