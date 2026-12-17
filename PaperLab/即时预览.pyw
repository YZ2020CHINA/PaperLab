import json
import random
import sys
import tkinter as tk
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk

from live import Library, Studio, Preview, catalog, preset, presets, read_recipe, specs, validate_recipe
from glass import GlassButton, blend, palette, UI_SIZE


BG, PANEL, FIELD, LINE = '#191a19', '#242624', '#343634', '#494c46'
TEXT, MUTED, LIME = '#efefe8', '#b6bbb2', '#ecf976'
FONT = 'Microsoft YaHei UI'
TABS = ('印刷', '晕染', '做旧', '撕纸')
LANGUAGES = ('zh-CN','en','ja','zh-TW')
LANG_NAMES = ('简体中文','English','日本語','繁體中文')
translations = {key.strip():value for key,value in json.loads((Path(__file__).resolve().parent/'i18n.json').read_text(encoding='utf8')).items()}


def create_root():
    if sys.platform=='win32':
        import ctypes
        ctypes.windll.user32.SetProcessDPIAware()
    return tk.Tk()


def tr(text, language='zh-CN'):
    if language=='zh-CN':
        return text
    values=translations.get(text.strip())
    if not values:
        return text
    return values[LANGUAGES.index(language)-1]


def button(parent, text, command):
    return GlassButton(parent,parent.winfo_toplevel().translate(text),command)


def highlight(widget, active):
    widget.active = active
    widget.paint()


def combo(parent, options):
    control = ttk.Combobox(parent, state='readonly', values=options, width=10, cursor='hand2')
    control.bind('<MouseWheel>', lambda event: 'break')
    return control


class Slider(tk.Canvas):
    def __init__(self, parent, field, item):
        super().__init__(parent, width=80, height=24, bg=PANEL, highlightthickness=0, cursor='hand2')
        self.low, self.high, self.field = item['min'], item['max'], field
        self.value = int(field.get())
        self.stretch = 0
        self.frame = None
        self.bind('<Configure>', self.paint)
        self.bind('<Button-1>', self.move)
        self.bind('<B1-Motion>', self.move)
        self.bind('<ButtonRelease-1>',lambda event:self.release(0))

    def release(self,index):
        self.frame=None
        self.stretch=(2,-1,1,0)[index]
        self.paint()
        if index<3:
            self.frame=self.after(42,self.release,index+1)

    def move(self, event):
        if self.frame:
            self.after_cancel(self.frame)
            self.frame=None
        self.stretch=4
        fraction = min(1, max(0, (event.x-12) / max(1, self.winfo_width()-24)))
        self.field.set(round(self.low + fraction*(self.high-self.low)))
        self.paint()

    def paint(self, event=None):
        end = max(13, self.winfo_width()-12)
        middle = 12 + (end-12)*(self.value-self.low)/(self.high-self.low)
        self.delete('all')
        self.create_line(12,12,end,12,width=6,fill=LINE,capstyle='round')
        self.create_line(12,12,middle,12,width=6,fill=LIME,capstyle='round')
        size=7+self.stretch
        if self.stretch:
            glow=self.winfo_toplevel().glass['glow']
            for extra in (5,3,1):
                self.create_oval(middle-size-extra,5-extra,middle+size+extra,19+extra,
                                 fill=blend(PANEL,glow,(7-extra)/9),outline='')
        self.create_oval(middle-size,5,middle+size,19,fill='#ffffff',outline=LINE)


class Panel:
    def __init__(self, root, library=None):
        self.root = root
        self.library = library or Library()
        self.preferences=self.library.path.with_name('appearance.json')
        self.tint='#8090ab'
        try:
            settings=json.loads(self.preferences.read_text(encoding='utf8'))
        except (ValueError,OSError):
            settings={}
        if not isinstance(settings,dict):
            settings={}
        self.language=settings.get('language','zh-CN')
        if self.language not in LANGUAGES:
            self.language='zh-CN'
        self.theme='light' if settings.get('theme')=='light' else 'dark'
        root.translate=self.translate
        scale = max(1, root.winfo_fpixels('1i')/96)
        width = min(int(564*scale),root.winfo_screenwidth()-20)
        height = min(int(930*scale), root.winfo_screenheight()-int(125*scale))
        root.geometry(f'{width}x{height}+{max(0,root.winfo_screenwidth()-width-36)}+34')
        root.minsize(min(width,int(526*scale)), min(height,int(510*scale)))
        root.attributes('-topmost',True)
        root.configure(bg=BG)
        root.option_add('*Font', (FONT,UI_SIZE))
        root.option_add('*TCombobox*Listbox.font',(FONT,UI_SIZE))
        root.protocol('WM_DELETE_WINDOW',self.close)
        ttk.Style(root).theme_use('clam')
        self.future = self.preview = self.timer = self.pending = self.job_after = None
        self.running = self.closing = self.comparing = False
        self.status = tk.StringVar()
        self.notice('正在启动独立的 PhotoCraft 窗口…')
        self.config=preset('双色海报')
        self.selected='双色海报'
        self.tab=0
        self.build()
        self.pool = ThreadPoolExecutor(1)
        self.job = 'connect'
        self.future = self.pool.submit(Studio,sys.argv[1] if len(sys.argv)>1 else None)
        root.after(40,self.poll)

    def translate(self,text):
        return tr(text,self.language)

    def notice(self,text,**values):
        self.message=(text,values)
        translated=self.translate(text)
        self.status.set(translated.format(**values) if values else translated)

    def set_language(self,language):
        self.language=language
        self.appearance()

    def toggle_theme(self):
        self.theme='light' if self.theme=='dark' else 'dark'
        self.appearance()

    def appearance(self):
        self.build()
        try:
            self.preferences.parent.mkdir(parents=True,exist_ok=True)
            self.preferences.write_text(json.dumps(dict(language=self.language,theme=self.theme)),encoding='utf8')
        except OSError as error:
            self.notice(str(error))

    def build(self):
        global BG,PANEL,FIELD,LINE,TEXT,MUTED,LIME
        root=self.root
        offset=self.canvas.yview()[0] if hasattr(self,'canvas') else 0
        for child in root.winfo_children():
            child.destroy()
        root.glass=palette(self.theme,self.tint)
        BG,PANEL,FIELD,LINE,TEXT,MUTED,LIME=(root.glass[key] for key in ('bg','panel','field','line','text','muted','accent'))
        root.configure(bg=BG)
        root.title('PaperLab · '+self.translate('即时预览'))
        self.notice(self.message[0],**self.message[1])
        style=ttk.Style(root)
        style.configure('.', background=FIELD, foreground=TEXT, fieldbackground=FIELD,
                        bordercolor=LINE, lightcolor=FIELD, darkcolor=FIELD, arrowcolor=TEXT, padding=5)
        style.map('TCombobox', fieldbackground=[('readonly',FIELD)], foreground=[('readonly',TEXT)],
                  selectbackground=[('readonly',FIELD)], selectforeground=[('readonly',TEXT)])
        style.configure('Vertical.TScrollbar', troughcolor=PANEL, background=LINE, arrowsize=12)
        for key,color in [('background',FIELD),('foreground',TEXT),('selectBackground',LIME),('selectForeground',BG)]:
            root.option_add('*TCombobox*Listbox.'+key,color)
        self.head = tk.Frame(root,bg=BG,padx=14,pady=10)
        head=self.head
        head.pack(fill='x')
        tk.Label(head,text='PaperLab',font=('Georgia',18,'bold'),bg=BG,fg=TEXT,padx=0).pack(side='left')
        tk.Label(head,text='.',font=('Georgia',18,'bold'),bg=BG,fg=LIME,padx=0).pack(side='left')
        transfer = tk.Menubutton(head,text=self.translate('配方互传')+' ▾',font=(FONT,11),bg=BG,fg=MUTED,
                                 activebackground=FIELD,activeforeground=TEXT,relief='flat',cursor='hand2')
        self.transfer = tk.Menu(transfer,tearoff=False,bg=FIELD,fg=TEXT,activebackground=LINE,activeforeground=TEXT)
        self.transfer.add_command(label=self.translate('保存配方')+'  ·  JSON',command=self.save)
        self.transfer.add_command(label=self.translate('读取配方')+'  ·  JSON',command=self.load)
        transfer.configure(menu=self.transfer)
        transfer.pack(side='right')
        self.language_menu=tk.Menubutton(head,text=LANG_NAMES[LANGUAGES.index(self.language)]+' ▾',font=(FONT,11),bg=BG,fg=MUTED,
                                        activebackground=FIELD,activeforeground=TEXT,relief='flat',cursor='hand2')
        menu=tk.Menu(self.language_menu,tearoff=False,bg=FIELD,fg=TEXT,activebackground=LINE,activeforeground=TEXT)
        for code,name in zip(LANGUAGES,LANG_NAMES):
            menu.add_command(label=name,command=lambda value=code:self.set_language(value))
        self.language_menu.configure(menu=menu);self.language_menu.pack(side='right',padx=5)
        self.theme_button=button(head,'日间' if self.theme=='dark' else '夜间',self.toggle_theme)
        self.theme_button.pack(side='right',padx=5)
        self.modes = self.buttons(root,[tr(spec['name'].split(' · ')[-1]) for spec in specs[:5]],self.print_mode,BG)
        footer = tk.Frame(root,bg=BG,padx=14,pady=9)
        footer.pack(side='bottom',fill='x')
        status = tk.Label(footer,textvariable=self.status,anchor='w',justify='left',height=2,fg=MUTED,bg=BG,font=(FONT,11))
        status.pack(fill='x',pady=(0,7))
        status.bind('<Configure>',lambda event:status.configure(wraplength=event.width-4))
        self.start = button(footer,'开始预览',self.toggle)
        self.compare = button(footer,'查看原图',self.compare_original)
        self.cancel = button(footer,'取消预览',lambda:self.finish(False))
        for control in (self.start,self.compare,self.cancel):
            control.pack(side='left',fill='x',expand=True,padx=3)
            control.configure(state='disabled')
        highlight(self.start,True)
        area = tk.Frame(root,bg=PANEL)
        area.pack(fill='both',expand=True,pady=(11,0))
        looks = tk.Frame(area,bg=PANEL)
        looks.pack(fill='x',padx=15,pady=12)
        tk.Label(looks,text=self.translate('组合预设'),bg=PANEL,fg=TEXT).pack(side='left')
        self.look = combo(looks,list(presets))
        self.look.pack(side='left',fill='x',expand=True,padx=10)
        self.look.bind('<<ComboboxSelected>>',lambda event:self.apply_preset(self.keys[self.look.current()]))
        button(looks,'存为预设',self.store).pack(side='left')
        self.remove = button(looks,'删除',self.delete)
        self.remove.pack(side='left',padx=(6,0))
        try:
            self.list_presets(self.library.read())
        except (OSError,ValueError) as error:
            self.list_presets({})
            messagebox.showwarning('预设库读取失败',str(error),parent=root)
        tk.Frame(area,bg=LINE,height=1).pack(fill='x',padx=15)
        title = tk.Frame(area,bg=PANEL)
        title.pack(fill='x',padx=15,pady=8)
        tk.Label(title,text=self.translate('效果叠加'),font=(FONT,14,'bold'),bg=PANEL,fg=LIME).pack(side='left')
        self.summary = tk.Label(title,bg=PANEL,fg=MUTED,font=(FONT,11))
        self.summary.pack(side='right')
        self.tabs = self.buttons(area,TABS,self.select_tab,PANEL)
        row = tk.Frame(area,bg=PANEL)
        row.pack(fill='x',padx=15,pady=10)
        self.switch = button(row,'',self.toggle_layer)
        self.switch.pack(side='left')
        button(row,'重置全部',lambda:self.apply_preset('双色海报')).pack(side='right')
        button(row,'换一组纹理',self.randomize).pack(side='right',padx=7)
        self.canvas = tk.Canvas(area,bg=PANEL,highlightthickness=0,height=100)
        scroll = ttk.Scrollbar(area,orient='vertical',command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=scroll.set)
        scroll.pack(side='right',fill='y')
        self.canvas.pack(side='left',fill='both',expand=True,padx=(15,4))
        self.body = tk.Frame(self.canvas,bg=PANEL)
        self.body.columnconfigure(1,weight=1)
        window = self.canvas.create_window(0,0,window=self.body,anchor='nw')
        self.canvas.bind('<Configure>',lambda event:self.canvas.itemconfigure(window,width=event.width))
        self.body.bind('<Configure>',lambda event:self.canvas.configure(scrollregion=self.canvas.bbox('all')))
        root.bind('<MouseWheel>',self.scroll)
        self.select_name(self.selected)
        self.select_tab(self.tab)
        self.canvas.after_idle(lambda:self.canvas.yview_moveto(offset))
        if self.running:
            self.start.configure(state='normal',text=self.translate('保留效果'))
            self.compare.configure(state='normal',text=self.translate('查看效果' if self.comparing else '查看原图'))
            self.cancel.configure(state='normal')
        elif self.preview and not self.job_after and self.job not in ('keep','cancel'):
            self.start.configure(state='normal')
        elif self.preview and self.future is None and not self.job_after:
            self.start.configure(state='normal')

    def buttons(self,parent,labels,callback,color):
        row = tk.Frame(parent,bg=color)
        row.pack(fill='x',padx=12)
        controls = []
        for slot,label in enumerate(labels):
            control = button(row,label,lambda index=slot:callback(index))
            control.configure(padx=1)
            row.columnconfigure(slot,weight=1,uniform='buttons')
            control.grid(row=0,column=slot,sticky='ew',padx=3)
            controls.append(control)
        return controls

    def scroll(self,event):
        if self.body.winfo_height()>self.canvas.winfo_height():
            self.canvas.yview_scroll(-int(event.delta/120),'units')

    def save(self):
        path = filedialog.asksaveasfilename(parent=self.root,title=self.translate('保存配方'),initialfile='PaperLab.json',
                                             defaultextension='.json',filetypes=[('PaperLab JSON','*.json')])
        if path:
            try:
                Path(path).write_text(json.dumps(self.config,indent=2),encoding='utf8')
                self.notice('已保存配方，可在网页版读取。')
            except OSError as error:
                messagebox.showerror(self.translate('保存失败'),str(error),parent=self.root)

    def load(self):
        path = filedialog.askopenfilename(parent=self.root,title=self.translate('读取配方'),filetypes=[('PaperLab JSON','*.json')])
        if path:
            try:
                self.replace(read_recipe(path),'已读取配方')
            except (ValueError,OSError) as error:
                messagebox.showerror(self.translate('读取失败'),self.translate('无效的配方') if isinstance(error,ValueError) else str(error),parent=self.root)

    def list_presets(self,records):
        self.personal = {'我的 · '+name:name for name in records}
        self.keys=[*presets,*self.personal]
        self.look.configure(values=[self.translate(key) for key in presets]+[self.translate('我的')+' · '+name for name in records])

    def select_name(self,name):
        self.selected=name
        if name in self.keys:
            self.look.current(self.keys.index(name))
        else:
            self.look.set(self.translate(name))
        self.remove.configure(state='normal' if name in self.personal else 'disabled')

    def store(self):
        name = simpledialog.askstring(self.translate('存为预设'),self.translate('预设名称（最多 32 个字）'),parent=self.root,
                                      initialvalue=self.personal.get(self.selected,''))
        if name is None:
            return
        name = name.strip()
        if not 1<=len(name)<=32:
            messagebox.showwarning(self.translate('预设名称'),self.translate('请输入 1 至 32 个字。'),parent=self.root)
            return
        try:
            if name in self.library.read() and not messagebox.askyesno(self.translate('更新预设'),self.translate('覆盖我的预设「{name}」？').format(name=name),parent=self.root):
                return
            self.list_presets(self.library.save(name,self.config))
            self.select_name('我的 · '+name)
            self.notice('已保存「{name}」，下次可从组合预设中选择。',name=name)
        except (OSError,ValueError) as error:
            messagebox.showerror('保存预设失败',str(error),parent=self.root)

    def delete(self):
        name = self.personal.get(self.selected)
        if not name or not messagebox.askyesno(self.translate('删除预设'),self.translate('删除我的预设「{name}」？当前参数将保留。').format(name=name),parent=self.root):
            return
        try:
            self.list_presets(self.library.save(name,None))
            self.select_name('自定义')
        except (OSError,ValueError) as error:
            messagebox.showerror('删除预设失败',str(error),parent=self.root)

    def apply_preset(self,name):
        try:
            config = preset(name) if name in presets else validate_recipe(self.library.read()[self.personal[name]])
            self.replace(config,name)
        except (OSError,ValueError,KeyError) as error:
            self.select_name('自定义')
            messagebox.showerror('读取预设失败',str(error),parent=self.root)

    def replace(self,config,name):
        self.config = config
        self.select_name(name)
        flags = config['enabled']
        self.select_tab(1 if flags[1] else next((slot for slot,on in enumerate(flags) if on),0))
        self.change()

    def print_mode(self,index):
        self.config['mode'] = index
        self.config['enabled'][0] = True
        self.select_tab(0)
        self.change()

    def select_tab(self,slot):
        self.tab = slot
        self.index = [self.config['mode'],7,6,5][slot]
        self.canvas.yview_moveto(0)
        self.draw()

    def toggle_layer(self):
        flags = self.config['enabled']
        flags[self.tab] = not flags[self.tab]
        self.indicators()
        self.change()

    def randomize(self):
        self.values['Seed'].set(random.randrange(10000))

    def indicators(self):
        flags = self.config['enabled']
        for index,control in enumerate(self.modes):
            highlight(control,index==self.config['mode'])
        for slot,control in enumerate(self.tabs):
            control.configure(text=('● ' if flags[slot] else '○ ')+self.translate(TABS[slot]),padx=1)
            highlight(control,slot==self.tab)
        self.summary.configure(text=' → '.join(self.translate(label) for label,on in zip(TABS,flags) if on) or self.translate('原图'))
        self.switch.configure(text=self.translate('✓ 已开启 · 点击关闭' if flags[self.tab] else '＋ 开启本层'))

    def draw(self):
        self.indicators()
        for child in self.body.winfo_children():
            child.destroy()
        self.values = {}
        params = self.config['params'][self.index]
        for row,(key,item) in enumerate(specs[self.index]['params'].items()):
            if key.startswith('Ink') and params['Palette']!='Custom':
                continue
            label = self.translate(catalog['labels'][key])+(' px' if item.get('unit')=='px' else '')
            tk.Label(self.body,text=label,fg=TEXT,bg=PANEL,width=15,anchor='w').grid(row=row,column=0,sticky='w',pady=8)
            if 'options' in item:
                control = combo(self.body,[self.translate(catalog['options'][option]) for option in item['options']])
                control.current(item['options'].index(params[key]))
                control.grid(row=row,column=1,columnspan=2,sticky='ew',padx=4)
                control.bind('<<ComboboxSelected>>',lambda event,name=key:self.choose(name,event.widget.current()))
            else:
                field = tk.StringVar(value=params[key])
                self.values[key] = field
                slider = Slider(self.body,field,item)
                slider.grid(row=row,column=1,sticky='ew',padx=4)
                entry = tk.Entry(self.body,textvariable=field,bg=FIELD,fg=TEXT,insertbackground=TEXT,
                                 width=6,justify='center',relief='flat',highlightthickness=1,
                                 highlightbackground=LINE,highlightcolor=LIME)
                entry.grid(row=row,column=2,padx=4,ipady=4)
                field.trace_add('write',lambda *args,name=key,scale=slider:self.adjust(name,scale))
                for event in ('<FocusOut>','<Return>'):
                    entry.bind(event,lambda event,name=key:self.normalize(name))

    def choose(self,key,position):
        self.config['params'][self.index][key] = specs[self.index]['params'][key]['options'][position]
        if key=='Palette':
            self.draw()
        self.change()

    def normalize(self,key):
        item = specs[self.index]['params'][key]
        try:
            number = int(self.values[key].get())
        except ValueError:
            number = self.config['params'][self.index][key]
        self.values[key].set(min(item['max'],max(item['min'],number)))

    def adjust(self,key,slider):
        try:
            number = int(slider.field.get())
        except ValueError:
            return
        if not slider.low<=number<=slider.high or slider.value==number:
            return
        slider.value = number
        slider.paint()
        self.config['params'][self.index][key] = number
        if self.config['enabled'][self.tab]:
            self.change()

    def change(self):
        self.comparing = False
        self.compare.configure(text=self.translate('查看原图'))
        if not self.running or self.closing:
            return
        if self.timer:
            self.root.after_cancel(self.timer)
        self.pending = None
        self.timer = self.root.after(65,self.enqueue)

    def compare_original(self):
        self.comparing = not self.comparing
        self.compare.configure(text=self.translate('查看效果' if self.comparing else '查看原图'))
        self.enqueue()

    def enqueue(self):
        if self.timer:
            self.root.after_cancel(self.timer)
            self.timer = None
        self.pending = dict(deepcopy(self.config),compare=self.comparing)

    def toggle(self):
        if not any(self.config['enabled']):
            self.notice('请至少开启一层效果。')
            return
        if self.running:
            self.finish(True)
            return
        self.running = True
        self.start.configure(text=self.translate('保留效果'))
        self.cancel.configure(state='normal')
        self.compare.configure(state='normal')
        self.enqueue()

    def finish(self,keep):
        if self.timer:
            self.root.after_cancel(self.timer)
            self.timer = None
        self.comparing = False
        if keep:
            self.enqueue()
        else:
            self.pending = None
        self.running = False
        self.job_after = 'keep' if keep else 'cancel'
        for control in (self.start,self.cancel,self.compare):
            control.configure(state='disabled')

    def reset(self):
        self.running = self.comparing = False
        self.start.configure(state='normal',text=self.translate('开始预览'))
        self.cancel.configure(state='disabled')
        self.compare.configure(state='disabled',text=self.translate('查看原图'))

    def close(self):
        self.closing = True
        if self.running:
            self.finish(False)

    def poll(self):
        if self.future and self.future.done():
            try:
                result = self.future.result()
                if self.job=='connect':
                    self.preview = Preview(result)
                    self.reset()
                    self.notice('在新开的 PhotoCraft 中打开图片，选择像素图层，点击“开始预览”。')
                elif self.job=='update':
                    if self.preview.tint and self.tint!=self.preview.tint:
                        self.tint=self.preview.tint
                        self.build()
                    self.notice('正在查看原图。' if self.comparing or not any(self.config['enabled']) else '画布已更新。可以继续调整参数。')
                else:
                    self.reset()
                    self.notice('已保留智能滤镜，原图层已隐藏。' if self.job=='keep' else '预览已取消，原图层已恢复。')
            except Exception as error:
                self.pending = self.job_after = None
                if self.timer:
                    self.root.after_cancel(self.timer)
                    self.timer = None
                self.notice(str(error)[:220])
                if self.preview is None:
                    messagebox.showerror('启动失败',str(error)[:280],parent=self.root)
                    self.closing = True
                elif self.preview.layer is None:
                    self.reset()
                else:
                    self.running = True
                    for control in (self.start,self.cancel,self.compare):
                        control.configure(state='normal')
                    if self.closing:
                        self.closing = messagebox.askyesno('预览未清理','原文档状态已变化，自动清理已停止。保留当前图层并退出面板吗？',parent=self.root)
            self.future = None
        if self.future is None:
            if self.pending:
                self.job = 'update'
                self.notice('正在更新 PhotoCraft 画布…')
                self.future = self.pool.submit(self.preview.update,**self.pending)
                self.pending = None
            elif self.job_after:
                self.job,self.job_after = self.job_after,None
                self.future = self.pool.submit(self.preview.finish,self.job=='keep')
            elif self.closing or (self.preview and self.preview.studio.app.poll() is not None):
                if self.preview:
                    self.preview.studio.close()
                self.pool.shutdown(wait=False)
                self.root.destroy()
                return
        self.root.after(32,self.poll)


if __name__=='__main__':
    root = create_root()
    panel = Panel(root)
    root.mainloop()
