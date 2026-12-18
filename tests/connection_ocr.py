"""回归：模拟账户验证，使用真实 Tk 窗口和 OCR，不向外部发送资料。"""
import sys,threading,gc,weakref,tkinter as tk, tempfile
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import main
from src.script_gen import connect,cloud
from fastapi.testclient import TestClient
real_tk=tk.Tk
roots=[]

def hidden():
    root=real_tk()
    root.withdraw()
    roots.append(weakref.ref(root))
    def click():
        for widget in root.winfo_children():
            if isinstance(widget,tk.Entry):widget.insert(0,'test-only')
            if isinstance(widget,tk.Button):widget.invoke()
    root.after(30,click)
    root.after(5000,root.destroy)
    return root

def run():
    with patch.object(tk,'Tk',new=hidden),patch('tkinter.messagebox.showinfo',new=lambda *a,**kw:None),patch.object(connect,'check',new=lambda _: (True,'ok')):
        assert connect.configure()
    assert roots[0]() is None,'Tk root still alive'
    th=threading.Thread(target=gc.collect)
    th.start()
    th.join()
    print('PASS main-thread Tk cleanup + background garbage collection')
    files=[main.png(Path(p),1) for p in sys.argv[1:]] or [main.png(main.ROOT/'samples/gpio.pdf',n) for n in (1,2)]
    (main.ROOT/'output').mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=main.ROOT/'output') as temp:
        main.DATA=Path(temp)
        with TestClient(main.app,headers={'x-local-book':'1'}) as c:
            assert c.get('/config').json()['cloud']
            for i,data in enumerate(files):
                r=c.post('/books',files={'file':('page.png',data,'image/png')})
                r.raise_for_status()
                d=r.json()
                item=d['pages'][0]
                assert item['method']=='ocr' and item['text'],item['warning']
                assert c.get('/books/'+d['id']+'/1.png').status_code==200
                assert c.get('/config').json()['cloud']
                print('PASS upload',i+1,'blocks',len(item['blocks']),'characters',len(item['text']),'server connected')
    cloud.session_key=''
if __name__=='__main__':run()
