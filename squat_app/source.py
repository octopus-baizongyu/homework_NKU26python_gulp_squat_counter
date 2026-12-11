"""Video/camera readers with a monotonic source timeline."""
import math
import time

class FrameSource:
    def __init__(self,kind,path=None,camera=0):
        import cv2
        self.cv2=cv2;self.kind=kind;self.index=0;self.last_ts=-1;self.origin=time.monotonic()
        self.cap=cv2.VideoCapture(camera,cv2.CAP_DSHOW) if kind=='camera' else cv2.VideoCapture(str(path))
        if not self.cap.isOpened():
            self.cap.release()
            raise OSError('无法打开所选摄像头，请检查设备占用或权限' if kind=='camera' else f'无法打开视频：{path}')
        if kind=='camera':
            self.cap.set(cv2.CAP_PROP_FRAME_WIDTH,640);self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT,480)
            self.cap.set(cv2.CAP_PROP_BUFFERSIZE,1)
        self.fps=self.cap.get(cv2.CAP_PROP_FPS)
        if not math.isfinite(self.fps) or self.fps<=0:self.fps=30
        self.count=int(max(0,self.cap.get(cv2.CAP_PROP_FRAME_COUNT)))

    def read(self):
        ok,frame=self.cap.read()
        if not ok:
            if self.kind=='camera':raise OSError('摄像头读取中断，请重新连接后再开始')
            # WebM/VFR container frame counts can be approximate. Do not flag
            # normal EOF solely for a small metadata estimate discrepancy.
            if self.count and self.index+max(5,int(self.count*.05))<self.count:
                raise OSError('视频在预期结尾之前解码失败，已完成结果仍会保存')
            return None
        ts=(time.monotonic()-self.origin)*1000 if self.kind=='camera' else self.cap.get(self.cv2.CAP_PROP_POS_MSEC)
        if not math.isfinite(ts) or ts<=self.last_ts:
            ts=(time.monotonic()-self.origin)*1000 if self.kind=='camera' else self.index*1000/self.fps
        ts=max(self.last_ts+1,int(ts));self.last_ts=ts;self.index+=1
        return frame,ts,None

    def close(self):self.cap.release()

class DemoSource:
    """Clearly labelled synthetic keypoints, for deterministic algorithm demonstrations."""
    def __init__(self):
        self.index=0;self.fps=30;self.kind='demo';self.count=30*17
    def read(self):
        import numpy as np
        if self.index>=self.count:return None
        ts=round(self.index*1000/30);t=ts/1000;self.index+=1
        a=175.
        for start,depth in [(1,90),(5,130),(9,95),(13,90)]:
            u=t-start
            if 0<=u<1:a=175-(175-depth)*u
            elif 1<=u<1.7:a=depth
            elif 1.7<=u<2.8:a=depth+(175-depth)*(u-1.7)/1.1
        # Skeleton in pixel coordinates whose knee angle equals a.
        k=(360,310);ank=(360,435)
        rad=math.radians(a)
        hip=(k[0]+130*math.sin(rad),k[1]+130*math.cos(rad))
        sh=(hip[0]-12,hip[1]-110)
        pose=dict(knee=a,lean=6,points=[sh,hip,k,ank],side='synthetic')
        if 10.1<t<10.7:pose.update(knee=None,lean=None,points=[])
        return np.full((480,760,3),24,dtype=np.uint8),ts,pose
    def close(self):pass
