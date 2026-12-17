import tkinter as tk
from tkinter import font

UI_SIZE = 12


def blend(base, tint, amount):
    channels = []
    for offset in (1,3,5):
        first = int(base[offset:offset+2],16)
        last = int(tint[offset:offset+2],16)
        channels.append(round(first+(last-first)*amount))
    return '#' + ''.join(f'{channel:02x}' for channel in channels)


def palette(theme,tint):
    dark = theme=='dark'
    return dict(bg=blend('#101217' if dark else '#f6f8fc',tint,.17),
                panel=blend('#202129' if dark else '#ffffff',tint,.19),
                field=blend('#33353e' if dark else '#ffffff',tint,.12),
                line=blend('#555763' if dark else '#bfc4d0',tint,.26),
                text='#f8f9ff' if dark else '#181a23', muted='#c0c4ce' if dark else '#525563',
                accent=blend(tint,'#ffffff' if dark else '#111422',.51),
                glass=blend(tint,'#ffffff',.59), glow=blend(tint,'#ffffff',.34))


class GlassButton(tk.Canvas):
    def __init__(self, parent, text, command):
        super().__init__(parent, bg=parent['bg'], highlightthickness=0, cursor='hand2', takefocus=True)
        self.command = command
        self.active = self.pressed = self.hover = False
        self.frame = None
        self.label = text
        self.font = font.Font(family='Microsoft YaHei UI',size=UI_SIZE)
        self.configure(text=text)
        self.bind('<Configure>',self.paint)
        self.bind('<Button-1>',self.press)
        self.bind('<ButtonRelease-1>',self.release)
        self.bind('<Enter>',lambda event:self.hovering(True))
        self.bind('<Leave>',lambda event:self.hovering(False))
        self.bind('<FocusIn>',self.paint)
        self.bind('<FocusOut>',self.paint)
        for key in ('<space>','<Return>'):
            self.bind(key,lambda event:self.invoke())

    def configure(self, **kwargs):
        if 'text' in kwargs:
            self.label=kwargs.pop('text')
        padding=kwargs.pop('padx',11)
        super().configure(width=self.font.measure(self.label)+2*padding,height=self.font.metrics('linespace')+18,**kwargs)
        self.paint()

    def hovering(self,on):
        self.hover=on
        self.paint()

    def press(self,event):
        if self['state']=='disabled':
            return
        if self.frame:
            self.after_cancel(self.frame)
        self.pressed=True
        self.paint()

    def release(self,event):
        if not self.pressed:
            return
        self.pressed=False
        self.rebound(0)
        if 0<=event.x<self.winfo_width() and 0<=event.y<self.winfo_height():
            self.invoke()

    def invoke(self):
        if self['state']!='disabled':
            self.command()

    def rebound(self,index):
        offsets=(1,-1,-2,-1,0,1,1,0)
        self.frame=None
        self.paint(offset=offsets[index])
        if index+1<len(offsets):
            self.frame=self.after(26,self.rebound,index+1)

    def paint(self,event=None,offset=0):
        colors=self.winfo_toplevel().glass
        width,height=self.winfo_width(),self.winfo_height()
        if width<10 or height<10:
            return
        self.delete('all')
        disabled=self['state']=='disabled'
        amount=3 if self.pressed else offset
        base=colors['glass'] if self.active and not disabled else colors['field']
        text='#151824' if self.active else colors['text']
        if disabled:
            text=colors['muted']
            base=blend(self['bg'],base,.4)
        lit=(self.hover or self.pressed or self.focus_get()==self or self.frame) and not disabled
        if lit:
            base=blend(base,colors['glow'],.23)
        radius=height/2-4-amount
        start,end=min(width/2,height/2+amount),max(width/2,width-height/2-amount)
        def pill(size,color):
            self.create_line(start,height/2,end+.01,height/2,width=max(1,2*size),capstyle='round',fill=color)
        if lit:
            for spread,opacity in ((4,.12),(3,.23),(2,.42)):
                pill(radius+spread,blend(self['bg'],colors['glow'],opacity))
        pill(radius+1,colors['glow'] if lit else colors['line'])
        pill(radius,base)
        for step in range(1,5):
            level=height/2-radius+step
            self.create_line(start,level,end,level,fill=blend(base,'#ffffff',(.38 if self.active else .22)/step))
        self.create_text(width/2,height/2+(1 if self.pressed else 0),text=self.label,font=self.font,fill=text)
