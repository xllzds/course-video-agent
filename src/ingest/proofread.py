"""术语校对不覆盖 OCR 原始块。数字、引脚名和寄存器值由用户核对。"""
import re

TERMS={
    "嵌人式":"嵌入式","嵌人到":"嵌入到","置人应用对象":"置入应用对象",
    "输人引脚":"输入引脚","输人电压":"输入电压","输人端":"输入端",
    "输人信号":"输入信号","输人输出":"输入输出","输人模式":"输入模式",
    "编泽器":"编译器","时钟频卒":"时钟频率","寄存噐":"寄存器",
    "低电乎":"低电平","高电乎":"高电平","微处理噐":"微处理器"
}

def proofread(text):
    changes=[]
    for old,new in TERMS.items():
        count=text.count(old)
        if count:
            text=text.replace(old,new)
            changes.append(dict(old=old,new=new,count=count))
    lines=text.splitlines()
    # 仅当有阅读器页码时去掉手机状态栏和底部菜单。
    marker=next((i for i,t in enumerate(lines[:10]) if re.fullmatch(r'第\s*\d+\s*/\s*\d+\s*页',t.strip())),None)
    if marker is not None:
        lines=lines[marker+1:]
        while lines and lines[-1].strip() in {'三','目录','保存','收藏','分享'}:
            lines.pop()
    return '\n'.join(lines),changes
