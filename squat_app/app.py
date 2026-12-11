"""Tkinter main-thread UI; worker emits immutable results through two queues."""
import hashlib
import logging
from pathlib import Path
import queue
import threading
import time
import tkinter as tk
from tkinter import ttk,filedialog,messagebox
from PIL import ImageTk
from .config import ROOT
from .counter import STATE_NAMES,RESULT_NAMES
from .pipeline import analyze
from .render import preview
from .storage import Storage,SessionController

class App:
    def __init__(self,root,config,args):
        self.root=root;self.config=config;self.args=args
        self.storage=Storage(args.database or ROOT/'data'/'training.sqlite3')
        self.controller=None;self.worker=None;self.latest=queue.Queue(maxsize=1);self.events=queue.Queue()
        self.stop=threading.Event();self.pause=threading.Event();self.closing=False;self.finished=False
        self.last=None;self.photo=None;self.rendered=0;self.latencies=[];self.record_writer=None
        root.title('深蹲计数与动作反馈系统');root.geometry('1180x800');root.minsize(1050,730)
        root.configure(bg='#0d1726');root.protocol('WM_DELETE_WINDOW',self.close)
        style=ttk.Style();style.theme_use('clam')
        style.configure('.',font=('Microsoft YaHei UI',10))
        style.configure('TFrame',background='#0d1726');style.configure('TLabel',background='#0d1726',foreground='#d9e6f4')
        style.configure('Header.TLabel',font=('Microsoft YaHei UI',23,'bold'),foreground='#f3f7fc')
        style.configure('Sub.TLabel',foreground='#9db0c5')
        style.configure('TButton',padding=(13,10),background='#26394e',foreground='white',borderwidth=0)
        style.map('TButton',background=[('active','#34546e'),('disabled','#182536')],foreground=[('disabled','#65758a')])
        style.configure('Accent.TButton',background='#177e74');style.map('Accent.TButton',background=[('active','#22a28e')])
        style.configure('TNotebook',background='#0d1726',borderwidth=0)
        style.configure('TNotebook.Tab',padding=(24,10),background='#19283b',foreground='#e5edf6')
        style.map('TNotebook.Tab',background=[('selected','#2c465f')])
        style.configure('Treeview',background='#17263a',fieldbackground='#17263a',foreground='#edf3fa',rowheight=34)
        style.configure('Treeview.Heading',background='#294058',foreground='white',padding=7)
        main=ttk.Frame(root,padding=22);main.pack(fill='both',expand=True)
        ttk.Label(main,text='深蹲计数与动作反馈',style='Header.TLabel').pack(anchor='w')
        ttk.Label(main,text='单人侧身训练  ·  本地记录  ·  清楚了解每次计数原因',style='Sub.TLabel').pack(anchor='w',pady=(5,15))
        self.tabs=ttk.Notebook(main);self.tabs.pack(fill='both',expand=True)
        training=ttk.Frame(self.tabs,padding=(0,14));history=ttk.Frame(self.tabs,padding=(0,14))
        self.tabs.add(training,text='训练');self.tabs.add(history,text='历史记录')
        controls=ttk.Frame(training);controls.pack(fill='x',pady=(0,12))
        self.kind=tk.StringVar(value={'camera':'摄像头','video':'视频文件','demo':'算法演示'}[args.source])
        self.source_choice=ttk.Combobox(controls,textvariable=self.kind,values=['摄像头','视频文件','算法演示'],state='readonly',width=12)
        self.source_choice.pack(side='left')
        self.path=tk.StringVar(value=str(args.input or ''))
        self.path_entry=ttk.Entry(controls,textvariable=self.path,width=44);self.path_entry.pack(side='left',padx=8,fill='x',expand=True)
        self.browse=ttk.Button(controls,text='选择视频',command=self.choose);self.browse.pack(side='left',padx=(0,12))
        ttk.Label(controls,text='设备').pack(side='left');self.camera=tk.StringVar(value=str(args.camera))
        self.camera_box=ttk.Spinbox(controls,from_=0,to=9,textvariable=self.camera,width=3);self.camera_box.pack(side='left',padx=5)
        ttk.Label(controls,text='目标').pack(side='left');self.target=tk.StringVar(value=str(args.target))
        self.target_box=ttk.Spinbox(controls,from_=1,to=999,textvariable=self.target,width=4);self.target_box.pack(side='left',padx=(5,0))
        body=ttk.Frame(training);body.pack(fill='both',expand=True)
        self.canvas=tk.Canvas(body,bg='#101f30',highlightthickness=0);self.canvas.pack(side='left',fill='both',expand=True)
        side=ttk.Frame(body,padding=(20,8,0,0),width=215);side.pack(side='right',fill='y');side.pack_propagate(False)
        self.metrics={}
        for name,default in [('有效次数','0'),('完整往返','0'),('中断次数','0'),('当前状态','未开始'),('膝角','等待检测'),('训练时长','00:00')]:
            ttk.Label(side,text=name,style='Sub.TLabel').pack(anchor='w',pady=(7,2))
            v=tk.StringVar(value=default);self.metrics[name]=v
            ttk.Label(side,textvariable=v,font=('Microsoft YaHei UI',22 if name=='有效次数' else 15,'bold')).pack(anchor='w',pady=(0,4))
        self.hint=tk.StringVar(value='请侧身站立，保持肩、髋、膝、踝可见。点击开始后进行就绪检查。')
        ttk.Label(training,textvariable=self.hint,wraplength=1080,foreground='#6ce3ca',font=('Microsoft YaHei UI',11)).pack(anchor='w',pady=(12,8))
        bar=ttk.Frame(training);bar.pack(fill='x')
        self.start_button=ttk.Button(bar,text='开始训练',style='Accent.TButton',command=self.start);self.start_button.pack(side='left',padx=(0,8))
        self.pause_button=ttk.Button(bar,text='暂停',state='disabled',command=self.toggle_pause);self.pause_button.pack(side='left',padx=8)
        self.end_button=ttk.Button(bar,text='结束并保存',state='disabled',command=self.end);self.end_button.pack(side='left',padx=8)
        self.retry_button=ttk.Button(bar,text='重试保存',command=self.retry_save);self.retry_button.pack(side='right')
        self.save_status=tk.StringVar(value='训练结果仅保存在本机。默认不保存摄像头画面。')
        ttk.Label(main,textvariable=self.save_status,style='Sub.TLabel').pack(side='bottom',fill='x',before=self.tabs,pady=(7,0))
        cols=('time','source','total','qualified','interrupted','status')
        self.tree=ttk.Treeview(history,columns=cols,show='headings',height=6,selectmode='browse')
        for name,title,width in zip(cols,['训练开始时间','输入类型','完整往返','有效次数','中断','状态'],[290,140,120,120,95,140]):
            self.tree.heading(name,text=title);self.tree.column(name,width=width,anchor='w' if name=='time' else 'center')
        self.tree.pack(fill='x');self.tree.bind('<<TreeviewSelect>>',lambda e:self.show_details())
        self.details=ttk.Treeview(history,columns=('n','angle','duration','result','warning'),show='headings',height=7)
        for key,title,width in zip(self.details['columns'],['序号','最小膝角','时长秒','结果','附加提示'],[60,110,100,300,430]):
            self.details.heading(key,text=title);self.details.column(key,width=width)
        self.details.pack(fill='both',expand=True,pady=12)
        hb=ttk.Frame(history);hb.pack(side='bottom',fill='x',before=self.tree);ttk.Button(hb,text='刷新记录',command=self.refresh_history).pack(side='left')
        ttk.Button(hb,text='导出选中记录 CSV',command=self.export).pack(side='left',padx=12)
        ttk.Label(hb,text='算法演示使用合成画面，不能用于判断视觉识别效果。',style='Sub.TLabel').pack(side='left',padx=12)
        self.canvas.bind('<Configure>',lambda e:self.draw_idle())
        root.after(80,self.draw_idle);root.after(35,self.poll);self.refresh_history()

    def draw_idle(self):
        if self.last:return
        self.canvas.delete('all');w=self.canvas.winfo_width();h=self.canvas.winfo_height()
        self.canvas.create_text(w/2,h/2-40,text='准备开始一组训练',fill='#e7f0fa',font=('Microsoft YaHei UI',21,'bold'))
        self.canvas.create_text(w/2,h/2+18,text='摄像头实时识别，或选择视频进行回放\n侧身站立，全身入镜，保持固定机位',fill='#9fb5cd',font=('Microsoft YaHei UI',13),justify='center')

    def choose(self):
        path=filedialog.askopenfilename(title='选择运动视频',filetypes=[('视频','*.mp4 *.webm *.avi *.mov *.mkv'),('全部文件','*.*')])
        if path:self.path.set(path);self.kind.set('视频文件')

    def start(self):
        if self.worker and self.worker.is_alive():return
        if self.controller and self.controller.pending:
            messagebox.showwarning('请先保存','上一会话仍有未保存结果，请先重试保存。');return
        try:
            target=int(self.target.get());cam=int(self.camera.get())
            if not 1<=target<=999 or not 0<=cam<=9:raise ValueError()
        except ValueError:
            messagebox.showerror('输入有误','目标须为1到999的整数，设备编号须为0到9。');return
        kind={'摄像头':'camera','视频文件':'video','算法演示':'demo'}[self.kind.get()]
        if kind=='video' and not Path(self.path.get()).is_file():
            messagebox.showerror('请选择视频','请先选择存在的视频文件。');return
        model=Path(self.args.model or ROOT/'models'/'pose_landmarker_lite.task')
        model_hash=hashlib.sha256(model.read_bytes()).hexdigest() if kind!='demo' and model.exists() else 'synthetic-no-model' if kind=='demo' else ''
        self.controller=SessionController(self.storage,self.config,kind,target,model_hash)
        try:self.controller.flush()
        except Exception as exc:self.save_status.set(f'无法创建训练记录：{exc}');self.retry_save();return
        self.stop.clear();self.pause.clear();self.finished=False;self.last=None;self.rendered=0;self.latencies=[]
        for name in ('有效次数','完整往返','中断次数'):self.metrics[name].set('0')
        self.metrics['当前状态'].set('准备中');self.hint.set('正在加载输入源和模型，请稍候……')
        self.set_running(True)
        video_path=self.path.get()
        def work():
            for packet in analyze(kind,self.config,path=video_path,camera=cam,model=model,
                                  stop=self.stop,pause=self.pause,realtime=True,on_event=self.events.put):
                packet['queued_at']=time.perf_counter()
                try:self.latest.get_nowait()
                except queue.Empty:pass
                self.latest.put(packet)
        self.worker=threading.Thread(target=work,daemon=True,name='pose-worker');self.worker.start()

    def set_running(self,value):
        self.start_button.config(state='disabled' if value else 'normal',text='开始训练' if not self.finished else '新训练')
        self.pause_button.config(state='normal' if value else 'disabled',text='暂停')
        self.end_button.config(state='normal' if value else 'disabled')
        for widget in (self.path_entry,self.browse,self.camera_box,self.target_box):widget.config(state='disabled' if value else 'normal')
        self.source_choice.config(state='disabled' if value else 'readonly')

    def toggle_pause(self):
        if self.pause.is_set():self.pause.clear();self.pause_button.config(text='暂停');self.hint.set('继续训练前请重新站稳')
        else:self.pause.set();self.pause_button.config(text='继续');self.hint.set('已暂停，当前未完成动作将中断');self.metrics['当前状态'].set('已暂停')

    def end(self):self.stop.set();self.hint.set('正在释放设备并保存……');self.end_button.config(state='disabled')

    def poll(self):
        try:
            while True:
                ev=self.events.get_nowait()
                if ev['kind']=='model':continue
                if ev['kind']=='error':self.hint.set(ev['message']);self.save_status.set('输入发生错误，已完成的动作将保留。')
                else:
                    try:self.controller.accept(ev)
                    except Exception as exc:
                        logging.exception('Save failed');self.pause.set();self.save_status.set(f'保存失败，请重试保存或选择恢复目录：{exc}')
                    if ev['kind']=='finished':
                        self.finished=True;self.set_running(False)
                        self.metrics['当前状态'].set('已结束' if not ev['error'] else '输入错误')
                        if not self.controller.pending:
                            self.save_status.set(f'已保存会话 {self.controller.id[:8]}，可在历史记录中查看。')
                        if not ev['error']:self.hint.set('训练已结束，结果已保存。可查看历史或开始新训练。')
                        self.refresh_history()
        except queue.Empty:pass
        try:
            packet=self.latest.get_nowait();self.last=packet
            self.latencies.append((time.perf_counter()-packet['queued_at'])*1000)
            self.controller.active_ms=packet['active_ms']
            image=preview(packet,(max(300,self.canvas.winfo_width()),max(240,self.canvas.winfo_height())))
            self.photo=ImageTk.PhotoImage(image)
            self.canvas.delete('all');self.canvas.create_image(self.canvas.winfo_width()/2,self.canvas.winfo_height()/2,image=self.photo)
            self.rendered+=1
            for name,key in [('有效次数','qualified'),('完整往返','total'),('中断次数','interrupted')]:self.metrics[name].set(str(packet[key]))
            if not self.finished and not self.pause.is_set():
                self.metrics['当前状态'].set(STATE_NAMES[packet['state']]);self.hint.set(packet['hint'])
                if packet['qualified']>=int(self.target.get()):self.hint.set('目标已完成，可继续训练或结束保存')
            self.metrics['膝角'].set(f"{packet['knee']:.1f}°" if packet['knee'] is not None else '等待检测')
            seconds=int(packet['active_ms']/1000);self.metrics['训练时长'].set(f'{seconds//60:02}:{seconds%60:02}')
        except queue.Empty:pass
        if self.closing and (not self.worker or not self.worker.is_alive()):
            if self.controller and self.controller.pending:
                self.closing=False
                if not messagebox.askyesno('还有未保存数据','保存尚未成功，仍要退出吗？取消后可重试或保存恢复文件。'):return self.root.after(35,self.poll)
            self.storage.close();self.root.destroy();return
        self.root.after(35,self.poll)

    def retry_save(self):
        if not self.controller:return
        try:self.controller.flush();self.save_status.set('保存成功');self.refresh_history()
        except Exception:
            folder=filedialog.askdirectory(title='选择可写的恢复目录')
            if not folder:return
            try:
                recovered=Storage(Path(folder)/'recovered.sqlite3')
                self.controller.storage=recovered;self.controller.flush()
                self.storage.close();self.storage=recovered
                self.save_status.set(f'恢复记录已保存到 {folder}');self.refresh_history()
            except Exception as exc:
                messagebox.showerror('恢复失败',str(exc))

    def refresh_history(self):
        self.tree.delete(*self.tree.get_children())
        for s in self.storage.sessions():
            source={'demo':'算法演示','video':'视频回放','camera':'摄像头'}.get(s['source_type'],s['source_type'])
            status={'running':'运行中','completed':'已结束','aborted':'异常结束'}.get(s['status'],s['status'])
            self.tree.insert('', 'end', iid=s['id'],values=(s['started_at'],source,s['total'],s['qualified'],s['interrupted'],status))

    def show_details(self):
        self.details.delete(*self.details.get_children())
        selected=self.tree.selection()
        if not selected:return
        for r in self.storage.details(selected[0]):
            self.details.insert('','end',values=(r['rep_index'],r['min_knee_angle'],f"{r['duration_ms']/1000:.2f}",RESULT_NAMES[r['result']],'；'.join(r['warning_tags'])))

    def export(self):
        selected=self.tree.selection()
        if not selected:messagebox.showinfo('请选择记录','请先选择一条历史记录。');return
        path=filedialog.asksaveasfilename(title='导出训练明细',initialfile=f'training_{selected[0][:8]}.csv',defaultextension='.csv',filetypes=[('CSV','*.csv')])
        if path:
            try:self.storage.export_csv(selected[0],path);self.save_status.set(f'导出成功：{path}')
            except Exception as exc:messagebox.showerror('导出失败',f'原始记录仍保留，请更换目录重试。\n{exc}')

    def close(self):
        self.closing=True;self.stop.set();self.pause.clear();self.hint.set('正在结束会话并释放设备……')
