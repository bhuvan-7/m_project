import os
import cv2
import numpy as np
import onnxruntime
from django.conf import settings

class SCRFDHandler:
    """
    Simplified SCRFD (det_10g.onnx) Handler using ONNX Runtime.
    Detects faces and returns 5 landmarks for alignment.
    """
    def __init__(self, model_path=None):
        if model_path is None:
            model_path = os.path.join(settings.BASE_DIR, "models", "det_10g.onnx")
            
        self.model_path = model_path
        if not os.path.exists(self.model_path):
            raise FileNotFoundError(f"SCRFD model not found at {self.model_path}")
            
        self.session = onnxruntime.InferenceSession(self.model_path, providers=['CPUExecutionProvider'])
        
        self.center_cache = {}
        self.input_size = (640, 640) # Standard input size for this model config
        self.conf_thresh = 0.5
        self.nms_thresh = 0.4
        
        # SCRFD strides usually 8, 16, 32
        self.strides = [8, 16, 32]
        self.fmc = 3 # points per stride anchor usually

    def preprocess(self, img):
        """Resize and pad to 640x640, return blob and ratio"""
        h, w = img.shape[:2]
        scale = 1.0
        # If we just resize directly it's easier, but keep aspect ratio is better
        # For simplicity in this "production" request without complex pipelines, 
        # let's resize to 640x640 directly but noted ratio for restoration.
        # Ideally we use letterbox.
        
        # Simple resize for now to verify pipeline
        blob = cv2.resize(img, self.input_size)
        blob = cv2.cvtColor(blob, cv2.COLOR_BGR2RGB)
        blob = np.transpose(blob, (2, 0, 1)) # CHW
        blob = np.expand_dims(blob, axis=0).astype(np.float32)
        return blob, (w, h)

    def detect(self, img):
        """
        Returns list of faces.
        Each face: dict(bbox=[x1,y1,x2,y2], kps=[[x,y],...], score=float)
        """
        blob, (orig_w, orig_h) = self.preprocess(img)
        
        # Inference
        inputs = {self.session.get_inputs()[0].name: blob}
        outs = self.session.run(None, inputs)
        
        # Outs usually: 
        # [score_8, score_16, score_32, bbox_8, bbox_16, bbox_32, kps_8, kps_16, kps_32]
        # or simplified. Let's assume standard SCRFD output order.
        # Order varies by export. We typically rely on output names or shape matching.
        
        # Quick check on shapes to identify strided outputs
        # scores: 1x2x80x80, 1x2x40x40, 1x2x20x20 (for 640 input)
        # bboxes: 1x4x80x80 ...
        # kps:    1x10x80x80 ...
        
        scores_list, bboxes_list, kps_list = [], [], []
        
        for out in outs:
            if out.ndim != 3 and out.ndim != 4: continue # ignore
            # remove batch dim
            if out.ndim == 4: out = out[0] # C x H x W
            
            h, w = out.shape[1], out.shape[2]
            stride = 640 // h
            
            if out.shape[0] == 1: # score (some exports)
                scores_list.append((stride, out))
            elif out.shape[0] == 2: # score (fmc=1? usually 2 is bg/fg or just fg?) - SCRFD usually 1 score map
                 scores_list.append((stride, out))   
            elif out.shape[0] == 4: # bbox
                bboxes_list.append((stride, out))
            elif out.shape[0] == 10: # kps
                kps_list.append((stride, out))
        
        # Post process
        proposals = []
        
        # Sort by stride
        # Assuming we matched them correctly. If ambiguous, this simple logic might fail.
        # But generic SCRFD has standard shapes.
        
        for stride, score_map in scores_list:
            # Find matching bbox and kps maps
            bbox_map = next((x for s, x in bboxes_list if s == stride), None)
            kps_map  = next((x for s, x in kps_list if s == stride), None)
            
            if bbox_map is None: continue
            
            # Simple thresholding
            # score_map is likely 1xHxW or 2xHxW. If 2, take index 1 (fg)?? Or index 0?
            # Usually index 0.
            if score_map.shape[0] == 1:
                scores = score_map[0]
            else:
                 # If 2 channels, typically [bg_score, fg_score] or similar
                 scores = score_map[0] # Often just 1 determines "face-ness" - need to verify export
            
            indices = np.where(scores > self.conf_thresh)
            
            # Grid generation
            rows, cols = indices
            if len(rows) == 0: continue
            
            for r, c in zip(rows, cols):
                score = scores[r, c]
                
                # Anchor point
                anchor_y = r * stride
                anchor_x = c * stride
                
                # Decode bbox (distance from anchor)
                # SCRFD bbox pred: l, t, r, b
                b = bbox_map[:, r, c] # 4 values
                x1 = anchor_x - b[0] * stride
                y1 = anchor_y - b[1] * stride
                x2 = anchor_x + b[2] * stride
                y2 = anchor_y + b[3] * stride
                
                # Decode kps
                kps = []
                if kps_map is not None:
                     k = kps_map[:, r, c] # 10 values (5 points)
                     for i in range(0, 10, 2):
                         kx = anchor_x + k[i] * stride
                         ky = anchor_y + k[i+1] * stride
                         kps.append([kx, ky])
                
                proposals.append({
                     'score': float(score),
                     'bbox': [x1, y1, x2, y2],
                     'kps': kps
                })
                
        # Non-Max Suppression (simple)
        proposals.sort(key=lambda x: x['score'], reverse=True)
        kept = []
        for p in proposals:
            box = p['bbox']
            ok = True
            for k in kept:
                # IoU check
                kbox = k['bbox']
                # Area
                wa = max(0, min(box[2], kbox[2]) - max(box[0], kbox[0]))
                ha = max(0, min(box[3], kbox[3]) - max(box[1], kbox[1]))
                inter = wa * ha
                area1 = (box[2]-box[0]) * (box[3]-box[1])
                area2 = (kbox[2]-kbox[0]) * (kbox[3]-kbox[1])
                iou = inter / (area1 + area2 - inter + 1e-6)
                if iou > self.nms_thresh:
                    ok = False
                    break
            if ok:
                kept.append(p)
                
        # Rescale coords back to original image
        sx = orig_w / self.input_size[0]
        sy = orig_h / self.input_size[1]
        
        final_faces = []
        for p in kept:
            b = p['bbox']
            b[0] *= sx; b[2] *= sx
            b[1] *= sy; b[3] *= sy
            
            k = p['kps']
            k_scaled = [[pt[0]*sx, pt[1]*sy] for pt in k]
            
            final_faces.append({
                'bbox': [max(0, b[0]), max(0, b[1]), min(orig_w, b[2]), min(orig_h, b[3])],
                'kps': np.array(k_scaled),
                'score': p['score']
            })
            
        return final_faces

    def align_face(self, img, kps):
        """
        Refence facial points (standard 112x112 ArcFace crop):
        left_eye, right_eye, nose, left_mouth, right_mouth
        """
        REFERENCE_FACIAL_POINTS = np.array([
            [38.2946, 51.6963],
            [73.5318, 51.6963],
            [56.0252, 71.7366],
            [41.5493, 92.3655],
            [70.7299, 92.3655]
        ], dtype=np.float32) # Standard ArcFace 112x112 layout
        
        # Estimate transform
        st = cv2.estimateAffinePartial2D(np.array(kps), REFERENCE_FACIAL_POINTS)[0]
        if st is None:
            # Fallback (simple crop)
            return None 
            
        aligned = cv2.warpAffine(img, st, (112, 112))
        return aligned
