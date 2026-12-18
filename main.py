from pathlib import Path
import os,sys,json,uuid,shutil,threading,webbrowser,socket,traceback
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'.deps'))
from fastapi import FastAPI,HTTPException,UploadFile,Request
from fastapi.responses import FileResponse,Response
from pydantic import BaseModel,Field,StrictBool
from starlette.middleware.trustedhost import TrustedHostMiddleware
from src.ingest.ocr import image_page
from src.ingest.pdf_reader import parse,png
from src.compose.lesson import compose
from src.render.storyboard import plan
from src.script_gen.teacher import prepare,local
from src.script_gen import cloud
import uvicorn
DATA=ROOT/'output/books'
app=FastAPI(docs_url=None,redoc_url=None,openapi_url=None)
app.add_middleware(TrustedHostMiddleware,allowed_hosts=['127.0.0.1','localhost','testserver'])
lock=threading.Lock()

@app.middleware('http')
async def local_only(request:Request,call_next):
    if request.method=='POST' and request.headers.get('x-local-book')!='1':
        return Response(status_code=403)
    res=await call_next(request)
    res.headers['X-Content-Type-Options']='nosniff'
    res.headers['X-Frame-Options']='DENY'
    return res

@app.get('/')
def index():return FileResponse(ROOT/'web/index.html')
@app.get('/demo')
def demo():return FileResponse(ROOT/'samples/gpio.pdf',media_type='application/pdf')

@app.post('/books')
def upload(file:UploadFile,first:int=1,last:int|None=None,ocr:bool=False):
    folder=DATA/uuid.uuid4().hex
    folder.mkdir(parents=True)
    path=folder/'source.pdf'
    try:
        name=Path(file.filename or "").name
        ext=Path(name).suffix.lower()
        if file.size and file.size>100*1024**2:raise ValueError('文件超过 100 MB，请拆分章节后上传。')
        if ext=='.pdf':
            if b'%PDF-' not in file.file.read(1024):raise ValueError('请选择有效的 PDF 文件。')
            file.file.seek(0)
            with path.open('wb') as f:shutil.copyfileobj(file.file,f)
        elif ext in ('.jpg','.jpeg','.png','.webp','.bmp','.tif','.tiff'):
            with lock:image_page(file.file,path)
            first,last,ocr=1,1,True
        else:raise ValueError('请上传 PDF 或 JPG、PNG、WebP、BMP、TIFF 图片。')
        with lock:doc=parse(path,first,last,ocr)
        doc['source_type']='pdf' if ext=='.pdf' else 'image'
        doc.update(id=folder.name,name=Path(file.filename).name)
        (folder/'document.json').write_text(json.dumps(doc,ensure_ascii=False,indent=2),'utf8')
        return doc
    except Exception as e:
        shutil.rmtree(folder,ignore_errors=True)
        raise HTTPException(400,str(e) if isinstance(e,ValueError) else '无法解析，请检查图片或 PDF 是否损坏。')

def book(key:uuid.UUID):
    path=DATA/key.hex
    if not (path/'document.json').exists():raise HTTPException(404,'未找到教材。')
    return path
def page(folder,n):
    doc=json.loads((folder/'document.json').read_text('utf8'))
    for item in doc['pages']:
        if item['number']==n:return item
    raise HTTPException(404,'此页不在解析范围。')

@app.get('/books/{key}/document.json')
def export(key:uuid.UUID):
    doc=json.loads((book(key)/'document.json').read_text('utf8'))
    for item in doc['pages']:
        if 'raw_text' not in item:prepare(item)
    return doc

@app.get('/recovered')
def recovered(request:Request):
    if request.headers.get('x-local-book')!='1':raise HTTPException(403)
    return [dict(id=p.parent.name,name=p.read_text('utf8')) for p in sorted(DATA.glob('*/recovered.txt'))
            if (p.parent/'document.json').exists()]

@app.get('/config')
def config():
    return {'cloud':bool(cloud.key())}

class Rewrite(BaseModel):
    number:int
    text:str=Field(min_length=1,max_length=12000)
    online:StrictBool=False

@app.post('/books/{key}/rewrite')
def rewrite(key:uuid.UUID,body:Rewrite):
    folder=book(key)
    item=page(folder,body.number)
    if not body.text.strip():raise HTTPException(400,'请先填写校对文字。')
    try:
        result=cloud.generate(body.text) if body.online else local(body.text)
    except ValueError as e:
        raise HTTPException(400,str(e))
    if not result['script']:
        raise HTTPException(400,'当前主题还没有匹配的离线讲解规则。请使用 AI 改写或手动编写讲稿。')
    with lock:
        path=folder/'document.json'
        doc=json.loads(path.read_text('utf8'))
        for p in doc['pages']:
            if p['number']==body.number:
                if 'raw_text' not in p:prepare(p)
                p.pop("evidence_ids",None)
                p.update(result,text=body.text,reviewed=True)
        tmp=path.with_suffix('.tmp')
        tmp.write_text(json.dumps(doc,ensure_ascii=False,indent=2),'utf8')
        tmp.replace(path)
    return result

@app.get('/books/{key}/{n}.png')
def preview(key:uuid.UUID,n:int,image:int|None=None):
    folder=book(key)
    item=page(folder,n)
    if image is not None and not 0<=image<len(item['images']):raise HTTPException(404)
    box=None if image is None else item['images'][image]['bbox']
    with lock:return Response(png(folder/'source.pdf',n,box),media_type='image/png')

class Lesson(BaseModel):
    number:int
    script:str=Field(min_length=1,max_length=300)
    voice:StrictBool=False
    animated:StrictBool=True
    shots:list[dict|None]|None=Field(default=None,max_length=16)

@app.post('/visual-plan')
def visual_plan(body:Lesson):
    from src.render.visual import design
    try:return design(body.script)
    except ValueError as e:raise HTTPException(400,str(e))

@app.post('/frame/{index}')
def preview_frame(index:int,body:Lesson,percent:int=85):
    import io
    from src.render.animate import frame,canvas
    try:rows=plan(body.script,body.shots)
    except ValueError as e:raise HTTPException(400,str(e))
    if not 0<=index<len(rows) or not 0<=percent<=100:raise HTTPException(400,'无效预览位置')
    row=rows[index]
    base=canvas(row,index,len(rows),body.number)
    buf=io.BytesIO()
    frame(base,row,percent/100,(index+percent/100)/len(rows)).resize((800,450)).save(buf,'PNG')
    return Response(buf.getvalue(),media_type='image/png')


@app.post('/storyboard')
def storyboard(body:Lesson):
    try:return plan(body.script,body.shots)
    except ValueError as e:raise HTTPException(400,str(e))

@app.post('/books/{key}/lesson')
def lesson(key:uuid.UUID,body:Lesson):
    folder=book(key)
    page(folder,body.number)
    out=folder/uuid.uuid4().hex
    raw=None
    if not body.animated:
        with lock:raw=png(folder/'source.pdf',body.number)
    try:
        duration=compose(out,raw,body.number,body.script,body.voice,body.animated,folder,body.shots)
        return dict(url=f'/books/{key}/{out.name}/',ms=duration)
    except Exception as e:
        traceback.print_exc()
        raise HTTPException(400,str(e) if isinstance(e,(ValueError,RuntimeError)) else '视频合成失败，请检查启动窗口中的提示。')

@app.get('/books/{key}/{job}/{filename}')
def result(key:uuid.UUID,job:uuid.UUID,filename:str):
    if filename not in ('lesson.mp4','lesson.srt','timeline.json'):raise HTTPException(404)
    p=book(key)/job.hex/filename
    if not p.exists():raise HTTPException(404)
    return FileResponse(p,media_type='video/mp4' if filename.endswith('mp4') else 'application/octet-stream')

if __name__=='__main__':
    if '--connect' in sys.argv:
        from src.script_gen.connect import configure
        if not configure():sys.exit(0)
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0))
        port=sock.getsockname()[1]
    url=f'http://127.0.0.1:{port}/'
    print('教材助手已启动，请保持此窗口打开。关闭窗口可停止服务。',url,flush=True)
    if '--no-browser' not in sys.argv:threading.Timer(1.5,webbrowser.open,args=(url,)).start()
    uvicorn.run(app,host='127.0.0.1',port=port,log_level='warning')


