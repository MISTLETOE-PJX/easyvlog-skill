"""Track a user-selected region locally using sparse optical flow and draw a label."""
import argparse,json,shutil,subprocess,tempfile
from pathlib import Path
import cv2
import numpy as np

def main():
    p=argparse.ArgumentParser(description='跟踪用户指定区域并添加框与箭头；需要 OpenCV')
    p.add_argument('--input',required=True); p.add_argument('--output',required=True)
    p.add_argument('--rect',required=True,help='起始矩形 x,y,width,height，以原始视频像素为单位')
    p.add_argument('--label',default='重点'); p.add_argument('--duration',type=float,default=10)
    p.add_argument('--ffmpeg',default=shutil.which('ffmpeg') or 'ffmpeg'); args=p.parse_args()
    x,y,w,h=map(float,args.rect.split(',')); cap=cv2.VideoCapture(str(Path(args.input).resolve()))
    fps=cap.get(cv2.CAP_PROP_FPS); width=int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)); height=int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    ok,frame=cap.read()
    if not ok or fps<=0: raise ValueError('无法读取视频')
    if x<0 or y<0 or w<=0 or h<=0 or x+w>width or y+h>height: raise ValueError('目标矩形超出画面')
    scale=min(1,640/width); sw=int(width*scale); sh=int(height*scale)
    def gray(img): return cv2.cvtColor(cv2.resize(img,(sw,sh)),cv2.COLOR_BGR2GRAY)
    def features(g,box):
        mask=np.zeros(g.shape,dtype=np.uint8); bx,by,bw,bh=map(int,box)
        mask[max(0,by):min(sh,by+bh),max(0,bx):min(sw,bx+bw)]=255
        return cv2.goodFeaturesToTrack(g,maxCorners=100,qualityLevel=.02,minDistance=4,mask=mask)
    box=np.array([x,y,w,h])*scale; prev=gray(frame); pts=features(prev,box); records=[]; good=0; total=0
    for frame_no in range(int(args.duration*fps)):
        if frame_no:
            ok,frame=cap.read()
            if not ok: break
            cur=gray(frame); tracked=False
            if pts is not None and len(pts)>=4:
                new,status,_=cv2.calcOpticalFlowPyrLK(prev,cur,pts,None,winSize=(21,21),maxLevel=3)
                if new is not None and status is not None:
                    mask=status.reshape(-1)==1; old=pts.reshape(-1,2)[mask]; newpts=new.reshape(-1,2)[mask]
                    if len(newpts)>=4:
                        shift=np.median(newpts-old,axis=0)
                        if np.linalg.norm(shift)<35:
                            box[:2]+=shift; box[0]=np.clip(box[0],0,sw-box[2]); box[1]=np.clip(box[1],0,sh-box[3]); tracked=True
                            pts=newpts.reshape(-1,1,2)
            if frame_no%10==0 or pts is None or len(pts)<8: pts=features(cur,box)
            good+=int(tracked); total+=1; prev=cur
        if frame_no%3==0:
            records.append((frame_no/fps,tuple(int(v/scale) for v in box)))
    cap.release()
    out=Path(args.output).resolve(); out.parent.mkdir(parents=True,exist_ok=True)
    if out==Path(args.input).resolve(): raise ValueError('输出不能覆盖输入素材')
    with tempfile.TemporaryDirectory(prefix='easyvlog-track-') as tmp:
        header=f'''[Script Info]\nScriptType: v4.00+\nPlayResX: {width}\nPlayResY: {height}\n[V4+ Styles]\nFormat: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding\nStyle: Label,Microsoft YaHei,{max(24,int(height*.045))},&H00FFFFFF,&H000000FF,&H00101010,&H80000000,-1,0,0,0,100,100,0,0,1,3,1,7,0,0,0,1\n[Events]\nFormat: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text\n'''
        def stamp(t):
            n=round(t*100); return f'{n//360000}:{n//6000%60:02d}:{n//100%60:02d}.{n%100:02d}'
        lines=[]; safe=args.label.replace('{','（').replace('}','）').replace('\\','／')
        for i,(t,(bx,by,bw,bh)) in enumerate(records):
            end=records[i+1][0] if i+1<len(records) else min(args.duration,t+3/fps)
            if end<=t: continue
            labelx=max(10,bx-20); labely=max(10,by-int(height*.08))
            shape=rf'{{\an7\pos({bx},{by})\p1\1a&HFF&\3c&H66DDFF&\bord3}}m 0 0 l {bw} 0 {bw} {bh} 0 {bh} 0 0{{\p0}}'
            label=rf'{{\an7\pos({labelx},{labely})}}{safe} ↓'
            for layer,text in ((0,shape),(1,label)):
                lines.append(f'Dialogue: {layer},{stamp(t)},{stamp(end)},Label,,0,0,0,,{text}')
        (Path(tmp)/'track.ass').write_text(header+'\n'.join(lines),encoding='utf-8')
        cmd=[args.ffmpeg,'-hide_banner','-loglevel','error','-y','-i',str(Path(args.input).resolve()),'-t',str(args.duration),'-vf','ass=track.ass','-c:v','libx264','-preset','veryfast','-crf','20','-c:a','aac','-movflags','+faststart',str(out)]
        subprocess.run(cmd,cwd=tmp,check=True)
    print(json.dumps({'output':str(out),'tracked_frame_fraction':round(good/max(1,total),3),'warning':'光流跟踪可能漂移，必须人工检查'},ensure_ascii=False))

if __name__=='__main__':main()
