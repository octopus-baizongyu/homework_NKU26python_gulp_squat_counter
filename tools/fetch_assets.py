"""Download only data assets, never third-party application code."""
from pathlib import Path
import hashlib
import json
import urllib.request

ROOT=Path(__file__).resolve().parents[1]
ASSETS=[
 ('models/pose_landmarker_lite.task','https://huggingface.co/litert-community/MediaPipe-PoseLandmarker-Lite/resolve/main/pose_landmarker_lite.task','Google AI Edge / LiteRT community','Apache-2.0','https://developers.google.com/edge/mediapipe/solutions/vision/pose_landmarker'),
 ('samples/Squats_Wikipedia.webm','https://upload.wikimedia.org/wikipedia/commons/2/21/Squats_Wikipedia.webm','CRiles23','CC BY-SA 3.0','https://commons.wikimedia.org/wiki/File:Squats_Wikipedia.webm'),
 ('samples/side_squats.webm','https://upload.wikimedia.org/wikipedia/commons/9/93/Kettlebell_Racked_Squats_%28side_view%29.webm','Taco fleur / Cavemantraining','CC BY-SA 4.0','https://commons.wikimedia.org/wiki/File:Kettlebell_Racked_Squats_(side_view).webm'),
 ('samples/rack_squat.webm','https://upload.wikimedia.org/wikipedia/commons/5/5c/Squat_-_exercise_demonstration_video.webm','FitnessScape','CC BY 3.0','https://commons.wikimedia.org/wiki/File:Squat_-_exercise_demonstration_video.webm'),
]
def main():
    entries=[]
    for name,url,author,license,source in ASSETS:
        path=ROOT/name;path.parent.mkdir(parents=True,exist_ok=True)
        if not path.exists():
            request=urllib.request.Request(url,headers={'User-Agent':'PythonCourseSquatProject/1.0 (educational local test)'})
            with urllib.request.urlopen(request,timeout=90) as response:
                data=response.read()
            tmp=path.with_suffix(path.suffix+'.tmp');tmp.write_bytes(data);tmp.replace(path)
        entries.append(dict(file=name,url=url,source=source,author=author,license=license,sha256=hashlib.sha256(path.read_bytes()).hexdigest(),modified=False))
        print(name,path.stat().st_size)
    (ROOT/'assets_manifest.json').write_text(json.dumps(entries,ensure_ascii=False,indent=2),encoding='utf-8')
if __name__=='__main__':main()
