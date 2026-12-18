"""PDF 坐标采用原始页面坐标，页号从 1 开始。"""
import re
from src.script_gen.teacher import prepare
from .ocr import recognize
from pathlib import Path
import pymupdf as pdf

def parse(path:Path, first:int, last:int|None,force_ocr=False):
    with pdf.open(path) as doc:
        if doc.needs_pass:
            raise ValueError("PDF 有密码，请先解锁再上传。")
        if not doc.is_pdf or not len(doc):
            raise ValueError("文件中没有可读的 PDF 页面。")
        if last is None:
            last=min(len(doc),first+19)
        if not 1<=first<=last<=len(doc) or last-first>=20:
            raise ValueError(f"这份教材共 {len(doc)} 页。请按 PDF 页码选择连续的 1 至 20 页。")
        pages=[]
        for n in range(first,last+1):
            p=doc[n-1]
            blocks=[]
            for x,y,r,b,t,*rest in p.get_text("blocks",sort=True):
                if rest[1]==0 and t.strip():
                    blocks.append(dict(text=t.strip(),bbox=[x,y,r,b]))
            images=[]
            for item in p.get_image_info():
                if item["width"]>0 and item["height"]>0:
                    images.append({k:item[k] for k in ("bbox","width","height")})
            native="".join(x["text"] for x in blocks)
            sparse=len(re.findall(r"[\w\u4e00-\u9fff]",native))<35
            big=any(pdf.Rect(im["bbox"]).get_area()>.42*p.rect.get_area() for im in images)
            method="native"
            warning=""
            if force_ocr or not native.strip() or (sparse and big) or native.count("�")>len(native)*.10:
                try:
                    found=recognize(p)
                    if found and (force_ocr or len("".join(b["text"] for b in found))>=len(native) or "�" in native):
                        blocks=found
                        method="ocr"
                    elif not found:
                        warning="本地识别未找到清晰文字，请尝试裁切正文或使用更清晰的图片。"
                except Exception:
                    import traceback
                    traceback.print_exc()
                    warning="本地 OCR 运行失败，请检查依赖或启动窗口中的提示。"
            text="\n".join(b["text"] for b in blocks)
            pages.append(prepare(dict(number=n,width=p.rect.width,height=p.rect.height,rotation=p.rotation,
                method=method,warning=warning,blocks=blocks,images=images,text=text)))
        return dict(total=len(doc),pages=pages)

def png(path,number,box=None):
    with pdf.open(path) as doc:
        p=doc[number-1]
        rect=p.rect if box is None else (pdf.Rect(box)*p.rotation_matrix)&p.rect
        if rect.is_empty:raise ValueError("图像不在可见区域内。")
        scale=min(5,1600/max(rect.width,rect.height))
        return p.get_pixmap(matrix=pdf.Matrix(scale,scale),clip=rect,alpha=False).tobytes('png')

