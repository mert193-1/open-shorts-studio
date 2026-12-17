"""Optional local face-centred framing (detection, not biometric identification)."""
from __future__ import annotations
import importlib.util, math
from .cancel import check

def available():
    return importlib.util.find_spec("cv2") is not None

def choose_subject(candidates,previous=(.5,.5),seen=False):
    """Prefer stable subjects; switch for a clear local mouth-motion advantage, not identity."""
    if not candidates: return None
    def weight(p):
        x,y,area,mouth=p
        dist=math.hypot(x-previous[0],y-previous[1])
        return min(.25,area)*2 + (0.22/(1+dist*9) if seen else 0) + max(0,min(1,mouth))*.65
    return max(candidates,key=weight)

def face_path(source,start,end,speaker=False):
    """Sample largest/most continuous face, smooth missing detections and centre fallback."""
    try:
        import cv2
    except ImportError as exc:
        raise RuntimeError("Install opencv-python-headless to use face tracking.") from exc
    detector=cv2.CascadeClassifier(cv2.data.haarcascades+"haarcascade_frontalface_default.xml")
    if detector.empty(): raise RuntimeError("OpenCV face detector is unavailable.")
    cap=cv2.VideoCapture(str(source))
    if not cap.isOpened(): raise RuntimeError("OpenCV could not decode this video.")
    points=[]; previous=(.5,.5); seen=0
    step=max(.22,(end-start)/239) if speaker else max(.65,(end-start)/119)
    old_patches=[]
    try:
        for i in range(max(1,math.ceil((end-start)/step))):
            check()
            t=i*step
            cap.set(cv2.CAP_PROP_POS_MSEC,(start+t)*1000)
            ok,frame=cap.read()
            if not ok:
                points.append((t,*previous))
                continue
            h,w=frame.shape[:2]; scale=min(1,640/max(w,h))
            if scale<1: frame=cv2.resize(frame,(round(w*scale),round(h*scale)))
            h,w=frame.shape[:2]
            gray=cv2.equalizeHist(cv2.cvtColor(frame,cv2.COLOR_BGR2GRAY))
            faces=detector.detectMultiScale(gray,scaleFactor=1.12,minNeighbors=5,minSize=(28,28))
            if len(faces):
                candidates=[]; patches=[]
                for x,y,b,c in faces:
                    cx,cy,area=(x+b/2)/w,(y+c/2)/h,(b*c)/(w*h)
                    activity=0
                    if speaker:
                        # Compare normalized lower-face movement while discounting whole-face movement.
                        patch=cv2.resize(gray[y:y+c,x:x+b],(48,48))
                        if old_patches:
                            ox,oy,old=min(old_patches,key=lambda q:math.hypot(q[0]-cx,q[1]-cy))
                            if math.hypot(ox-cx,oy-cy)<.12:
                                diff=cv2.absdiff(old,patch)
                                lower=float(diff[27:43,12:36].mean());upper=float(diff[7:25,8:40].mean())
                                activity=max(0,min(1,(lower-upper*.85-1.5)/11))
                        patches.append((cx,cy,patch))
                    candidates.append((cx,cy,area,activity))
                if speaker:
                    x,y,_,_=choose_subject(candidates,previous,bool(seen));old_patches=patches
                else:
                    x,y,_,_=max(candidates,key=lambda p:p[2]/(.06+math.hypot(p[0]-previous[0],p[1]-previous[1])) if seen else p[2])
                a=.48 if seen else 1
                previous=(previous[0]*(1-a)+x*a,previous[1]*(1-a)+y*a)
                seen+=1
            elif speaker: old_patches=[]
            points.append((t,*previous))
    finally: cap.release()
    return points,seen

def motion_expression(points,index):
    """Continuous piecewise-linear trajectory, clamped at both ends."""
    if not points: return "0.5"
    value=f"{points[0][index]:.6f}"
    for left,right in zip(points,points[1:]):
        dt=right[0]-left[0]; delta=right[index]-left[index]
        if dt>0 and abs(delta)>.00001:
            value+=f"+({delta:.6f})*clip((t-{left[0]:.4f})/{dt:.4f},0,1)"
    return value

def crop_filter(points,width=1080,height=1920):
    x,y=motion_expression(points,1),motion_expression(points,2)
    return (f"[0:v]scale={width}:{height}:force_original_aspect_ratio=increase:force_divisible_by=2,"
            f"crop={width}:{height}:x='clip(iw*({x})-ow/2,0,iw-ow)':y='clip(ih*({y})-oh*0.42,0,ih-oh)',setsar=1")
