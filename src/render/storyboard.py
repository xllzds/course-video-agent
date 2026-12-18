"""逐句选择教学图形。条件不足时只展示原句重点，不推断电路参数。"""
import re

def split(script):
    chunks=[part for s in re.findall(r'[^。！？；\n]+[。！？；]?',script)
            for j in range(0,len(s),52) if (part:=s[j:j+52].strip())]
    if not chunks or len(chunks)>16:raise ValueError("请使用 1 到 16 句讲稿。")
    return chunks

def select(text,context,idx):
    def hit(*words):return any(x in text for x in words)
    def scene(kind,title,*items):
        return dict(kind=kind,title=title,items=items)
    question=hit('？','?')
    if hit('手机','手持电话') and '嵌入式' in context:
        return scene('phone','一部手机，该怎样划分？' if question else '一种观点：区分产品与控制系统','整部手机','内部控制系统')
    if hit('面包机'):
        return scene('bake','以面包机的烘烤过程为例','设定温度','检测温度','控制加热')
    if hit('微波炉') and hit('手表'):
        return scene('devices','不同设备，完成不同任务','微波炉','数字手表')
    if hit('微波炉') or ('微波炉' in context and hit('加热','计时','到点')):
        return scene('heat','微波炉怎样控制加热时间？','设置时长','倒计时','停止加热')
    if hit('嵌入式') and hit('普通电脑','通用计算机','个人电脑'):
        return scene('compare','设计目标有何不同？','嵌入式系统','通用电脑')
    if hit('通用计算','电脑','个人计算机') and hit('软件','程序','文档','通用'):
        return scene('apps','同一平台，多种用途','写文档','编辑图片','播放视频')
    if hit('硬件') and hit('软件','软硬件'):
        return scene('parts','硬件与软件怎样配合？','硬件','软件','完成任务')
    if hit('信息处理','接收信号','发出指令','控制器','采集数据') and hit('控制','执行','指令','输出'):
        return scene('control','从输入到动作','接收信号','处理信息','执行动作')
    if hit('抖动','消抖','触点'):
        return scene('bounce','一次动作，可能出现多次跳变','触点抖动','稳定状态')
    if hit('下降沿','上升沿') and not ('下降沿' in text and '上升沿' in text):
        return scene('edge','观察电平变化','下降沿' if '下降沿' in text else '上升沿')
    if hit('按键','上拉','引脚','松开','接地') and '上拉' in context and '下拉' not in context and '悬空' not in context and ('接地' in context or '地之间' in context):
        state='both'
        if hit('松开','断开') and not hit('按下','闭合'):state='open'
        if hit('按下','闭合') and not hit('松开','断开'):state='closed'
        return dict(scene('pull','上拉输入 · 按键接地','松开','按下'),state=state)
    if hit('分频') and '时钟' in context and not re.search(r'[三五六七八九十零百千0-9]分频',text):
        return scene('clock','时钟分频示意','输入时钟','四分频' if hit('四分频') else '二分频')
    if hit('嵌入式') and hit('特定','任务','专用'):
        return scene('focus','围绕特定任务设计','设备','控制程序','指定任务')
    # 保留原始词序，避免把并列句错误绘制成因果箭头。
    parts=[s for s in re.split('[，。；！？：、,;!?]',text) if s.strip()]
    parts=[s[i:i+14] for s in parts for i in range(0,len(s),14)]
    return scene('read','想一想' if question else '重点解读',*parts)

def plan(script,overrides=None):
    from .visual import custom,infer
    chunks=split(script)
    if overrides is not None and len(overrides)!=len(chunks):
        raise ValueError("分镜数量与讲稿不一致，请重新规划。")
    rows=[]
    for i,text in enumerate(chunks):
        spec=overrides[i] if overrides else None
        if spec is not None:
            if spec.get('text')!=text:raise ValueError('讲稿已改变，请重新规划对应分镜。')
            rows.append(custom(text,spec.get('kind'),spec.get('title'),spec.get('items')))
            continue
        base=dict(text=text,**select(text,script,i))
        if base['kind']=='read':
            try:base=infer(text) or base
            except ValueError:pass
        rows.append(base)
    return rows
