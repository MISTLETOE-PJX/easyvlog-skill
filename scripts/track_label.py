"""Track a user-selected region locally using sparse optical flow and draw a label."""
import argparse,json,math,shutil,subprocess,tempfile,unicodedata
from pathlib import Path
import cv2
import numpy as np

def main():
    p=argparse.ArgumentParser(description='跟踪用户指定区域并添加轻量标签；需要 OpenCV')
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
    box=np.array([x,y,w,h])*scale; display=box.copy(); prev=gray(frame); pts=features(prev,box); records=[]; good=0; total=0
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
        display[:2] += (box[:2]-display[:2])*.22
        if frame_no%3==0:
            records.append((frame_no/fps,tuple(int(v/scale) for v in display)))
    cap.release()
    out=Path(args.output).resolve(); out.parent.mkdir(parents=True,exist_ok=True)
    if out==Path(args.input).resolve(): raise ValueError('输出不能覆盖输入素材')
    with tempfile.TemporaryDirectory(prefix='easyvlog-track-') as tmp:
        font_size=max(18,int(height*.031))
        header=f'''[Script Info]\nScriptType: v4.00+\nPlayResX: {width}\nPlayResY: {height}\n[V4+ Styles]\nFormat: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding\nStyle: Label,Microsoft YaHei,{font_size},&H00FFFFFF,&H000000FF,&H00141414,&H80000000,-1,0,0,0,100,100,0,0,1,1,0,4,0,0,0,1\n[Events]\nFormat: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text\n'''
        def stamp(t):
            n=round(t*100); return f'{n//360000}:{n//6000%60:02d}:{n//100%60:02d}.{n%100:02d}'
        lines=[]; safe=args.label.replace('{','（').replace('}','）').replace('\\','／').replace('\n',' ')
        # The tracking rectangle is internal only. Draw a small translucent label
        # and a slender leader to its upper edge instead of framing the subject.
        units=sum(1 if unicodedata.east_asian_width(ch) in ('W','F') else .58 for ch in safe)
        panel_w=min(width-20,max(font_size*3,int(font_size*(units+1.8))))
        panel_h=int(font_size*1.65); radius=max(4,int(panel_h*.25))
        for i,(t,(bx,by,bw,bh)) in enumerate(records):
            end=records[i+1][0] if i+1<len(records) else min(args.duration,t+3/fps)
            if end<=t: continue
            anchor_x=min(width-6,max(6,bx+bw//2)); anchor_y=min(height-6,max(6,by))
            labelx=min(width-panel_w-10,max(10,bx)); labely=max(8,by-panel_h-20)
            line_x=labelx+panel_w//2; line_y=labely+panel_h
            dx=anchor_x-line_x; dy=anchor_y-line_y; length=max(1,math.hypot(dx,dy)); nx=-dy/length; ny=dx/length
            # Thin polygon for the leader, with a subtle cyan tint.
            leader=f'm {round(line_x+nx)} {round(line_y+ny)} l {round(anchor_x+nx)} {round(anchor_y+ny)} {round(anchor_x-nx)} {round(anchor_y-ny)} {round(line_x-nx)} {round(line_y-ny)}'
            line=rf'{{\an7\pos(0,0)\p1\bord0\1c&HDFCC9C&\1a&H20&}}{leader}{{\p0}}'
            r=radius; pw=panel_w; ph=panel_h
            rounded=f'm {r} 0 l {pw-r} 0 b {pw} 0 {pw} 0 {pw} {r} l {pw} {ph-r} b {pw} {ph} {pw} {ph} {pw-r} {ph} l {r} {ph} b 0 {ph} 0 {ph} 0 {ph-r} l 0 {r} b 0 0 0 0 {r} 0'
            panel=rf'{{\an7\pos({labelx},{labely})\p1\bord0\1c&H201B18&\1a&H50&}}{rounded}{{\p0}}'
            marker=rf'{{\an7\pos({anchor_x-3},{anchor_y-3})\p1\bord0\1c&HDFCC9C&}}m 3 0 b 5 0 6 1 6 3 b 6 5 5 6 3 6 b 1 6 0 5 0 3 b 0 1 1 0 3 0{{\p0}}'
            label=rf'{{\an4\pos({labelx+int(font_size*.55)},{labely+panel_h//2})}}{safe}'
            for layer,text in ((0,line),(0,marker),(1,panel),(2,label)):
                lines.append(f'Dialogue: {layer},{stamp(t)},{stamp(end)},Label,,0,0,0,,{text}')
        (Path(tmp)/'track.ass').write_text(header+'\n'.join(lines),encoding='utf-8')
        cmd=[args.ffmpeg,'-hide_banner','-loglevel','error','-y','-i',str(Path(args.input).resolve()),'-t',str(args.duration),'-vf','ass=track.ass','-c:v','libx264','-preset','veryfast','-crf','20','-c:a','aac','-movflags','+faststart',str(out)]
        subprocess.run(cmd,cwd=tmp,check=True)
    print(json.dumps({'output':str(out),'tracked_frame_fraction':round(good/max(1,total),3),'warning':'光流跟踪可能漂移，必须人工检查'},ensure_ascii=False))

if __name__=='__main__':main()
