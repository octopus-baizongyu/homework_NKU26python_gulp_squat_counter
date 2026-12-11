"""MediaPipe Tasks adapter. The counting module never imports this module."""
import hashlib
from pathlib import Path
from .geometry import angle,pixel_point,lean_angle

class PoseService:
    def __init__(self,model_path,quality=.5):
        from .config import ROOT
        import os
        path=Path(model_path)
        if not path.is_file():raise FileNotFoundError(f'缺少模型：{path}。请运行准备环境.cmd或tools/fetch_assets.py')
        cache=ROOT/'data'/'matplotlib';cache.mkdir(parents=True,exist_ok=True)
        os.environ.setdefault('MPLCONFIGDIR',str(cache))
        import mediapipe as mp
        self.mp=mp;self.quality=quality;self.side=None
        self.model_hash=hashlib.sha256(path.read_bytes()).hexdigest()
        opt=mp.tasks.vision.PoseLandmarkerOptions(
            base_options=mp.tasks.BaseOptions(model_asset_buffer=path.read_bytes()),
            running_mode=mp.tasks.vision.RunningMode.VIDEO,num_poses=1,
            min_pose_detection_confidence=.5,min_pose_presence_confidence=.5,min_tracking_confidence=.5)
        self.model=mp.tasks.vision.PoseLandmarker.create_from_options(opt)

    def infer(self,frame,ts,reset_side=False):
        import cv2
        rgb=cv2.cvtColor(frame,cv2.COLOR_BGR2RGB)
        result=self.model.detect_for_video(self.mp.Image(image_format=self.mp.ImageFormat.SRGB,data=rgb),int(ts))
        if not result.pose_landmarks:return dict(knee=None,lean=None,points=[],side=self.side)
        lm=result.pose_landmarks[0];h,w=frame.shape[:2]
        groups={'left':(11,23,25,27),'right':(12,24,26,28)}
        def confidence(i):return min(getattr(lm[i],'visibility',0) or 0,getattr(lm[i],'presence',0) or 0)
        if reset_side or self.side is None:
            self.side=max(groups,key=lambda k:min(confidence(i) for i in groups[k][1:]))
        ids=groups[self.side]
        points=[pixel_point(lm[i],w,h) if confidence(i)>=self.quality else None for i in ids]
        shoulder,hip,knee,ankle=points
        ka=angle(hip,knee,ankle) if all(x is not None for x in (hip,knee,ankle)) else None
        la=lean_angle(shoulder,hip) if shoulder is not None and hip is not None else None
        return dict(knee=ka,lean=la,points=points,side=self.side)

    def close(self):self.model.close()
