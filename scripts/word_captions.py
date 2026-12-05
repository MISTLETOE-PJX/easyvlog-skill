"""Turn locally recognized word timestamps into short, editable subtitles."""
import re
from pathlib import Path


def join_words(words):
    result=''
    for word in words:
        text=word['word'].strip()
        if not text:continue
        if result and result[-1].isascii() and result[-1].isalnum() and text[0].isascii() and text[0].isalnum():result+=' '
        result+=text
    return result


def phrases(words,max_chars=16,max_seconds=4.5):
    groups=[];current=[]
    for word in words:
        if not word.get('word'):continue
        if current:
            text=join_words(current+[word])
            gap=float(word['start'])-float(current[-1]['end'])
            if len(text)>max_chars or float(word['end'])-float(current[0]['start'])>max_seconds or gap>.65:
                groups.append(current);current=[]
        current.append(word)
        if re.search(r'[。！？!?]$',word['word']):groups.append(current);current=[]
    if current:groups.append(current)
    return groups


def srt_time(t):
    n=round(max(0,t)*1000);return f'{n//3600000:02d}:{n//60000%60:02d}:{n//1000%60:02d},{n%1000:03d}'


def ass_time(t):
    n=round(max(0,t)*100);return f'{n//360000}:{n//6000%60:02d}:{n//100%60:02d}.{n%100:02d}'


def write_srt(path,groups):
    with Path(path).open('w',encoding='utf8',newline='\n') as f:
        for i,group in enumerate(groups,1):
            start=float(group[0]['start']);end=max(start+.05,float(group[-1]['end']))
            f.write(f'{i}\n{srt_time(start)} --> {srt_time(end)}\n{join_words(group)}\n\n')


def write_ass(path,groups):
    header='''[Script Info]
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080
ScaledBorderAndShadow: yes
[V4+ Styles]
Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding
Style: Caption,Microsoft YaHei,52,&H00E6D9A2,&H00FFFFFF,&H00111111,&H80000000,-1,0,0,0,100,100,0,0,1,3,1,2,90,90,72,1
[Events]
Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text
'''
    events=[]
    for group in groups:
        start=float(group[0]['start']);end=max(start+.05,float(group[-1]['end']))
        text=[]
        for i,word in enumerate(group):
            # Start times are Whisper estimates; duration includes the gap until the next word.
            next_start=float(group[i+1]['start']) if i+1<len(group) else end
            duration=max(1,round((max(next_start,float(word['end']))-float(word['start']))*100))
            value=word['word'].strip().replace('{','（').replace('}','）').replace('\\','／')
            if i and group[i-1]['word'].strip()[-1:].isascii() and group[i-1]['word'].strip()[-1:].isalnum() and value[:1].isascii() and value[:1].isalnum():value=' '+value
            text.append('{\\kf'+str(duration)+'}'+value)
        effects=r'{\fad(100,100)\fscx98\fscy98\t(0,180,\fscx100\fscy100)}'
        events.append(f'Dialogue: 0,{ass_time(start)},{ass_time(end)},Caption,,0,0,0,,{effects}'+''.join(text))
    Path(path).write_text(header+'\n'.join(events)+'\n',encoding='utf8')
