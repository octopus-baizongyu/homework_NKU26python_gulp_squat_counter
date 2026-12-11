"""Shared annotated preview for desktop and reproducible video export."""
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
from .counter import STATE_NAMES

def font(size):
    for path in ('C:/Windows/Fonts/msyh.ttc','C:/Windows/Fonts/simsun.ttc'):
        if Path(path).exists():return ImageFont.truetype(path,size)
    return ImageFont.load_default()

def preview(packet,max_size=(900,560)):
    import cv2
    image=Image.fromarray(cv2.cvtColor(packet['frame'],cv2.COLOR_BGR2RGB))
    d=ImageDraw.Draw(image)
    pts=packet['pose']['points']
    for a,b in zip(pts,pts[1:]):
        if a is not None and b is not None:d.line((a,b),fill='#37d6ba',width=4)
    for point in pts:
        if point is not None:
            x,y=point;d.ellipse((x-5,y-5,x+5,y+5),fill='#e6fff8')
    image.thumbnail(max_size,Image.Resampling.LANCZOS)
    d=ImageDraw.Draw(image)
    label='算法演示  合成关键点  非视觉识别' if packet['source']=='demo' else 'MediaPipe  视频回放' if packet['source']=='video' else 'MediaPipe  摄像头'
    d.rectangle((0,0,image.width,34),fill='#142033')
    d.text((10,5),label,font=font(17),fill='white')
    return image

def video_frame(packet,target=10):
    image=Image.new('RGB',(1100,680),'#0d1726');d=ImageDraw.Draw(image)
    d.text((28,20),'深蹲计数与动作反馈系统',font=font(25),fill='#f5f8ff')
    pic=preview(packet,(760,535));image.paste(pic,(25,85))
    d.text((820,98),'本次训练',font=font(24),fill='white')
    a=packet['knee'];fields=[f"有效次数  {packet['qualified']} / {target}",f"完整往返  {packet['total']}",f"中断次数  {packet['interrupted']}",f"状态  {STATE_NAMES[packet['state']]}",f"膝角  {a:.1f}°" if a is not None else '膝角  未检测到']
    for i,text in enumerate(fields):d.text((815,160+i*57),text,font=font(20),fill='#d7e6f5')
    d.text((25,620),packet['hint'],font=font(23),fill='#64e4ca')
    return image
