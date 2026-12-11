from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import cv2
from PIL import Image,ImageDraw
from squat_app.render import font
ROOT=Path(__file__).resolve().parents[1]
out=ROOT/'exports';out.mkdir(exist_ok=True)
source=Path(sys.argv[1]) if len(sys.argv)>1 else ROOT/'samples'/'Squats_Wikipedia.webm'
cap=cv2.VideoCapture(str(source))
fps=cap.get(cv2.CAP_PROP_FPS);count=cap.get(cv2.CAP_PROP_FRAME_COUNT)
images=[]
for sec in range(0,int(count/fps),1 if count/fps<15 else 2):
    cap.set(cv2.CAP_PROP_POS_MSEC,sec*1000);ok,frame=cap.read()
    if not ok:continue
    pic=Image.fromarray(cv2.cvtColor(frame,cv2.COLOR_BGR2RGB));pic.thumbnail((270,180))
    tile=Image.new('RGB',(280,205),'white');tile.paste(pic,(5,28));ImageDraw.Draw(tile).text((8,4),f'{sec} s',fill='black',font=font(18));images.append(tile)
sheet=Image.new('RGB',(280*5,205*((len(images)+4)//5)),'#ccc')
for i,tile in enumerate(images):sheet.paste(tile,((i%5)*280,(i//5)*205))
sheet.save(out/(source.stem+'_contact.png'));cap.release()
print(dict(fps=fps,frames=count,seconds=count/fps))
