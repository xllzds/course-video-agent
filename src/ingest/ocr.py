"""离线文字识别。仅在需要时初始化本地中文模型。"""
from functools import lru_cache
from PIL import Image,ImageOps
import io
import pymupdf as pdf

@lru_cache(maxsize=1)
def engine():
    from rapidocr_onnxruntime import RapidOCR
    return RapidOCR(intra_op_num_threads=3,inter_op_num_threads=1,det_limit_side_len=1100)

def image_page(stream,target):
    with Image.open(stream) as im:
        if im.format not in ('JPEG','PNG','WEBP','BMP','TIFF'):
            raise ValueError('图片格式暂不支持。')
        if im.width*im.height>50000000:
            raise ValueError('图片超过 5000 万像素，请缩小后再试。')
        if getattr(im,'n_frames',1)>1:
            raise ValueError('请上传单张静态图片，多页教材请使用 PDF。')
        pic=ImageOps.exif_transpose(im)
        pic.thumbnail((3500,3500))
        rgba=pic.convert('RGBA')
        bg=Image.new('RGB',pic.size,'white')
        bg.paste(rgba,mask=rgba.getchannel('A'))
        buf=io.BytesIO()
        bg.save(buf,format='PNG')
        with pdf.open() as doc:
            p=doc.new_page(width=pic.width,height=pic.height)
            p.insert_image(p.rect,stream=buf.getvalue())
            doc.save(target,deflate=True)

def recognize(page):
    scale=min(4,1960/max(page.rect.width,page.rect.height))
    pix=page.get_pixmap(matrix=pdf.Matrix(scale,scale),alpha=False)
    rows,_=engine()(pix.tobytes('png'))
    result=[]
    for quad,t,score in rows or []:
        if not t.strip():continue
        xs,ys=zip(*quad)
        box=pdf.Rect(min(xs)/scale,min(ys)/scale,max(xs)/scale,max(ys)/scale)*page.derotation_matrix
        result.append(dict(text=t.strip(),bbox=list(box),confidence=round(float(score),3)))
    return result
