"""Shared native dialog shell and monitor-aware window positioning."""
from __future__ import annotations
import sys
import tkinter as tk
from tkinter import ttk
from .design import C, font, Panel


def centered_position(owner:tuple[int,int,int,int], size:tuple[int,int],
                      work_area:tuple[int,int,int,int], margin:int=8)->tuple[int,int]:
    """Center on the actual owner rectangle, clamped to its monitor's work area."""
    ox,oy,ow,oh=owner;w,h=size;left,top,width,height=work_area
    min_x,min_y=left+margin,top+margin
    max_x,max_y=max(min_x,left+width-w-margin),max(min_y,top+height-h-margin)
    x=round(ox+(ow-w)/2);y=round(oy+(oh-h)/2)
    return max(min_x,min(max_x,x)),max(min_y,min(max_y,y))


def _native_hwnd(window):
    import ctypes
    from ctypes import wintypes
    user32=ctypes.windll.user32
    fn=user32.GetAncestor;fn.argtypes=[wintypes.HWND,wintypes.UINT];fn.restype=wintypes.HWND
    return fn(window.winfo_id(),2) or window.winfo_id()  # GA_ROOT


def window_rectangle(window):
    if sys.platform=='win32':
        try:
            import ctypes
            from ctypes import wintypes
            rect=wintypes.RECT()
            fn=ctypes.windll.user32.GetWindowRect
            fn.argtypes=[wintypes.HWND,ctypes.POINTER(wintypes.RECT)];fn.restype=wintypes.BOOL
            if fn(_native_hwnd(window),ctypes.byref(rect)):
                return rect.left,rect.top,rect.right-rect.left,rect.bottom-rect.top
        except (AttributeError,OSError,tk.TclError):pass
    return window.winfo_rootx(),window.winfo_rooty(),window.winfo_width(),window.winfo_height()


def monitor_work_area(owner):
    if sys.platform=='win32':
        try:
            import ctypes
            from ctypes import wintypes
            class MonitorInfo(ctypes.Structure):
                _fields_=[('cbSize',wintypes.DWORD),('rcMonitor',wintypes.RECT),
                          ('rcWork',wintypes.RECT),('dwFlags',wintypes.DWORD)]
            user32=ctypes.windll.user32
            nearest=user32.MonitorFromWindow;nearest.argtypes=[wintypes.HWND,wintypes.DWORD];nearest.restype=wintypes.HANDLE
            info_fn=user32.GetMonitorInfoW
            info_fn.argtypes=[wintypes.HANDLE,ctypes.POINTER(MonitorInfo)];info_fn.restype=wintypes.BOOL
            info=MonitorInfo();info.cbSize=ctypes.sizeof(info)
            if info_fn(nearest(_native_hwnd(owner),2),ctypes.byref(info)):
                r=info.rcWork
                return r.left,r.top,r.right-r.left,r.bottom-r.top
        except (AttributeError,OSError,tk.TclError):pass
    # Fallback for non-Windows Tk or a missing monitor API.
    return owner.winfo_vrootx(),owner.winfo_vrooty(),owner.winfo_vrootwidth(),owner.winfo_vrootheight()


def move_window(window,x,y):
    if sys.platform=='win32':
        try:
            import ctypes
            from ctypes import wintypes
            fn=ctypes.windll.user32.SetWindowPos
            fn.argtypes=[wintypes.HWND,wintypes.HWND,ctypes.c_int,ctypes.c_int,ctypes.c_int,ctypes.c_int,wintypes.UINT]
            fn.restype=wintypes.BOOL
            if fn(_native_hwnd(window),None,x,y,0,0,0x0001|0x0004|0x0010):return
        except (AttributeError,OSError,tk.TclError):pass
    # Tk position syntax with a plus followed by a signed coordinate.
    try:window.geometry(f'+{x}+{y}')
    except tk.TclError:window.geometry(f'+{max(0,x)}+{max(0,y)}')


def dark_caption(window):
    """Use native Windows dark title bars where supported; keep normal window controls."""
    if sys.platform!='win32':return
    try:
        import ctypes
        from ctypes import wintypes
        fn=ctypes.windll.dwmapi.DwmSetWindowAttribute
        fn.argtypes=[wintypes.HWND,wintypes.DWORD,ctypes.c_void_p,wintypes.DWORD];fn.restype=ctypes.c_long
        enabled=ctypes.c_int(1);hwnd=_native_hwnd(window)
        if fn(hwnd,20,ctypes.byref(enabled),ctypes.sizeof(enabled))!=0:
            fn(hwnd,19,ctypes.byref(enabled),ctypes.sizeof(enabled))
    except (AttributeError,OSError,tk.TclError):pass


def text(parent,message,size=10,color=None,bg=None,weight='normal',**kw):
    return tk.Label(parent,text=message,font=font(size,weight),fg=color or C['text'],bg=bg or C['bg'],
                    bd=0,anchor='w',justify='left',**kw)


class Dialog(tk.Toplevel):
    """Fixed-size modal, with a themed header, scrollable content and pinned actions."""
    def __init__(self,owner,title,subtitle,width=710):
        super().__init__(owner,bg=C['bg'])
        self.withdraw();self.owner=owner;self.title(title);self.transient(owner);self.resizable(False,False)
        self._previous_grab=None;self._resize_job=None
        self._area=monitor_work_area(owner)
        self.dialog_width=min(width,max(380,self._area[2]-36))
        self.content_width=self.dialog_width-60
        self.root=tk.Frame(self,bg=C['bg'],padx=20,pady=17);self.root.pack(fill='both',expand=True)
        self.header=tk.Frame(self.root,bg=C['bg']);self.header.pack(fill='x',pady=(0,13))
        text(self.header,title,21,weight='bold').pack(anchor='w')
        if subtitle:text(self.header,subtitle,10,C['muted'],wraplength=self.content_width).pack(anchor='w',pady=(4,0))
        footer_panel=Panel(self.root,padx=12,pady=10);footer_panel.pack(side='bottom',fill='x',pady=(12,0));self.footer=footer_panel.body
        self.viewport=tk.Frame(self.root,bg=C['bg']);self.viewport.pack(fill='both',expand=True)
        self.canvas=tk.Canvas(self.viewport,bg=C['bg'],highlightthickness=0,bd=0,width=self.dialog_width-40)
        self.canvas.pack(side='left',fill='both',expand=True)
        self.scrollbar=ttk.Scrollbar(self.viewport,orient='vertical',command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=self.scrollbar.set)
        self.body=tk.Frame(self.canvas,bg=C['bg'])
        self._window=self.canvas.create_window(0,0,anchor='nw',window=self.body,width=self.dialog_width-40)
        self.body.bind('<Configure>',self._schedule_scroll,add='+')
        self.canvas.bind('<Configure>',self._resize,add='+')
        self.bind('<MouseWheel>',self._wheel,add='+')
        self.bind('<Button-4>',lambda e:self._wheel(e,-3),add='+')
        self.bind('<Button-5>',lambda e:self._wheel(e,3),add='+')
        self.protocol('WM_DELETE_WINDOW',self.close)
        self.bind('<Escape>',lambda _:self.close())
        self.bind('<Destroy>',self._destroyed,add='+')

    def _resize(self,event):
        self.canvas.itemconfigure(self._window,width=max(1,event.width))
        self._schedule_scroll()

    def _schedule_scroll(self,event=None):
        if self._resize_job is None:self._resize_job=self.after_idle(self._sync_scroll)

    def _sync_scroll(self):
        self._resize_job=None
        if not self.winfo_exists():return
        self.canvas.configure(scrollregion=self.canvas.bbox('all'))
        need=self.body.winfo_reqheight()>self.canvas.winfo_height()+2
        if need and not self.scrollbar.winfo_manager():self.scrollbar.pack(side='right',fill='y')
        elif not need and self.scrollbar.winfo_manager():self.scrollbar.pack_forget();self.canvas.yview_moveto(0)

    def _wheel(self,event,units=None):
        # Entry/combobox interactions keep their own behavior; other content scrolls.
        if self.scrollbar.winfo_manager() and not isinstance(event.widget,(ttk.Combobox,ttk.Treeview,ttk.Scrollbar)):
            delta=units if units is not None else -int(event.delta/120)*3
            if delta:self.canvas.yview_scroll(delta,'units');return 'break'

    def card(self,title=None):
        panel=Panel(self.body,padx=15,pady=13)
        panel.pack(fill='x',pady=(0,9));frame=panel.body
        if title:text(frame,title,10,C['accent'],C['panel'],'bold').pack(anchor='w',pady=(0,8))
        return frame

    def show(self,body_height=None):
        """Measure after building widgets, then center on the owner's CURRENT monitor."""
        self.owner.update_idletasks();self.update_idletasks()
        self._area=monitor_work_area(self.owner)
        natural=self.body.winfo_reqheight()
        self.canvas.configure(height=body_height if body_height is not None else natural)
        self.update_idletasks()
        height=max(220,min(self.root.winfo_reqheight(),self._area[3]-58))
        x,y=centered_position(window_rectangle(self.owner),(self.dialog_width,height+32),self._area)
        try:self.geometry(f'{self.dialog_width}x{height}+{x}+{y}')
        except tk.TclError:self.geometry(f'{self.dialog_width}x{height}')
        self.deiconify();self.update_idletasks()
        if not self.winfo_viewable():self.wait_visibility()
        # Include native window decorations and multi-monitor negative coordinates.
        _,_,w,h=window_rectangle(self)
        x,y=centered_position(window_rectangle(self.owner),(w,h),monitor_work_area(self.owner))
        move_window(self,x,y);dark_caption(self)
        self._previous_grab=self.owner.grab_current()
        self.grab_set();self.lift();self.focus_set()
        self._schedule_scroll()
        return self

    def close(self):
        if self.winfo_exists():self.destroy()

    def _destroyed(self,event):
        if event.widget is not self:return
        if self._resize_job is not None:
            try:self.after_cancel(self._resize_job)
            except tk.TclError:pass
            self._resize_job=None
        prior=self._previous_grab
        try:
            if prior is not None and prior.winfo_exists():prior.grab_set();prior.focus_set()
            elif self.owner.winfo_exists():self.owner.focus_set()
        except tk.TclError:pass


class Tooltip:
    """Small, non-modal, themed explanation after hovering a control."""
    def __init__(self,widget,message):
        self.widget=widget;self.message=message;self.job=None;self.popup=None
        widget.bind('<Enter>',self._enter,add='+')
        for event in ('<Leave>','<ButtonPress>','<Destroy>'):
            widget.bind(event,self._hide,add='+')
    def _enter(self,_=None):
        self._hide();self.job=self.widget.after(650,self._show)
    def _show(self):
        self.job=None
        try:
            if not self.widget.winfo_ismapped():return
            owner=self.widget.winfo_toplevel()
            if self.widget.grab_current() not in (None,owner):return
            w=tk.Toplevel(owner,bg=C['border']);self.popup=w;w.withdraw();w.overrideredirect(True)
            w.transient(owner)
            text(w,self.message,10,C['text'],C['panel'],wraplength=320,padx=10,pady=7).pack(fill='both',padx=1,pady=1)
            w.update_idletasks();ww,hh=w.winfo_reqwidth(),w.winfo_reqheight()
            left,top,aw,ah=monitor_work_area(owner)
            x=max(left+6,min(left+aw-ww-6,self.widget.winfo_rootx()+4))
            y=self.widget.winfo_rooty()+self.widget.winfo_height()+6
            if y+hh>top+ah-6:y=self.widget.winfo_rooty()-hh-6
            try:w.geometry(f'+{x}+{max(top+6,y)}')
            except tk.TclError:pass
            w.deiconify();w.update_idletasks();move_window(w,x,max(top+6,y))
        except tk.TclError:self._hide()
    def _hide(self,_=None):
        try:
            if self.job is not None:self.widget.after_cancel(self.job)
            if self.popup is not None:self.popup.destroy()
        except tk.TclError:pass
        finally:self.job=None;self.popup=None


def tip(widget,message):
    return Tooltip(widget,message)
