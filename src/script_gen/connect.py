"""本次运行有效的 DeepSeek 配置。只向官方余额接口发起验证。"""
import json,urllib.request,urllib.error
from src.script_gen import cloud

class DirectOnly(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None

def check(token):
    if not token or not token.isascii() or not token.isprintable() or ' ' in token:
        return False,'请粘贴完整的 API Key，不要输入账号或密码。'
    req=urllib.request.Request('https://api.deepseek.com/user/balance',
        headers={'Authorization':'Bearer '+token})
    try:
        with urllib.request.build_opener(DirectOnly()).open(req,timeout=12) as res:
            data=json.load(res)
        if data.get('is_available') is True:
            return True,'连接成功，账户可用。请在新打开的网页里选择「校对原文 → AI 改写」。'
        if data.get('is_available') is False:
            return False,'密钥有效，但账户当前不可用。请在 DeepSeek 平台查看余额。仍可使用离线版。'
    except urllib.error.HTTPError as e:
        return False,('密钥未通过验证，请重新复制。' if e.code==401 else f'平台返回 {e.code}，请稍后再试。')
    except (OSError,ValueError,AttributeError):
        pass
    return False,'无法确认账户状态，请检查网络后重试。'

def configure():
    """Tk 必须在创建窗口的主线程上回收，不能等到 OCR 工作线程触发 GC。"""
    import gc
    import threading
    if threading.current_thread() is not threading.main_thread():
        raise RuntimeError("请在主线程打开连接窗口。")
    try:
        return _dialog()
    finally:
        # 此时 _dialog 已返回，Tk 回调引用环已不可达。
        gc.collect()

def _dialog():
    import tkinter as tk
    from tkinter import messagebox
    from threading import Thread
    from queue import Queue
    win=tk.Tk()
    win.title('课页 · 连接 DeepSeek')
    win.resizable(False,False)
    win.option_add('*Font',('Microsoft YaHei',11))
    def label(t):
        tk.Label(win,text=t,justify='left',anchor='w').pack(fill='x',padx=22,pady=6)
    label('粘贴 DeepSeek API Key（仅本次启动有效）')
    field=tk.Entry(win,width=48,show='*')
    field.pack(fill='x',padx=22,pady=6)
    label('仅向 DeepSeek 官方查询账户可用状态。\n此步不发送教材，也不生成讲稿。关闭服务后需重新输入。')
    q=Queue()
    def poll():
        if q.empty():
            win.after(120,poll)
            return
        ok,info,token=q.get()
        if ok:
            cloud.session_key=token
            messagebox.showinfo('连接成功',info,parent=win)
            win.destroy()
        else:
            messagebox.showwarning('连接提示',info,parent=win)
            button.config(state='normal')
            field.config(state='normal')
            field.focus_set()
    def start():
        if button['state']=='disabled':return
        token=field.get().strip()
        field.delete(0,'end')
        field.config(state='disabled')
        button.config(state='disabled')
        Thread(target=lambda:q.put((*check(token),token)),daemon=True).start()
        win.after(120,poll)
    button=tk.Button(win,text='验证并启动教材助手',command=start)
    button.pack(fill='x',padx=22,pady=14)
    win.bind('<Return>',lambda e:start())
    field.focus_set()
    try:
        win.mainloop()
    finally:
        try:
            if win.winfo_exists():
                win.destroy()
        except tk.TclError:
            pass
    return bool(cloud.session_key)
