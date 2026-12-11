"""Optional manual recorder for THIS application's window only.

No recording starts automatically. With the application focused, F8 starts or
stops a recording. Closing the window finalizes an active MP4 before exit.
"""
from datetime import datetime
from pathlib import Path
import sys
import time
import tkinter as tk
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from PIL import ImageGrab
import cv2
import numpy as np
from main import parser
from squat_app.app import App
from squat_app.config import ROOT,load_config

class WindowRecorder:
    def __init__(self,root,app):
        self.root=root;self.app=app;self.writer=None;self.path=None;self.size=None
        self.origin=0;self.frames=0;self.timer=None
        root.bind_all('<F8>',self.toggle)
        root.title('深蹲计数与动作反馈系统 按F8开始或停止录屏')
        root.protocol('WM_DELETE_WINDOW',self.close)
    def toggle(self,event=None):
        if self.writer:self.stop();return
        out=ROOT/'exports';out.mkdir(exist_ok=True)
        self.path=out/f'真人演示_{datetime.now():%Y%m%d_%H%M%S_%f}.mp4'
        im=ImageGrab.grab(window=self.root.winfo_id())
        self.size=(im.width//2*2,im.height//2*2)
        self.writer=cv2.VideoWriter(str(self.path),cv2.VideoWriter_fourcc(*'mp4v'),8,self.size)
        if not self.writer.isOpened():
            self.writer.release();self.writer=None
            from tkinter import messagebox
            messagebox.showerror('无法录屏','无法创建视频，请检查exports目录权限。');return
        self.frames=0;self.origin=time.perf_counter()
        self.root.title('正在录屏 按F8停止并保存')
        self.app.save_status.set('正在录制本窗口，按F8停止并保存。录屏不包含麦克风声音。')
        self.tick()
    def tick(self):
        self.timer=None
        if not self.writer:return
        try:
            im=ImageGrab.grab(window=self.root.winfo_id()).convert('RGB').resize(self.size)
            self.writer.write(cv2.cvtColor(np.asarray(im),cv2.COLOR_RGB2BGR));self.frames+=1
        except Exception as exc:
            self.stop();self.app.save_status.set(f'录屏已停止：{exc}');return
        wait=max(1,round((self.origin+self.frames/8-time.perf_counter())*1000))
        self.timer=self.root.after(wait,self.tick)
    def stop(self):
        if self.timer is not None:
            self.root.after_cancel(self.timer);self.timer=None
        if self.writer:self.writer.release();self.writer=None
        self.root.title('深蹲计数与动作反馈系统 按F8开始或停止录屏')
        if self.path:self.app.save_status.set(f'录屏已保存：{self.path}。本工具不录麦克风，可另配讲解。')
    def close(self):self.stop();self.app.close()

def main():
    args=parser().parse_args();args.target=3
    root=tk.Tk();rec=None
    try:
        app=App(root,load_config(),args);rec=WindowRecorder(root,app)
        root.mainloop()
    except Exception as exc:
        from tkinter import messagebox
        messagebox.showerror('录屏工具启动失败',f'{exc}\n若普通应用已经打开，请先关闭它，再运行真人录屏.cmd。')
        root.destroy()
    finally:
        if rec is not None and rec.writer:rec.writer.release()
if __name__=='__main__':main()
