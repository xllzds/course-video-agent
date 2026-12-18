"""用当前页和用户确认的讲稿制作字幕短片。"""
from pathlib import Path
import asyncio,io,shutil,subprocess,wave,re,json,math
from PIL import Image,ImageDraw,ImageFont
ROOT=Path(__file__).resolve().parents[2]
FF=ROOT/'node_modules/@ffmpeg-installer/win32-x64/ffmpeg.exe'
from src.render.storyboard import plan
from src.render.animate import encode

def executable():
    exe=str(FF) if FF.exists() else shutil.which("ffmpeg")
    if not exe:
        import imageio_ffmpeg
        exe=imageio_ffmpeg.get_ffmpeg_exe()
    return exe

def ff(*args,cwd=None):
    subprocess.run([executable(),'-nostdin','-loglevel','error','-y',*map(str,args)],check=True,timeout=160,cwd=cwd)

async def speak(text,path):
    import edge_tts
    for i in range(2):
        try:
            await asyncio.wait_for(edge_tts.Communicate(text,'zh-CN-XiaoxiaoNeural').save(str(path)),35)
            return
        except Exception:
            if i:raise RuntimeError("在线配音暂不可用，请重试或改用离线字幕模式。")

def stamp(t):
    return f"00:{t//60000:02}:{t//1000%60:02},{t%1000:03}"

def lines(t,font,width):
    out=['']
    for ch in t:
        if font.getlength(out[-1]+ch)>width:out.append('')
        out[-1]+=ch
    return out

def compose(out,raw,n,script,voice,animated=True,reuse=None,overrides=None):
    out.mkdir(parents=True,exist_ok=True)
    scenes=plan(script,overrides if animated else None)
    chunks=[s["text"] for s in scenes]
    if not animated:
        page=Image.open(io.BytesIO(raw)).convert("RGB")
        page.thumbnail((524,640))
        base=Image.new('RGB',(1280,720),'#0b2033')
        base.paste(page,((600-page.width)//2,(720-page.height)//2))
        def font(size):return ImageFont.truetype('msyh.ttc',size)
    cached=None
    if voice and reuse:
        for path in reuse.glob("*/timeline.json"):
            try:
                prior=json.loads(path.read_text("utf8"))
                if [r["text"] for r in prior]!=chunks:continue
                if not all((path.parent/f"{j}.wav").is_file() for j in range(len(chunks))):continue
                cached=path.parent
                break
            except (ValueError,OSError,TypeError,KeyError):continue
    pcm=bytearray()
    timeline=[]
    for i,text in enumerate(chunks):
        start=len(pcm)//48
        if voice:
            mp=out/f'{i}.mp3'
            if cached:
                wav=cached/f'{i}.wav'
            else:
                asyncio.run(speak(text,mp))
                wav=mp.with_suffix('.wav')
                ff('-i',mp,'-ar',24000,'-ac',1,wav)
            with wave.open(str(wav),'rb') as w:pcm.extend(w.readframes(w.getnframes()))
        else:
            pcm.extend(bytes(max(2500,len(text)*235)*48))
        end=len(pcm)//48
        timeline.append(dict(page=n,text=text,start=start,end=end))
        if animated:
            timeline[-1]['scene']=scenes[i]
            continue
        img=base.copy()
        g=ImageDraw.Draw(img)
        g.text((628,90),f'教材讲读    /    第 {n} 页',font=font(26),fill='#5fe2ca')
        g.text((628,558),f'{i+1:02}    /    {len(chunks):02}',font=font(24),fill='#afc3db')
        f=font(36)
        rows=lines(text,f,580)
        g.multiline_text((628,332-len(rows)*30),'\n'.join(rows),font=f,fill='white',spacing=20)
        g.rectangle((628,623,1200,628),fill='#304c66')
        g.rectangle((628,623,628+572*(i+1)/len(chunks),628),fill='#5fe2ca')
        img.save(out/f'{i}.png')
    (out/'timeline.json').write_text(json.dumps(timeline,indent=2,ensure_ascii=False),'utf8')
    (out/'lesson.srt').write_text('\n\n'.join(f"{i+1}\n{stamp(t['start'])} --> {stamp(t['end'])}\n{t['text']}" for i,t in enumerate(timeline)),'utf-8-sig')
    with wave.open(str(out/'audio.wav'),'wb') as w:
        w.setparams((1,2,24000,0,'NONE','NONE'));w.writeframes(pcm)
    if animated:
        encode(executable(),out,timeline)
        return end
    # 每句用原图重复到下一句的起始帧，避免逐段舍入导致累计误差。
    listing=[]
    prev=0
    for i,t in enumerate(timeline):
        stop=math.ceil(t['end']*.024)
        listing.extend([f"file '{i}.png'"]*(stop-prev))
        prev=stop
    (out/'frames.txt').write_text('\n'.join(listing),'ascii')
    ff('-r',24,'-f','concat','-i','frames.txt','-i','audio.wav',
       '-c:v','libx264','-preset','veryfast','-threads',4,'-pix_fmt','yuv420p',
       '-c:a','aac','-movflags','+faststart','lesson.mp4',cwd=out)
    return end
