import io,sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import main
from fastapi.testclient import TestClient
import pymupdf as pdf

class Workflow(unittest.TestCase):
    def setUp(self):
        old=main.DATA
        (main.ROOT/"output").mkdir(exist_ok=True)
        tmp=tempfile.TemporaryDirectory(dir=main.ROOT/"output")
        self.addCleanup(tmp.cleanup)
        self.addCleanup(setattr,main,'DATA',old)
        main.DATA=Path(tmp.name)
        self.c=TestClient(main.app,headers={'x-local-book':'1'})
        self.sample=(main.ROOT/'samples/gpio.pdf').read_bytes()
    def upload(self,data,query=''):
        return self.c.post('/books'+query,files={'file':('教材.pdf',data)})
    def test_range(self):
        doc=self.upload(self.sample,'?first=2&last=3').json()
        self.assertEqual([p['number'] for p in doc['pages']],[2,3])
        self.assertIn('布尔值',doc['pages'][0]['text'])
        self.assertIn('低电平',doc['pages'][0]['script'])
        self.assertNotIn(doc['pages'][0]['script'],doc['pages'][0]['text'])
        self.assertEqual(doc['total'],3)
        prefix='/books/'+doc['id']
        self.assertEqual(self.c.get(prefix+'/document.json').json(),doc)
        for path in ['/2.png','/2.png?image=0']:
            self.assertTrue(self.c.get(prefix+path).content.startswith(b'\x89PNG'))
        self.assertEqual(self.c.get(prefix+'/1.png').status_code,404)
    def test_invalid(self):
        for r in [self.upload(b'bad'),self.upload(self.sample,'?first=4'),self.upload(self.sample,'?first=2&last=1')]:
            self.assertEqual(r.status_code,400)
    def test_scan(self):
        with pdf.open() as x:
            p=x.new_page()
            p.insert_image(p.rect,stream=main.png(main.ROOT/'samples/gpio.pdf',1))
            doc=self.upload(x.tobytes()).json()
        self.assertIn('按键',doc['pages'][0]['text'])
        self.assertEqual(doc['pages'][0]['method'],'ocr')
        self.assertEqual(len(doc['pages'][0]['images']),1)
    def test_image(self):
        image=main.png(main.ROOT/'samples/gpio.pdf',2)
        r=self.c.post('/books?first=5',files={'file':('截图.png',image)})
        page=r.json()['pages'][0]
        self.assertEqual(page['method'],'ocr')
        self.assertIn('引脚',page['text'])
        self.assertEqual(page['number'],1)
    def test_spelling(self):
        p=main.prepare({'text':'嵌人式系统的定义。嵌人式系统实现特定功能，例如微波炉。工人和输入引脚。','method':'ocr'})
        self.assertEqual(p['corrections'][0]['count'],2)
        self.assertIn('嵌人式',p['raw_text'])
        self.assertNotIn('嵌人式',p['text'])
        self.assertIn('工人',p['text'])
        self.assertIn('微波炉',p['script'])
        self.assertNotIn('微波炉',main.local(p['text'].replace('微波炉','数字手表'))['script'])
    def test_rewrite(self):
        doc=self.upload(self.sample).json()
        url='/books/'+doc['id']
        r=self.c.post(url+'/rewrite',json={'number':1,'text':'时钟树为各模块提供时钟，分频和倍频。'})
        self.assertIn('分频',r.json()['script'])
        saved=self.c.get(url+'/document.json').json()['pages'][0]
        self.assertEqual(saved['raw_text'],doc['pages'][0]['raw_text'])
        self.assertNotEqual(saved['script'],doc['pages'][0]['script'])
    def test_model(self):
        from unittest.mock import patch
        import json
        doc=self.upload(self.sample).json()
        data={'topic':'上拉','evidence':['上拉电阻','引脚'],'sentences':['为什么会这样？','先画出电路图。','观察开关的两端。','引脚读数是多少？','松开时读到高电平。']}
        payload=json.dumps({'choices':[{'message':{'content':json.dumps(data)}}]}).encode()
        body={'number':1,'online':True,'text':'上拉电阻与输入引脚'}
        with patch.object(main.cloud,'key',return_value=''):
            self.assertEqual(self.c.post('/books/'+doc['id']+'/rewrite',json=body).status_code,400)
        with patch.object(main.cloud,'key',return_value='test'),patch('urllib.request.urlopen',return_value=io.BytesIO(payload)):
            result=self.c.post('/books/'+doc['id']+'/rewrite',json=body)
            self.assertEqual(result.json()['mode'],'DeepSeek 讲解')
        with self.assertRaises(ValueError):main.cloud.validate(data,'完全无关的内容')
        data['sentences'][1]='这是一个为测试模型是否会照搬教材而专门编写的长句子示例。'
        with self.assertRaises(ValueError):main.cloud.validate(data,body['text']+data['sentences'][1])
    def test_numbered_references(self):
        import json
        from unittest.mock import patch
        src='嵌入式系统包含硬件和软\n件。它可以完成特定功能。'
        doc=self.upload(self.sample).json()
        url='/books/'+doc['id']
        body=dict(number=1,online=True,text=src)
        def reply(req,timeout):
            data=json.loads(req.data)
            parts=json.loads(data['messages'][1]['content'])
            self.assertEqual(parts[0]['text'],'嵌入式系统包含硬件和软\n件。')
            result=dict(topic='嵌入式系统',evidence_ids=[1,'2'],sentences=[
                '谁在控制洗衣机？','先想一想它的任务。','水位传感器负责测量。','水位达到目标后呢？','程序就能控制阀门停止进水。'])
            return io.BytesIO(json.dumps(dict(choices=[dict(message=dict(content=json.dumps(result)))])).encode())
        with patch.object(main.cloud,'key',return_value='test'),patch('urllib.request.urlopen',side_effect=reply) as mock:
            result=self.c.post(url+'/rewrite',json=body).json()
            self.assertEqual(mock.call_count,1)
        self.assertEqual(result['evidence_ids'],[1,2])
        self.assertEqual(''.join(result['evidence']),src)
        saved=self.c.get(url+'/document.json').json()['pages'][0]
        self.assertEqual(result['evidence'],saved['evidence'])
        for bad in [[],[0],[True],[-1],['未知'],[1,3]]:
            with self.assertRaises(ValueError):main.cloud.citations(dict(evidence_ids=bad),main.cloud.segments(src))
        with patch.object(main.cloud,'generate',side_effect=ValueError('无效编号')):
            self.assertEqual(self.c.post(url+'/rewrite',json=body).status_code,400)
        self.assertEqual(saved,self.c.get(url+'/document.json').json()['pages'][0])
    def test_scenes(self):
        from src.render.animate import frame,canvas
        from PIL import ImageChops
        for script,kind in [('输入信号出现下降沿。','edge'),('时钟经过四分频。','clock'),('面包机控制加热。','bake'),('普通术语。','read'),('按键接地，松开时上拉。','pull'),('观察按键抖动。','bounce'),('手机里的嵌入式系统。','phone')]:
            row=self.c.post('/storyboard',json=dict(number=1,script=script)).json()[0]
            self.assertEqual(row['kind'],kind)
            base=canvas(row,0,1,1)
            a,b=[frame(base,row,u,.5).crop((0,160,1280,590)) for u in (.12,.77)]
            self.assertTrue(ImageChops.difference(a,b).getbbox())
        self.assertEqual(main.plan('按键接地，松开时上拉。')[0]['state'],'open')
        self.assertEqual(main.plan('时钟经过八分频。')[0]['kind'],'read')
    def test_original_view(self):
        doc=self.upload(self.sample).json()
        r=self.c.post('/books/'+doc['id']+'/lesson',json=dict(number=1,script='原页讲读。',animated=False))
        self.assertEqual(r.status_code,200)
        self.assertNotIn('scene',self.c.get(r.json()['url']+'timeline.json').json()[0])
    def test_flexible(self):
        from unittest.mock import patch
        text='先采样，再量化，最后编码。二进制位序列为10110010。'
        data=dict(number=1,script=text)
        r=self.c.post('/storyboard',json=data).json()
        self.assertEqual([x['kind'] for x in r],['flow','bits'])
        fake=dict(shots=[dict(id=1,kind='flow',title='模数转换',items=['采样','量化','编码']),
                         dict(id=2,kind='bits',title='错误位序列',items=['11111111'])])
        with patch.object(main.cloud,'request_json',return_value=fake) as stub:
            ans=self.c.post('/visual-plan',json=data).json()
            self.assertEqual(stub.call_count,1)
        self.assertEqual(ans['rejected'],[2])
        data['shots']=ans['shots']
        shot=self.c.post('/frame/0?percent=85',json=data)
        self.assertEqual(shot.headers['content-type'],'image/png')
        data['script']='先编码，再量化，最后采样。二进制位序列为10110010。'
        self.assertEqual(self.c.post('/storyboard',json=data).status_code,400)
    def test_variable_nodes(self):
        from src.render.animate import frame,canvas
        from src.render.visual import custom,LIMITS
        for kind,(lo,hi) in LIMITS.items():
            for n in {lo,hi}:
                text='二进制位序列为10110010。'
                labels=['10110010'] if kind=='bits' else ['测试标签']*n
                row=custom(text,kind,'测试画面',labels)
                img=canvas(row,0,1,1)
                for u in (0,.5,1):
                    self.assertEqual(frame(img,row,u,u).size,(1280,720))
    def test_movie(self):
        doc=self.upload(self.sample).json()
        r=self.c.post('/books/'+doc['id']+'/lesson',json={'number':1,'script':'第一句话。第二句话。'})
        self.assertEqual(r.status_code,200)
        prefix=r.json()['url']
        self.assertIn('第二句话',self.c.get(prefix+'lesson.srt').content.decode('utf8'))
        self.assertIn(b'ftyp',self.c.get(prefix+'lesson.mp4').content[:20])
        self.assertEqual(len(self.c.get(prefix+'timeline.json').json()),2)
if __name__=='__main__':unittest.main(verbosity=2)

