"""不联网的教学规则。只在命中教材证据时选择对应知识点。"""
import re
from src.ingest.proofread import proofread

def local(text):
    t=re.sub(r'\s+','',text)
    def lesson(topic,keys,*sentences):
        return dict(mode='离线讲解',topic=topic,evidence=[k for k in keys if k in t],
                    script='\n'.join(x for x in sentences if x))
    if '嵌入式系统' in t and ('定义' in t or '专用计算机' in t) and any(x in t for x in ('特定功能','专用','控制')):
        examples=[
            ('微波炉','按下微波炉的加热键，谁负责在时间到了以后停止加热？',
             '按键把时间设置送给控制器，程序根据设置计时，到点就发出停止加热的指令。'),
            ('数字手表','数字手表为什么能在你设定的时刻提醒你？',
             '控制器不断比较当前时间和闹钟设置，二者相符时就触发提醒。'),
            ('数码相机','按下数码相机的快门后，谁来协调拍摄和保存？',
             '相机里的控制器接收按键输入，再按照程序安排图像采集和保存。')]
        ex,q,action=next((v for v in examples if v[0] in t),
            ('洗衣机','举个例子，洗衣机怎样知道什么时候该停止进水？','控制器读取水位信号，程序判断达到目标水位后，就会让进水阀关闭。'))
        return lesson('嵌入式系统的定义',[ex,'特定功能','通用计算机','控制','功耗'],
            q,action,'这里，硬件负责接收信号和执行动作，软件负责决定何时采取行动。',
            '把这样的计算能力放进设备，围绕特定任务来设计，就是理解嵌入式系统的关键。',
            '相比之下，个人电脑可以安装不同软件，今天写文档，明天剪视频。' if '通用计算机' in t else '',
            '如果设备靠电池供电，设计时还得考虑完成任务要消耗多少电。' if '功耗' in t else '',
            f'回到{ex}，我们说的嵌入式系统具体指什么？',
            '更准确地说，是里面完成这项控制任务的软硬件组合。')
    if '时钟' in t and '分频' in t and ('模块' in t or '时钟树' in t):
        return lesson('时钟与分频',['时钟树','模块','倍频','分频','振荡器'],
            '同一块芯片里的模块，为什么不全用同一个节拍？',
            '时钟给电路提供节拍，各个模块需要的节拍快慢可能不同。',
            '读时钟树时，可以先找到信号源，再沿一条支路看它经过了哪些环节。',
            '举个例子，假设输入时钟每秒有八百万个周期，经过二分频，每秒就只剩四百万个周期。',
            '倍频则能把频率提高。' if '倍频' in t else '',
            '如果把二分频改成四分频，输出会怎样？',
            '输入不变，每四个周期产生一个输出周期，所以输出频率降到两兆赫。')
    if '按键' in t and ('消抖' in t or '抖动' in t):
        return lesson('按住与抖动',['按键','采样','低电平','消抖','抖动'],
            '只按了一次按键，计数器为什么可能跳好几次？',
            '假设按下时读到零。手指一直按住，程序就可能连续读到三个零。',
            '三个零只能说明三次采样都处于按下状态，不能说明手指按了三次。',
            '比较前后读数，可以找到从松开到按下的变化。',
            '但机械触点刚接触时也会反复通断，所以还要等信号稳定，再确认这次变化。')
    if '上拉' in t and '按键' in t and '接地' in t or ('内部上拉' in t and '按键' in t and '地之间' in t):
        return lesson('上拉按键',['上拉','按键','接地','低电平'],
            '按下按键表示操作发生了，为什么引脚读数反倒变成零？',
            '先看松开时的电路。通往地的开关断开，上拉电阻把输入电压拉高。',
            '按下以后，开关闭合，输入引脚接地，读数就变成零。',
            '程序要判断按键有没有按下，可以检查读数是否等于低电平。',
            '要是把条件写反了，会发生什么？松开按键反而会被当成按下。')
    # 未覆盖的概念只生成有明确出处的阅读引导，不假装有模型推理。
    match=re.search(r'([\u4e00-\u9fffA-Za-z0-9]{2,15})(?:是指|指的是|称为)([^，。；！？]{6,36})[，。；！？]',t)
    if match:
        subject,definition=match.groups()
        return dict(mode='阅读引导',topic=subject,evidence=[subject,definition],
            script=f'这段教材要回答的问题是，什么叫{subject}？\n先抓住定义中的关键部分，{definition}。\n试着用自己的话说明这个特征，再想一个满足它的例子。')
    return dict(mode='待编写',topic='',evidence=[],script='')

def prepare(page):
    raw=page.get('raw_text',page['text'])
    clean,changes=proofread(raw) if page.get('method')=='ocr' else (raw,[])
    page.update(raw_text=raw,text=clean,corrections=changes)
    page.update(local(clean))
    return page
