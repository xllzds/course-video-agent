"""1280×720、24 fps。每帧由讲稿、句内时间及模板决定。"""
from functools import lru_cache
from math import sin,cos,pi,ceil
import subprocess
from PIL import Image,ImageDraw,ImageFont
W,H=1280,720
bg='#081A2B'; panel='#112F46'; ink='#F1F7FC'; mint='#55E3C3'; gold='#FFBE68'; blue='#82BBFE'; dim='#9AB4CA'; grid='#1E4056'
@lru_cache(maxsize=40)
def font(size,bold=False):
    return ImageFont.truetype('msyhbd.ttc' if bold else 'msyh.ttc',size)
def clamp(v):return max(0,min(1,v))
def ease(v):return 1-(1-clamp(v))**3

@lru_cache(maxsize=320)
def glyph(s,size,color,bold):
    f=font(size,bold)
    a,b,c,d=f.getbbox(s)
    im=Image.new('RGBA',(max(1,c-a+6),max(1,d-b+6)))
    ImageDraw.Draw(im).text((3-a,3-b),s,font=f,fill=color)
    return im

def label(im,x,y,s,size=28,c=ink,bold=False,maxw=1150):
    while size>12 and font(size,bold).getlength(s)>maxw:size-=1
    layer=glyph(s,size,c,bold)
    im.paste(layer,(round(x-layer.width/2),round(y-layer.height/2)),layer)

def box(d,x,y,w,h,c=panel,edge=None,r=20):
    d.rounded_rectangle((x-w/2,y-h/2,x+w/2,y+h/2),r,fill=c,outline=edge,width=2)
def dot(d,x,y,r,c):
    d.ellipse((x-r,y-r,x+r,y+r),fill=c)
def arrow(d,x,r,y,t):
    if t<=0:return
    end=x+(r-x)*ease(t*3)
    d.line((x,y,end,y),fill='#397083',width=4)
    d.polygon([(end-11,y-8),(end+2,y),(end-11,y+8)],mint)
    dot(d,x+(end-x)*((t*2)%1),y,5,mint)

def icon(im,name,x,y,u,c=mint):
    d=ImageDraw.Draw(im)
    def rect(a,b,w,h,fill=bg,edge=c,r=10):box(d,x+a,y+b,w,h,fill,edge,r)
    def ln(pts,col=c,w=4):d.line([(x+a,y+b) for a,b in pts],fill=col,width=w,joint='curve')
    def circle(a,b,r,col=c):dot(d,x+a,y+b,r,col)
    if name in ('chip','device'):
        for j in range(-2,3):
            z=j*20
            for k in (-1,1):
                ln([(z,56*k),(z,72*k)],dim,5);ln([(56*k,z),(72*k,z)],dim,5)
        rect(0,0,112,112,'#184957',c,14);rect(0,0,78,78)
        for i in range(3):
            for j in range(3):circle((i-1)*20,(j-1)*20,5,c if (i*3+j)<=int(u*18)%10 else grid)
    if name in ('pc','code','doc','image','play'):
        rect(0,-5,182,116,bg,c,12)
        if name=='pc':
            ln([(0,53),(0,70)],dim,6);ln([(-39,70),(39,70)],dim,6)
            for j in range(3):rect(-52+j*52,-6,36,46,[mint,gold,blue][j] if int(u*6)%3==j else grid,None,6)
        elif name=='code':
            ln([(-29,-28),(-55,-5),(-29,18)]);ln([(29,-28),(55,-5),(29,18)])
            ln([(10,-36),(-10,26)],gold)
        elif name=='doc':
            for j in range(4):ln([(-61,j*21-38),(-61+(117-j%2*33)*ease(u*7-j*.65),j*21-38)],ink if j else c,5)
        elif name=='image':
            circle(48,-32,12,gold);ln([(-75,32),(-27,-22),(7,14),(32,-6),(73,32)],c)
        else:
            d.polygon([(x-13,y-36),(x+29,y-10),(x-13,y+14)],gold)
            ln([(-68,35),(68,35)],grid);ln([(-68,35),(-68+136*u,35)],c)
    if name in ('sensor','target','dial'):
        for radius in (23,43,63):
            d.ellipse((x-radius,y-radius,x+radius,y+radius),outline=grid if radius==43 else c,width=3)
        a=u*2*pi
        if name=='target':ln([(0,0),(49,-49),(69,-50),(53,-36)],gold,5)
        else:ln([(0,0),(62*cos(a),62*sin(a))],gold,5)
        circle(0,0,7,ink)
    if name=='thermo':
        rect(0,-6,30,109,bg,dim,14)
        circle(0,42,25,gold)
        ln([(0,42),(0,32-78*ease(u*1.55))],gold,10)
        for j in range(4):ln([(23,-48+j*23),(37,-48+j*23)],dim,3)
    if name=='heater':
        rect(0,50,150,14,gold,None,6)
        for j in (-1,0,1):
            ln([(j*39+8*sin(z/11-u*18),30-z) for z in range(86)],gold if u<.9 else dim,5)
    if name in ('oven','bread'):
        rect(0,0,200,130,'#1D485C',c,16);rect(-23,0,129,96,bg,dim,9)
        circle(63,20,14,c);circle(63,20,9,bg)
        rect(63,-22,35,14,c if u<.86 else dim,None,4)
        if name=='bread':
            rect(-23,11,72,51,'#EA9951',gold,10)
            for j in (-1,0,1):circle(-23+j*19,-9,16,gold)
        else:
            ln([(-71,24),(26,24)],dim,3)
            for j in range(3):ln([(-56+32*j+4*sin(z*.18+u*19),11-z) for z in range(39)],gold if u<.86 else dim,3)
    if name=='watch':
        rect(0,0,68,166,grid,dim,13);rect(0,0,126,103,bg,c,26)
        label(im,x,y,'08:%02d'%int(10+u*5),31,c,True)
    if name=='phone':
        rect(0,0,114,194,bg,c,18)
        rect(0,-80,32,6,dim,None,3)
        rect(0,82,34,4,dim,None,2)
        for i in range(3):
            for j in range(3):
                rect((j-1)*28,(i-1)*34,19,20,[mint,blue,gold][(i+j)%3],None,4)

def cards(im,scene,u):
    d=ImageDraw.Draw(im);k=scene['kind'];names=scene['items']
    icons={'compare':['chip','pc'],'devices':['oven','watch'],'phone':['phone','chip'],
        'control':['sensor','chip','target'],'parts':['chip','code','target'],
        'focus':['device','code','target'],'apps':['doc','image','play'],
        'bake':['dial','thermo','heater'],'heat':['oven','dial','target']}[k]
    count=len(icons);xs=[360,920] if count==2 else [237,640,1043]
    for j,(x,key,name) in enumerate(zip(xs,icons,names)):
        t=u-j*(.27 if count==3 else .36)
        c=[mint,gold,blue][j]
        if t<0:continue
        y=363+round(30*(1-ease(t*6)))
        active=t<(.27 if count==3 else .36) or j==count-1
        box(d,x,y,392 if count==2 else 302,300,panel,c if active else grid,24)
        icon(im,key,x,y-31,clamp(t/(1-j*(.27 if count==3 else .36))),c)
        label(im,x,y+100,name,31,c,True,maxw=285)
        if j and k in ('bake','heat','parts','control','focus'):
            if k=='parts' and j==1:label(im,x-202,364,'+',52,mint)
            else:arrow(d,x-240,x-166,363,t)
    if count==2:
        middle={'compare':'VS','devices':'+','phone':'?'}[k]
        if k=='phone' and '观点' in scene['title']:arrow(d,582,697,362,u-.25)
        else:label(im,640,363,middle,42,dim,True)
    if k=='compare' and u>.64:
        for x,t in zip(xs,['围绕特定任务','支持多种应用']):label(im,x,554,t,24,dim)
    if k=='bake':label(im,640,552,'温控示意   ·   实际程序还可以包含揉面、发酵等步骤',22,dim)
    if k=='phone' and '观点' in scene['title']:label(im,640,552,'教材中的一种划分方式，分类口径存在争议',23,gold)

def waveform(im,scene,u):
    d=ImageDraw.Draw(im);k=scene['kind']
    box(d,640,365,1110,340,panel)
    x0=305;span=810
    for j in range(17):
        x=x0+j*span/16
        d.line((x,220,x,493),grid,2)
    ratio=4 if '四分频' in scene['items'] else 2
    end=x0+span*clamp(u*1.38)
    for j,s in enumerate(scene['items'] if k=='clock' else ['输入信号']):
        y=(285+j*144) if k=='clock' else 347
        label(im,188,y,s,23,dim)
        def bit(v):
            if k=='clock':return int(v*16/(ratio if j else 1))%2
            if k=='edge':return int(v<.45) if '下降沿' in scene['items'] else int(v>=.45)
            return int(v<.28 or .31<v<.36 or .40<v<.43)
        pts=[]
        for x in range(x0,min(x0+span,int(end))):
            z=y+40-80*bit((x-x0)/span)
            if pts and pts[-1][1]!=z:pts.append((x,pts[-1][1]))
            pts.append((x,z))
        if len(pts)>1:d.line(pts,fill=gold if j else mint,width=5)
    if k!='clock' and u>.35:label(im,640,464,'  →  '.join(scene['items']),28,gold,True)
    d.line((end,218,end,493),blue,2)
    label(im,640,561,'示意波形     /     时间向右',22,dim)

def pull(im,scene,u):
    d=ImageDraw.Draw(im)
    state=scene.get('state','both')
    closed=state=='closed' or (state=='both' and .43<=u<.87)
    c=gold if closed else mint
    box(d,640,365,1080,360,panel)
    label(im,380,210,'VCC',24,mint,True)
    d.line([(380,231),(380,243),(363,252),(397,266),(363,280),(397,294),(380,303),(380,350)],mint,4)
    label(im,248,267,'上拉电阻',25,dim)
    d.line([(380,350),(380,385)],c,4)
    d.line([(380,350),(615,350)],c,4)
    dot(d,380,350,8,c)
    angle=(1-clamp((u-.36)/.07)+clamp((u-.87)/.07))*.78 if state=='both' else (0 if closed else .78)
    dot(d,380+235*((u*2)%1),350,7,ink)
    d.line([(380,385),(380-68*sin(angle),385+68*cos(angle))],c,5)
    d.line([(380,453),(380,482)],gold,4)
    for i in range(3):d.line((352+8*i,482+i*8,408-8*i,482+i*8),gold,4)
    for y in (385,453):dot(d,380,y,7,ink)
    label(im,245,407,'按键',25,dim);label(im,380,521,'GND',20,gold)
    box(d,826,350,420,220,bg,c)
    label(im,825,309,'按下 · 接地' if closed else '松开 · 上拉',30,ink)
    label(im,825,392,'LOW    0' if closed else 'HIGH    1',49,c,True)

def reading(im,scene,u):
    d=ImageDraw.Draw(im)
    items=scene['items']
    # 对长句按语义停顿分行，阅读位置随配音进度移动。
    if len(items)>5:
        items=[scene['text'][i:i+15] for i in range(0,len(scene['text']),15)]
    count=len(items)
    for i,s in enumerate(items):
        y=365+(i-(count-1)/2)*78
        active=min(count-1,int(u*count))==i
        if active:
            box(d,640,y,958,68,panel)
            box(d,170,y,6,50,mint,None,3)
        label(im,640,y,s,36,mint if active else dim,active,maxw=880)
    box(d,640,573,560,4,grid,None,2)
    dot(d,360+u*560,573,6,gold)

def canvas(scene,index,count,page):
    im=Image.new('RGB',(W,H),bg)
    d=ImageDraw.Draw(im)
    for x in range(24,1280,32):
        for y in range(187,568,32):dot(d,x,y,1,'#153147')
    label(im,134,48,'课页   /   嵌入式',24,mint,True)
    label(im,1098,48,f'教材第 {page} 页      {index+1:02} / {count:02}',22,dim)
    d.line((66,84,1214,84),grid,2)
    label(im,640,139,scene['title'],44,ink,True)
    box(d,640,648,1170,100,'#102A40',None,16)
    text=scene['text']
    rows=[text]
    if len(text)>36:
        mid=len(text)//2
        idx=min([j+1 for j,x in enumerate(text) if x in '，、；：' and abs(j-mid)<7] or [mid],key=lambda i:abs(i-mid))
        rows=[text[:idx],text[idx:]]
    for j,s in enumerate(rows):
        label(im,640,647+int((j-(len(rows)-1)/2)*43),s,31,ink,maxw=1100)
    return im

def frame(base,scene,u,progress):
    im=base.copy()
    render={'bake':thermostat,'read':reading,'clock':waveform,'edge':waveform,'bounce':waveform,'pull':pull}.get(scene['kind'],cards)
    if scene['kind']=='phone' and '观点' in scene['title']:render=phone_view
    if scene["kind"] in ("flow","tree","versus","cycle","bits"):render=diagram
    render(im,scene,u)
    ImageDraw.Draw(im).rectangle((0,715,int(progress*W),719),mint)
    return im

def encode(exe,out,timeline):
    args=[exe,'-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s','1280x720',
          '-framerate','24','-i','pipe:0','-i','audio.wav','-c:v','libx264','-preset','veryfast',
          '-threads','4','-crf','17','-pix_fmt','yuv420p','-c:a','aac','-movflags','+faststart','lesson.mp4']
    total=ceil(timeline[-1]['end']*.024)
    with subprocess.Popen(args,cwd=out,stdin=subprocess.PIPE) as proc:
        for i,row in enumerate(timeline):
            scene=row['scene']
            base=canvas(scene,i,len(timeline),row['page'])
            start=ceil(row['start']*.024);end=ceil(row['end']*.024)
            for n in range(start,end):
                im=frame(base,scene,(n-start)/max(1,end-start),(n+1)/total)
                proc.stdin.write(im.tobytes())
        proc.stdin.close()
        if proc.wait(timeout=60):raise RuntimeError('动画编码失败，请检查 FFmpeg。')

def thermostat(im,scene,u):
    d=ImageDraw.Draw(im)
    box(d,278,360,370,316,panel,grid)
    icon(im,'bread',278,320,u,gold)
    # 归一化温度；不代表真实器件参数。达到目标后余热导致短暂超调。
    def temp(v):
        if v<.56:return .14+.66*(v/.56)**.83
        return .8+.07*sin((v-.56)*10)
    hot=u<.56 or u>.56+pi/10
    label(im,278,468,'加热中' if hot else '暂停加热',29,gold if hot else mint,True)
    for i in (-1,0,1):
        x=278+i*52
        d.line([(x+5*sin(z*.2-u*26),419-z) for z in range(23)],gold if hot else grid,4)
    x0=580;y0=485
    for y in range(240,480,60):d.line((x0,y,1150,y),grid,2)
    d.line([(x0,218),(x0,y0),(1150,y0)],dim,3)
    label(im,577,193,'温度',22,dim)
    label(im,1119,508,'时间',22,dim)
    target=y0-240*.8
    for x in range(x0,1145,20):d.line((x,target,x+10,target),mint,3)
    label(im,1070,target-41,'目标温度',24,mint)
    pts=[(x0+j,y0-240*temp(j/555)) for j in range(int(u*555)+1)]
    if len(pts)>1:d.line(pts,gold,5)
    dot(d,*pts[-1],9,ink)
    label(im,640,559,'简化温控示意    /    低于目标时加热，达到目标后暂停',23,dim)

def phone_view(im,scene,u):
    d=ImageDraw.Draw(im)
    x,y=356,355
    box(d,x,y,185,336,panel,dim,31)
    box(d,x,y-145,56,7,dim,None,3)
    box(d,x,y+146,58,5,dim,None,3)
    for j in range(3):
        for k in range(3):box(d,x+(j-1)*47,y-98+k*43,34,34,[blue,mint,gold][(j+k)%3],None,8)
    box(d,x,y+67,108,76,'#204e54',mint,8)
    for i in (-1,0,1):dot(d,x+i*22,y+67,5,ink)
    label(im,x,556,'整部手机',26,ink,True)
    z=ease((u-.12)*2)
    for start,stop in [(y+29,224),(y+105,488)]:
        d.line((x+54,start,x+54+z*356,start+z*(stop-start)),mint,2)
    if u>.44:
        box(d,905,356,290,264,panel,mint)
        icon(im,'chip',905,333,u,mint)
        label(im,905,454,'控制核心示意',25,mint,True)
    if u>.62:label(im,905,550,'教材中的一种观点，分类仍有争议',22,gold)

def diagram(im,scene,u):
    """节点数量决定排布，句内进度决定高亮顺序。"""
    d=ImageDraw.Draw(im)
    nodes=scene['items'];n=len(nodes)
    k=scene['kind']
    palette=[mint,gold,blue,'#D0A7FF','#FC93A3']
    def node(x,y,w,s,j,active,tag):
        color=palette[j%5]
        box(d,x,y,w,112,'#173D52' if active else panel,color if active else grid,16)
        label(im,x,y-25,tag,19,color,True,maxw=w-20)
        label(im,x,y+18,s,31,ink,True,maxw=w-24)
    if k=='bits':
        seq=nodes[0];n=len(seq)
        w=1000/n;start=151;end=start+clamp(u*1.2)*1000
        box(d,640,369,1150,364,panel)
        for v,y in enumerate((454,321)):
            label(im,107,y,str(v),26,dim)
            d.line((start,y,start+1000,y),grid,2)
        pts=[]
        for i,v in enumerate(seq):
            x=start+i*w;y=454-int(v)*133
            d.line((x,289,x,486),grid,2)
            if x<=end:
                if pts:pts.append((x,y))
                pts.extend([(x,y),(min(x+w,end),y)])
                box(d,x+w/2,242,min(w-8,72),51,mint if min(n-1,int(u*1.2*n))==i else bg,None,10)
                label(im,x+w/2,242,v,28,bg if min(n-1,int(u*1.2*n))==i else ink,True)
        if len(pts)>1:d.line(pts,mint,6)
        d.line((end,280,end,488),gold,3)
        label(im,640,521,'逻辑电平示意   /   从左到右逐位显示',21,dim)
    elif k=='cycle':
        coords=[(640+378*cos(-pi/2+2*pi*i/n),375+137*sin(-pi/2+2*pi*i/n)) for i in range(n)]
        for i,(x,y) in enumerate(coords):
            a,b=coords[(i+1)%n]
            d.line((x,y,a,b),grid,6)
        z=u*n;j=int(z)%n
        x,y=coords[j];a,b=coords[(j+1)%n]
        f=z-int(z);q=x+(a-x)*f;r=y+(b-y)*f
        d.line((x,y,q,r),mint,5);dot(d,q,r,9,gold)
        for i,(x,y) in enumerate(coords):node(x,y,258,nodes[i],i,i==j,f'{i+1:02}')
        if n>2:label(im,640,364,'循环',24,dim)
    elif k=='tree':
        count=n-1;w=1150/count
        node(640,244,410,nodes[0],0,True,'主题')
        d.line((640,301,640,353),mint,4)
        for i,name in enumerate(nodes[1:]):
            x=640+w*(i-(count-1)/2)
            v=(u-.11)*count/.76-i
            if v<0:continue
            xx=640+(x-640)*ease(v*2)
            d.line([(640,353),(xx,353)],dim,3)
            if v>.25:
                d.line((x,353,x,414),dim,3);dot(d,x,353,6,palette[(i+1)%5])
                node(x,470,w-22,name,i+1,v<1 or i==count-1,f'{i+1:02}')
    elif k=='versus':
        for j,x in enumerate([348,932]):
            v=u-j*.4
            if v<0:continue
            color=palette[j]
            box(d,x,362+int(15*(1-ease(v*7))),488,278,panel,color)
            label(im,x,298,nodes[2*j],40,color,True,maxw=425)
            length=191*ease(v*5)
            d.line((x-length,358,x+length,358),color,3)
            if v>.16:label(im,x,422,nodes[2*j+1],33,ink,True,maxw=425)
        label(im,640,357,'VS',35,dim,True)
    elif k=='flow':
        w=1170/n
        for i,name in enumerate(nodes):
            x=640+w*(i-(n-1)/2)
            v=u*n/.82-i
            if v<0:continue
            if i:arrow(d,x-w/2-28,x-w/2+28,363,v)
            node(x,363+int(25*(1-ease(v*2))),w-67,name,i,v<1 or i==n-1,f'步骤  {i+1:02}')
        label(im,640,522,'按步骤推进',22,dim)
