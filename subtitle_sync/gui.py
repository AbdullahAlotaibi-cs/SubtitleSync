from __future__ import annotations
import hashlib
import queue
import re
import subprocess
import sys
import threading
import time
import platform
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from . import __version__, srt, subtitles, ass
from .alignment import Options, Result, Word, align, align_speech_spans, resolve_timing
from .recognition import analyze_video, analyze_speech_starts, Cancelled
from .workflow import classify_files, export_new_subtitle, update_exported_subtitle, VIDEO_EXTENSIONS
from .timeline import window, visible_spans, format_label, tick_values, limits_for, drag_interval
from .preference import MIN_OFFSET, MAX_OFFSET, EXAMPLE_LENGTH, STEP, snap_offset, description, pixel_for_time, time_for_pixel, offset_for_drag
from .app_settings import AppSettings, load_settings, save_settings, asset_path, app_data_dir, MODES, MODELS, validate_form, analysis_signature
from .diagnostics import friendly_error, record_error
try:
    from tkinterdnd2 import DND_FILES, TkinterDnD
    Root=TkinterDnD.Tk; HAS_DND=True
except ImportError:
    Root=tk.Tk; HAS_DND=False; DND_FILES=None

LANGUAGES={'Auto detect':None,'English':'en','Arabic':'ar','Japanese':'ja','Korean':'ko','French':'fr','Spanish':'es','German':'de','Hindi':'hi','Chinese':'zh'}
from .design import C,FONT,font,Panel,round_rect,button_styles,layout_size
from .dialogs import Dialog, tip, dark_caption
from .help_content import TOPICS

def label(parent,text='',size=10,color=None,bg=None,weight='normal',**kw):
    return tk.Label(parent,text=text,font=font(size,weight),fg=color or C['text'],bg=bg or C['bg'],bd=0,**kw)

class DropCard(Panel):
    """File drop zone with stable dimensions and a clickable file picker."""
    def __init__(self,parent,kind,browse,drop):
        super().__init__(parent,fill=C['card'],padx=13,pady=9)
        self.kind=kind;self.browse_callback=browse
        frame=self.body
        icon=tk.Canvas(frame,width=42,height=42,bg=C['card'],highlightthickness=0);icon.pack(side='left',padx=(0,12))
        round_rect(icon,1,1,41,41,9,fill='#253632',outline='')
        if kind=='movie':
            round_rect(icon,10,13,32,29,3,outline=C['accent'],fill='',width=1.5);icon.create_polygon(18,17,18,25,25,21,fill=C['accent'],outline='')
        else:
            round_rect(icon,10,13,32,29,3,outline=C['accent'],fill='',width=1.5);icon.create_line(15,21,27,21,fill=C['accent']);icon.create_line(15,25,25,25,fill=C['accent'])
        self.browse=ttk.Button(frame,text='Browse',command=browse,style='Secondary.TButton');self.browse.pack(side='right',padx=(8,0))
        content=tk.Frame(frame,bg=C['card']);content.pack(side='left',fill='both',expand=True)
        self.heading=label(content,'MOVIE' if kind=='movie' else 'SUBTITLE',size=8,color=C['muted'],bg=C['card'],weight='bold');self.heading.pack(anchor='w')
        self.name=label(content,'Drop a video here' if kind=='movie' else 'Drop SRT or ASS here',size=11,bg=C['card'],weight='bold',anchor='w',justify='left',height=2,wraplength=260);self.name.pack(fill='x')
        self.detail=label(content,'MP4, MKV, and more' if kind=='movie' else 'SubRip and Advanced SubStation Alpha',size=8,color=C['muted'],bg=C['card'],anchor='w');self.detail.pack(fill='x')
        content.bind('<Configure>',lambda e:self.name.configure(wraplength=max(70,e.width-2)))
        for w in (self,self.surface,frame,icon,content,self.heading,self.name,self.detail,self.browse):
            if HAS_DND:
                w.drop_target_register(DND_FILES);w.dnd_bind('<<Drop>>',drop);w.dnd_bind('<<DropEnter>>',lambda _:self.highlight(True));w.dnd_bind('<<DropLeave>>',lambda _:self.highlight(False))
            if w!=self.browse:w.bind('<Button-1>',lambda _:self.browse_callback())
    def highlight(self,value):
        self.outline(C['accent'] if value else C['border']);return 'copy'
    def set_path(self,path):
        self.highlight(False)
        if path:
            p=Path(path);name=p.name;self.name.configure(text=name if len(name)<=48 else name[:33]+'…'+name[-13:],fg=C['text']);self.browse.configure(text='Change')
            try:
                size=p.stat().st_size;size_label=f'{size/1024**3:.2f} GB' if size>=1024**3 else f'{size/1024**2:.1f} MB' if size>=1024**2 else f'{size/1024:.1f} KB'
            except OSError:size_label='File selected'
            self.detail.configure(text=f'✓ {p.suffix.upper().lstrip(".")} · {size_label}',fg=C['green'])
        else:
            self.name.configure(text='Drop a video here' if self.kind=='movie' else 'Drop SRT or ASS here',fg=C['text']);self.browse.configure(text='Browse');self.detail.configure(text='MP4, MKV, and more' if self.kind=='movie' else 'SubRip and Advanced SubStation Alpha',fg=C['muted'])

class SubtitleSyncApp(Root):
    def __init__(self):
        super().__init__();self.title(f'SubtitleSync {__version__}');self.configure(bg=C['bg']);self.resizable(False,False);self._window_width=layout_size(self.winfo_screenwidth(),self.winfo_screenheight(),720)[0]
        self.option_add('*Font',(FONT,10));self._style();self._load_brand()
        self.movie='';self.subtitle='';self.output:Path|None=None;self._output_digest=None;self._constrained=frozenset();self.document:subtitles.SubtitleDocument|None=None
        saved=load_settings();self.settings={'mode':saved.mode,'model':saved.model,'language':saved.language,'offset':str(saved.global_offset)}
        self.max_delay=tk.DoubleVar(value=saved.search_delay);self.max_advance=tk.DoubleVar(value=saved.search_advance);self.start_buffer=tk.DoubleVar(value=saved.appearance)
        self._results:list[Result]=[];self._preview:list[srt.Cue]=[];self._manual:dict[int,srt.Cue]={};self._reverted:set[int]=set();self._selected=0
        self._loaded:tuple[list[Word],float,str,bool]|None=None;self._cache:tuple[tuple[str,...],list[Word],float,str]|None=None
        self._queue=queue.Queue();self._cancel=threading.Event();self._busy=False;self._dirty=False;self._pending_recalc=None;self._drag=None;self._time_range=None;self._preview_error=None;self._review_window=None;self._preference_drag=None;self._editor_visible=False;self._scan_started=None;self._scan_elapsed=None;self._scan_cached=False;self._needs_rescan=False;self._scan_config=None
        self._build();self._fit_window();self.after_idle(lambda:dark_caption(self));self.bind('<F1>',lambda _:self._help());self.protocol('WM_DELETE_WINDOW',self._close);self.after(100,self._poll)

    def _load_brand(self):
        self._logo_header=None;self._logo_large=None
        try:
            self._logo_header=tk.PhotoImage(file=str(asset_path('subtitlesync-header.png')))
            self._logo_large=tk.PhotoImage(file=str(asset_path('subtitlesync-logo.png'))).subsample(4,4)
            self.iconphoto(True,self._logo_header)
            if sys.platform=='win32':self.iconbitmap(str(asset_path('subtitlesync.ico')))
        except (tk.TclError,OSError):pass

    def _save_preferences(self):
        try:
            save_settings(AppSettings(mode=self.settings['mode'],model=self.settings['model'],language=self.settings['language'],global_offset=float(self.settings['offset']),search_advance=self.max_advance.get(),search_delay=self.max_delay.get(),appearance=self.start_buffer.get()))
        except (OSError,ValueError):pass

    def _show_error(self,error,log=None):
        title,advice=friendly_error(str(error));detail=str(error)[:1000]
        messagebox.showerror(title,f'{advice}\n\nDetails: {detail}'+(f'\n\nLocal log: {log}' if log else ''),parent=self)

    def report_callback_exception(self, exc, val, tb):
        try:path=record_error(exc,val,tb)
        except OSError:path=None
        self._show_error(val,path)

    def _about(self):
        d=Dialog(self,'About SubtitleSync','Application information and support.',width=620)
        hero=d.card()
        if self._logo_header:tk.Label(hero,image=self._logo_header,bg=C['panel'],bd=0).pack(side='left',padx=(0,14))
        info=tk.Frame(hero,bg=C['panel']);info.pack(side='left',fill='x',expand=True)
        label(info,'SubtitleSync',size=23,weight='bold',bg=C['panel']).pack(anchor='w')
        label(info,f'v{__version__}',size=10,weight='bold',bg=C['badge'],color=C['accent'],padx=8,pady=3).pack(anchor='w',pady=(4,0))
        label(info,'Speech-aware subtitle timing for Windows',size=10,color=C['muted'],bg=C['panel']).pack(anchor='w',pady=(5,0))
        def description_row(parent,title,desc):
            label(parent,title,size=11,weight='bold',bg=C['panel']).pack(anchor='w')
            label(parent,desc,size=10,color=C['muted'],bg=C['panel'],wraplength=d.content_width-38,justify='left',anchor='w').pack(fill='x',pady=(4,10))
        engine=d.card('HOW IT WORKS')
        description_row(engine,'Fast mode','Detects when someone speaks using Silero voice activity detection, without transcribing the film.')
        description_row(engine,'Detailed mode','Uses Faster-Whisper word timings. The selected model may download on its first use.')
        privacy=d.card('PRIVACY & FILES')
        label(privacy,'Local processing',size=11,weight='bold',bg=C['panel']).pack(anchor='w')
        label(privacy,'Your movie and subtitle stay on your computer. The source files are never overwritten. Review any local error logs before sharing them.',size=10,color=C['muted'],bg=C['panel'],wraplength=d.content_width-38,justify='left',anchor='w').pack(fill='x',pady=(4,0))
        support=d.card('SUPPORT')
        result_label=label(support,'',size=9,bg=C['panel'],color=C['accent'],anchor='w')
        def copy_info():
            self.clipboard_clear();self.clipboard_append(f'SubtitleSync {__version__}\nPlatform: {platform.system()} {platform.release()}\nArchitecture: {platform.machine()}\nMode: {self.settings["mode"]}');result_label.configure(text='Support information copied.')
        def open_logs():
            try:
                folder=app_data_dir();folder.mkdir(parents=True,exist_ok=True)
                if sys.platform=='win32':subprocess.Popen(['explorer.exe',str(folder)])
                elif sys.platform=='darwin':subprocess.Popen(['open',str(folder)])
                else:subprocess.Popen(['xdg-open',str(folder)])
            except OSError as e:
                title,advice=friendly_error(str(e));messagebox.showerror(title,advice+'\n\n'+str(e),parent=d)
        def open_guide():d.close();self._help()
        for title,desc,command in (
            ('User guide','Learn what each button and setting does.',open_guide),
            ('Copy support info','Copy version, system and mode details for a bug report.',copy_info),
            ('Open local logs','Open the folder containing settings and troubleshooting logs.',open_logs)):
            row=tk.Frame(support,bg=C['panel']);row.pack(fill='x',pady=(0,8))
            button=ttk.Button(row,text=title,command=command,style='Secondary.TButton',width=18);button.pack(side='left')
            label(row,desc,size=10,bg=C['panel'],color=C['muted'],wraplength=max(90,d.content_width-225),justify='left',anchor='w').pack(side='left',fill='x',expand=True,padx=(12,0))
            tip(button,desc)
        result_label.pack(fill='x')
        close=ttk.Button(d.footer,text='Close',command=d.close,style='Primary.TButton');close.pack(side='right');tip(close,'Close About and return to SubtitleSync.')
        label(d.footer,'SubtitleSync  •  '+__version__,size=9,bg=C['panel'],color=C['muted']).pack(side='left')
        return d.show()

    def _help(self):
        d=Dialog(self,'User guide','Learn how to synchronize, adjust and export subtitles.',width=830)
        nav=tk.Frame(d.header,bg=C['bg']);nav.pack(fill='x',pady=(13,0))
        count=5 if d.content_width>=700 else 2
        buttons=[]
        def select(index):
            for i,btn in enumerate(buttons):btn.configure(style='Mint.TButton' if i==index else 'Secondary.TButton')
            for child in d.body.winfo_children():child.destroy()
            topic=TOPICS[index]
            card=d.card()
            label(card,topic.title,size=18,weight='bold',bg=C['panel']).pack(anchor='w')
            label(card,topic.intro,size=10,color=C['muted'],bg=C['panel'],wraplength=d.content_width-36,justify='left',anchor='w').pack(fill='x',pady=(4,4))
            for name,desc in topic.entries:
                frame=d.card()
                label(frame,name,size=11,weight='bold',bg=C['panel'],wraplength=d.content_width-36,justify='left',anchor='w').pack(fill='x')
                label(frame,desc,size=10,color=C['muted'],bg=C['panel'],wraplength=d.content_width-36,justify='left',anchor='w').pack(fill='x',pady=(5,0))
            d.update_idletasks();d.canvas.yview_moveto(0);d._schedule_scroll()
        for i,topic in enumerate(TOPICS):
            button=ttk.Button(nav,text=topic.title,style='Secondary.TButton',command=lambda i=i:select(i))
            button.grid(row=i//count,column=i%count,sticky='ew',padx=(0,5),pady=(0,5));nav.columnconfigure(i%count,weight=1);buttons.append(button)
        label(d.footer,'Scroll to read each topic.  F1 opens Help.',size=10,bg=C['panel'],color=C['muted']).pack(side='left')
        close=ttk.Button(d.footer,text='Close',command=d.close,style='Primary.TButton');close.pack(side='right');tip(close,'Return to SubtitleSync.')
        select(0);d._topic_buttons=buttons
        return d.show(body_height=465)

    def _style(self):
        style=ttk.Style(self)
        if 'clam' in style.theme_names():style.theme_use('clam')
        self._button_images=button_styles(self,style)
        style.configure('Horizontal.TProgressbar',troughcolor=C['track'],background=C['accent'],borderwidth=0,lightcolor=C['accent'],darkcolor=C['accent'],thickness=5)
        style.configure('Treeview',rowheight=30,fieldbackground=C['card'],background=C['card'],foreground=C['text']);style.configure('Treeview.Heading',background=C['button'],foreground=C['text'],font=font(9,'bold'))
        style.map('Treeview',background=[('selected',C['green_bg'])],foreground=[('selected',C['text'])])
        style.configure('Vertical.TScrollbar',background=C['button'],troughcolor=C['bg'],borderwidth=0,arrowcolor=C['muted'])
        style.configure('TEntry',font=font(11),fieldbackground=C['canvas'],foreground=C['text'],insertcolor=C['accent'],bordercolor=C['border'],lightcolor=C['canvas'],darkcolor=C['canvas'],padding=(9,7),selectbackground=C['green_bg'],selectforeground=C['text'])
        style.map('TEntry',bordercolor=[('focus',C['accent'])],fieldbackground=[('disabled',C['disabled'])],foreground=[('disabled',C['muted'])])
        style.configure('TCombobox',font=font(11),fieldbackground=C['canvas'],foreground=C['text'],background=C['button'],arrowcolor=C['accent'],bordercolor=C['border'],lightcolor=C['canvas'],darkcolor=C['canvas'],padding=(9,7),selectbackground=C['green_bg'],selectforeground=C['text'])
        style.map('TCombobox',fieldbackground=[('disabled',C['disabled']),('readonly',C['canvas'])],foreground=[('disabled','#777e7e'),('readonly',C['text'])],bordercolor=[('focus',C['accent'])],arrowcolor=[('disabled','#777e7e'),('!disabled',C['accent'])],background=[('disabled',C['disabled']),('active',C['button_hover'])])
        for option,value in (('background',C['card']),('foreground',C['text']),('selectBackground',C['green_bg']),('selectForeground',C['text']),('font',font(11))):
            self.option_add('*TCombobox*Listbox.'+option,value)

    def _build(self):
        root=tk.Frame(self,bg=C['bg'],padx=26,pady=22);root.pack(fill='both',expand=True);self._root_panel=root
        header=tk.Frame(root,bg=C['bg']);header.pack(fill='x',pady=(0,20))
        if self._logo_header:tk.Label(header,image=self._logo_header,bg=C['bg'],bd=0).pack(side='left',padx=(0,12))
        name=tk.Frame(header,bg=C['bg']);name.pack(side='left')
        label(name,'SubtitleSync',size=25,weight='bold').pack(anchor='w')
        label(name,'Speech-aware subtitle timing',size=10,color=C['muted']).pack(anchor='w')
        self.about_button=ttk.Button(header,text='ⓘ  About',style='Secondary.TButton',command=self._about);self.about_button.pack(side='right')
        self.settings_button=ttk.Button(header,text='⚙  Settings',style='Secondary.TButton',command=self._settings);self.settings_button.pack(side='right',padx=7)
        self.help_button=ttk.Button(header,text='?  Help',style='Secondary.TButton',command=self._help);self.help_button.pack(side='right')
        self.mode_label = ttk.Button(header,text='⚡ Fast mode' if self.settings['mode'].startswith('Fast') else 'Detailed mode',style='Mint.TButton',takefocus=False);self.mode_label.pack(side='right', padx=(7, 2))
        if self._window_width<830:self.mode_label.pack_forget()
        # Footer is outside the scrollable body. It never gets pushed off screen
        # by a filename, an analysis result, a long subtitle, or Review cues.
        footer_panel=Panel(root,padx=14,pady=11);footer_panel.pack(side='bottom',fill='x',pady=(8,0));footer=footer_panel.body;self.footer=footer
        self.output_label=label(footer,'Export your corrected SRT or ASS when ready.',size=9,color=C['muted'],bg=C['panel'],anchor='w',justify='left',height=2,wraplength=max(140,self._window_width-520));
        self.folder_button=ttk.Button(footer,text='Open output folder',style='Secondary.TButton',command=self._open_folder,state='disabled');self.folder_button.pack(side='right',padx=(7,0))
        self.export_button=ttk.Button(footer,text='Export subtitle',style='Secondary.TButton',command=self._export,state='disabled');self.export_button.pack(side='right')
        self.review_toggle=ttk.Button(footer,text='Review cues',style='Mint.TButton',command=self._toggle_editor,state='disabled');self.review_toggle.pack(side='right',padx=(0,7))
        self.output_label.pack(side='left',fill='both',expand=True,padx=(0,9))
        if self._window_width<850:
            for w in (self.output_label,self.folder_button,self.export_button,self.review_toggle):w.pack_forget()
            footer.columnconfigure(0,weight=1);footer.columnconfigure(1,weight=1);footer.columnconfigure(2,weight=1)
            self.output_label.grid(row=0,column=0,columnspan=3,sticky='ew',pady=(0,6))
            self.review_toggle.grid(row=1,column=0,sticky='e',padx=3);self.export_button.grid(row=1,column=1,padx=3);self.folder_button.grid(row=1,column=2,sticky='w',padx=3)
        else:footer.bind('<Configure>',lambda e:self.output_label.configure(wraplength=max(100,self.output_label.winfo_width()-8)))
        viewport=tk.Frame(root,bg=C['bg']);viewport.pack(fill='both',expand=True);self._viewport=viewport
        self._body_canvas=tk.Canvas(viewport,bg=C['bg'],highlightthickness=0,bd=0)
        self._body_canvas.pack(side='left',fill='both',expand=True)
        self._scrollbar=ttk.Scrollbar(viewport,orient='vertical',command=self._body_canvas.yview)
        self._body_canvas.configure(yscrollcommand=self._scrollbar.set)
        body=tk.Frame(self._body_canvas,bg=C['bg']);self._body=body
        self._body_window=self._body_canvas.create_window(0,0,window=body,anchor='nw',width=self._window_width-52)
        self._body_canvas.bind('<Configure>',self._body_resize)
        body.bind('<Configure>',lambda _:self._body_canvas.configure(scrollregion=self._body_canvas.bbox('all')))
        self.bind('<MouseWheel>',self._scroll_body,add='+')
        label(body,'SOURCE FILES',size=9,color=C['muted'],weight='bold').pack(anchor='w',pady=(0,6))
        drops=tk.Frame(body,bg=C['bg']);drops.pack(fill='x');drops.columnconfigure(0,weight=1,uniform='d');drops.columnconfigure(1,weight=1,uniform='d')
        self.movie_card=DropCard(drops,'movie',self._browse_movie,self._drop);self.movie_card.grid(row=0,column=0,sticky='nsew',padx=(0,6))
        self.subtitle_card=DropCard(drops,'subtitle',self._browse_subtitle,self._drop);self.subtitle_card.grid(row=0,column=1,sticky='nsew',padx=(6,0))
        if HAS_DND:
            for target in (root,body,drops):target.drop_target_register(DND_FILES);target.dnd_bind('<<Drop>>',self._drop)
        timing_panel=Panel(body,padx=19,pady=17);timing_panel.pack(fill='x',pady=(18,16));controls=timing_panel.body
        label(controls,'TIMING PREVIEW',size=9,color=C['accent'],bg=C['panel'],weight='bold').pack(anchor='w')
        top=tk.Frame(controls,bg=C['panel']);top.pack(fill='x',pady=(3,0))
        label(top,'When should subtitles appear?',size=17,bg=C['panel'],weight='bold').pack(side='left')
        self.reset_sliders_button=ttk.Button(top,text='↺  Match speech',command=lambda:self._set_preference(0),style='Secondary.TButton');self.reset_sliders_button.pack(side='right')
        label(controls,'Drag the green example bar to choose your timing before scanning.',size=10,bg=C['panel'],color=C['muted']).pack(anchor='w',pady=(2,9))
        self.preference_canvas=tk.Canvas(controls,height=154,bg=C['canvas'],highlightthickness=0,takefocus=True);self.preference_canvas.pack(fill='x')
        self.preference_canvas.bind('<Configure>',lambda _:self._draw_preference());self.preference_canvas.bind('<Button-1>',self._preference_begin);self.preference_canvas.bind('<B1-Motion>',self._preference_move);self.preference_canvas.bind('<ButtonRelease-1>',self._preference_end);self.preference_canvas.bind('<Motion>',self._preference_hover)
        self.preference_canvas.bind('<Left>',lambda _:self._set_preference(self.start_buffer.get()-STEP));self.preference_canvas.bind('<Right>',lambda _:self._set_preference(self.start_buffer.get()+STEP))
        preference_bottom=tk.Frame(controls,bg=C['panel']);preference_bottom.pack(fill='x',pady=(12,0))
        desc=tk.Frame(preference_bottom,bg=C['panel']);desc.pack(side='left')
        label(desc,'Appearance preference',size=10,bg=C['panel'],weight='bold').pack(anchor='w')
        label(desc,'This is an example. The chosen timing will be applied to detected speech starts.',size=9,bg=C['panel'],color=C['muted']).pack(anchor='w',pady=(3,0))
        self.preference_label=label(preference_bottom,description(self.start_buffer.get()),size=10,bg=C['badge'],color=C['green'],weight='bold',padx=12,pady=8);self.preference_label.pack(side='right')
        if self._window_width<850:
            self.preference_label.pack_forget();self.preference_label.pack(side='bottom',anchor='e',pady=(6,0))
        label(body,'ANALYZE & EXPORT',size=9,color=C['muted'],weight='bold').pack(anchor='w',pady=(0,6))
        analysis_panel=Panel(body,padx=16,pady=16);analysis_panel.pack(fill='x');analysis=analysis_panel.body
        action=tk.Frame(analysis,bg=C['panel']);action.pack(fill='x')
        self.sync=ttk.Button(action,text='⚡  Analyze & sync',style='Primary.TButton',command=self._analyze,state='disabled');self.sync.pack(side='left')
        self.cancel=ttk.Button(action,text='Cancel',style='Secondary.TButton',command=self._stop,state='disabled');self.cancel.pack(side='left',padx=(7,0))
        self.status=label(action,'Drop your movie and subtitle to begin.',size=10,bg=C['panel'],color=C['muted'],anchor='w',justify='left',height=2,wraplength=max(180,self._window_width-360));self.status.pack(side='left',fill='x',expand=True,padx=(13,0))
        progress_row=tk.Frame(analysis,bg=C['panel']);progress_row.pack(fill='x',pady=(13,3))
        self.progress=ttk.Progressbar(progress_row,mode='determinate',maximum=100,length=200);self.progress.pack(side='left',fill='x',expand=True)
        self.progress_pct=label(progress_row,'0%',size=9,bg=C['panel'],color=C['muted'],width=5,anchor='e');self.progress_pct.pack(side='right')
        editor_panel=Panel(analysis,fill=C['card'],outer=C['panel'],padx=13,pady=11);self.editor=editor_panel;editor=editor_panel.body;self._analysis=analysis
        editor_header=tk.Frame(editor,bg=C['card']);editor_header.pack(fill='x')
        title=tk.Frame(editor_header,bg=C['card']);title.pack(side='left')
        label(title,'REVIEW CUES',size=8,color=C['accent'],bg=C['card']).pack(anchor='w')
        label(title,'Timing preview',size=16,bg=C['card'],weight='bold').pack(anchor='w')
        self.next_button=ttk.Button(editor_header,text='Next ›',command=lambda:self._step(1),style='Secondary.TButton',state='disabled');self.next_button.pack(side='right')
        self.prev_button=ttk.Button(editor_header,text='‹ Previous',command=lambda:self._step(-1),style='Secondary.TButton',state='disabled');self.prev_button.pack(side='right',padx=6)
        self.cue_counter=label(editor_header,'No cue selected',size=10,bg=C['canvas'],color=C['accent'],padx=8,pady=5);self.cue_counter.pack(side='right',padx=8)
        text_box=tk.Frame(editor,bg=C['canvas'],padx=9,pady=5);text_box.pack(fill='x',pady=(8,5))
        label(text_box,'CUE TEXT',size=8,color=C['muted'],bg=C['canvas']).pack(side='left')
        self.cue_text=label(text_box,'Analyze the audio to see detected speech and subtitle timing.',size=11,bg=C['canvas'],color=C['muted'],anchor='e',justify='right',height=2,wraplength=max(160,self._window_width-200));self.cue_text.pack(side='right',fill='x',expand=True)
        self.canvas=tk.Canvas(editor,height=178,bg=C['canvas'],highlightthickness=0);self.canvas.pack(fill='x',pady=(4,3))
        self.canvas.bind('<Configure>',lambda _:self._draw());self.canvas.bind('<Button-1>',self._drag_begin);self.canvas.bind('<B1-Motion>',self._drag_move);self.canvas.bind('<ButtonRelease-1>',self._drag_end);self.canvas.bind('<Motion>',self._hover_canvas)
        bottom=tk.Frame(editor,bg=C['card']);bottom.pack(fill='x',pady=(4,0))
        self.preview_info=label(bottom,'Drag the green bar or either edge to adjust a selected line.',size=9,bg=C['card'],color=C['muted'],anchor='w',justify='left',height=2,wraplength=max(130,self._window_width-430));self.preview_info.pack(side='left',fill='x',expand=True)
        self.restore_button=ttk.Button(bottom,text='Restore auto timing',style='Secondary.TButton',command=self._restore_current,state='disabled');self.restore_button.pack(side='right')
        self.changed_button=ttk.Button(bottom,text='Find cue',style='Secondary.TButton',command=self._review,state='disabled');self.changed_button.pack(side='right',padx=6)
        for widget,message in (
            (self.movie_card.browse,'Choose or replace the video file. You can also drag and drop it.'),
            (self.subtitle_card.browse,'Choose or replace an existing SRT or ASS subtitle.'),
            (self.mode_label,'Current speech detection mode. Change it in Settings.'),
            (self.settings_button,'Choose the analysis method, language and timing search limits.'),
            (self.help_button,'Open the complete user guide (F1).'),
            (self.about_button,'View version, privacy information and support tools.'),
            (self.reset_sliders_button,'Reset appearance timing to 0 seconds — match detected speech.'),
            (self.preference_canvas,'Drag the mint bar left for earlier or right for later subtitles. This is an illustrative example.'),
            (self.preference_label,'Current appearance preference relative to detected speech.'),
            (self.sync,'Analyze the selected video and calculate corrected subtitle timing.'),
            (self.cancel,'Request cancellation after the current processing step.'),
            (self.progress,'Current analysis progress. Indeterminate means a step has no known duration.'),
            (self.review_toggle,'Show or hide the actual cue timing editor after analysis.'),
            (self.export_button,'Save corrected subtitles; later updates refresh the same generated output if available.'),
            (self.folder_button,'Open the folder containing the most recent generated subtitle.'),
            (self.prev_button,'Inspect the previous eligible subtitle cue.'),
            (self.next_button,'Inspect the next eligible subtitle cue.'),
            (self.changed_button,'Search by subtitle text or cue number and filter changes.'),
            (self.restore_button,'Remove this cue’s manual edit or keep-original override.'),
            (self.canvas,'Drag the mint bar to move this cue, or drag an edge to adjust its start or end.')):
            tip(widget,message)

    def _body_resize(self,event):
        self._body_canvas.itemconfigure(self._body_window,width=max(1,event.width))
        self._body_canvas.configure(scrollregion=self._body_canvas.bbox('all'))

    def _scroll_body(self,event):
        if self._scrollbar.winfo_ismapped():
            units=-int(event.delta/120) if event.delta else 0
            self._body_canvas.yview_scroll(units,'units')

    def _fit_window(self):
        # At full desktop size use the design's fixed width and natural height.
        # On a short screen scroll only the content; footer stays pinned.
        self._body_canvas.itemconfigure(self._body_window,width=self._window_width-52)
        self.update_idletasks()
        body_height=self._body.winfo_reqheight()
        self._body_canvas.configure(height=body_height)
        self.update_idletasks()
        desired=self._root_panel.winfo_reqheight()
        width,height=layout_size(self.winfo_screenwidth(),self.winfo_screenheight(),desired)
        self.geometry(f'{width}x{height}')
        if height<desired:
            self._scrollbar.pack(side='right',fill='y');self.update_idletasks();self._body_canvas.yview_moveto(1 if self._editor_visible else 0)
        else:
            self._scrollbar.pack_forget();self._body_canvas.yview_moveto(0)
        self.update_idletasks()

    def _draw_preference(self):
        if not hasattr(self,'preference_canvas'):return
        canvas=self.preference_canvas;canvas.delete('all');width=max(560,canvas.winfo_width());height=max(154,canvas.winfo_height());left=156;right=width-18
        x=lambda t:pixel_for_time(t,left,right)
        speech_y=61;subtitle_y=111
        for name,y in (('Speech / sound',speech_y),('Subtitle appears',subtitle_y)):
            canvas.create_text(13,y,text=name,anchor='w',fill=C['muted'],font=font(10,'bold'));round_rect(canvas,left,y-14,right,y+14,5,fill=C['track'],outline='')
        for tick in (-2,-1,0,1,2,3,4):
            tx=x(tick);canvas.create_line(tx,20,tx,height-10,fill=C['grid']);canvas.create_text(tx,12,text='Speech start' if tick==0 else f'{tick:+d}s',fill=C['accent'] if tick==0 else C['muted'],font=font(9,'bold' if tick==0 else 'normal'))
        # Speech onset is fixed at 0; this is an example, not a waveform or scan.
        round_rect(canvas,x(0),speech_y-13,x(EXAMPLE_LENGTH),speech_y+13,4,fill=C['speech'],outline='')
        for k,h in enumerate((5,13,9,17,7,12,4)):
            xx=x(0)+9+k*4;canvas.create_line(xx,speech_y-h/2,xx,speech_y+h/2,fill='#bac7cc',width=1.5)
        canvas.create_text((x(0)+x(EXAMPLE_LENGTH))/2+12,speech_y,text='Actor speaks',fill=C['text'],font=font(10,'bold'))
        offset=self.start_buffer.get();a=x(offset);b=x(offset+EXAMPLE_LENGTH)
        round_rect(canvas,a,subtitle_y-13,b,subtitle_y+13,4,fill=C['green_bg'],outline=C['green'],width=1)
        canvas.create_text((a+b)/2,subtitle_y,text='Subtitle',fill=C['text'],font=font(10,'bold'))
        canvas.create_line(b-9,subtitle_y-6,b-9,subtitle_y+6,fill=C['green']);canvas.create_line(b-6,subtitle_y-6,b-6,subtitle_y+6,fill=C['green'])
        canvas.create_line(x(0),20,x(0),height-10,fill=C['accent'],dash=(4,4))
        self._preference_plot=(left,right);self._preference_bar=(a,b,subtitle_y-17,subtitle_y+17)
    def _set_preference(self,offset,commit=True):
        if self._busy:return
        self.start_buffer.set(snap_offset(offset));self.preference_label.configure(text=description(self.start_buffer.get()));self._draw_preference()
        if commit:self._save_preferences()
        if commit and self._loaded is not None and not self._needs_rescan:
            if self._pending_recalc is not None:self.after_cancel(self._pending_recalc)
            self._pending_recalc=self.after(100,self._recalculate);self._controls()
    def _preference_begin(self,event):
        if self._busy:return
        self.preference_canvas.focus_set();a,b,y0,y1=getattr(self,'_preference_bar',(0,0,0,0));left,right=self._preference_plot
        if not y0<=event.y<=y1:return
        if a-5<=event.x<=b+5:self._preference_drag=(event.x,self.start_buffer.get(),left,right)
        elif left<=event.x<=right:
            self._set_preference(time_for_pixel(event.x,left,right),commit=False);self._preference_drag=(event.x,self.start_buffer.get(),left,right)
    def _preference_move(self,event):
        if not self._preference_drag or self._busy:return
        origin_x,origin_offset,left,right=self._preference_drag
        self._set_preference(offset_for_drag(origin_offset,event.x-origin_x,left,right),commit=False)
    def _preference_end(self,event):
        if self._preference_drag:
            self._preference_drag=None;self._set_preference(self.start_buffer.get(),commit=True)
    def _preference_hover(self,event):
        a,b,y0,y1=getattr(self,'_preference_bar',(0,0,0,0));self.preference_canvas.configure(cursor='fleur' if not self._busy and y0<=event.y<=y1 and a-5<=event.x<=b+5 else '')
    def _toggle_editor(self):
        if not self._results:return
        if self._editor_visible:
            self.editor.pack_forget();self._editor_visible=False;self.review_toggle.configure(text='Review cues');self._fit_window()
        else:
            self.editor.pack(fill='x',pady=(12,0));self._editor_visible=True;self.review_toggle.configure(text='Hide cues');self._fit_window();self._draw()
    def _alignment_options(self)->Options:
        try:offset=float(self.settings['offset'])
        except ValueError:raise ValueError('Manual offset must be a number.')
        if not -3600<=offset<=3600:raise ValueError('Manual offset must be within ±3600 seconds.')
        return Options(max_delay=self.max_delay.get(),max_advance=self.max_advance.get(),start_buffer=self.start_buffer.get(),offset=offset,min_change=.01)
    def _controls(self):
        navigable=bool(self._results and self._preview and not self._busy and not self._needs_rescan)
        ready=navigable and not self._preview_error and self._pending_recalc is None
        self.sync.configure(state='normal' if self.movie and self.subtitle and not self._busy else 'disabled');self.cancel.configure(state='normal' if self._busy else 'disabled')
        self.settings_button.configure(state='disabled' if self._busy else 'normal');self.reset_sliders_button.configure(state='disabled' if self._busy else 'normal')
        for card in(self.movie_card,self.subtitle_card):card.browse.configure(state='disabled' if self._busy else 'normal')
        self.export_button.configure(state='normal' if ready else 'disabled',text='Update export' if self.output and self._output_digest else 'Export subtitle');self.folder_button.configure(state='normal' if self.output and not self._busy else 'disabled')
        self.prev_button.configure(state='normal' if navigable and self._selected>0 else 'disabled');self.next_button.configure(state='normal' if navigable and self._selected<len(self._results)-1 else 'disabled')
        self.restore_button.configure(state='normal' if navigable and (self._selected in self._manual or self._selected in self._reverted) else 'disabled');self.changed_button.configure(state='normal' if navigable else 'disabled');self.review_toggle.configure(state='normal' if navigable or (self._editor_visible and not self._busy) else 'disabled')

    def _browse_movie(self):
        if self._busy:return
        path=filedialog.askopenfilename(title='Choose movie',filetypes=[('Video files',' '.join('*'+ext for ext in sorted(VIDEO_EXTENSIONS))),('All files','*.*')]);
        if path:self._accept([path])
    def _browse_subtitle(self):
        if self._busy:return
        path=filedialog.askopenfilename(title='Choose subtitle',filetypes=[('SRT or ASS','*.srt *.ass')]);
        if path:self._accept([path])
    def _drop(self,event):
        self.movie_card.highlight(False);self.subtitle_card.highlight(False)
        if not self._busy:
            try:paths=list(self.tk.splitlist(event.data))
            except tk.TclError:paths=[event.data]
            self._accept(paths)
        return 'copy'
    def _accept(self,paths):
        movie,subtitle,ignored=classify_files(paths)
        if not movie and not subtitle:self.status.configure(text='Unsupported file. Choose a video or an SRT / ASS subtitle.',fg=C['warn']);return
        changed=bool((movie and movie!=self.movie) or (subtitle and subtitle!=self.subtitle))
        if changed and self._dirty and not messagebox.askyesno('Discard unsaved timing edits?','Changing input files will discard the current preview. Continue?'):return
        if movie:self.movie=movie;self.movie_card.set_path(movie)
        if subtitle:self.subtitle=subtitle;self.subtitle_card.set_path(subtitle)
        if changed:self._clear_preview();self.output=None;self._output_digest=None;self.progress.configure(value=0);self.progress_pct.configure(text='0%')
        self.status.configure(text=('Ready. Set your preferred timing, then Analyze & sync.' if self.movie and self.subtitle else 'Choose the remaining file.')+(' Extra files were ignored.' if ignored else ''),fg=C['muted']);self._controls()
    def _clear_preview(self):
        if self._editor_visible:
            self.editor.pack_forget();self._editor_visible=False;self.review_toggle.configure(text='Review cues');self._fit_window()
        if self._review_window and self._review_window.winfo_exists():self._review_window.destroy()
        if self._pending_recalc is not None:self.after_cancel(self._pending_recalc);self._pending_recalc=None
        self._loaded=None;self._needs_rescan=False;self._scan_config=None;self.document=None;self._results=[];self._preview=[];self._selected=0;self._manual.clear();self._reverted.clear();self._dirty=False;self._preview_error=None;self._constrained=frozenset();self._drag=None
        self.cue_counter.configure(text='No cue selected');self.cue_text.configure(text='Analyze the audio to see detected speech and subtitle timing.',fg=C['muted']);self.output_label.configure(text='Export your corrected SRT or ASS when ready.',fg=C['muted']);self._draw()
    def _settings(self):
        if self._busy:return
        d=Dialog(self,'Settings','Choose how SubtitleSync detects speech and matches subtitles.',width=740)
        values={key:tk.StringVar(master=d,value=value) for key,value in self.settings.items()}
        values['advance']=tk.StringVar(master=d,value=str(self.max_advance.get()))
        values['delay']=tk.StringVar(master=d,value=str(self.max_delay.get()))
        detection=d.card('ANALYSIS METHOD')
        label(detection,'Sync mode',size=12,weight='bold',bg=C['panel']).pack(anchor='w')
        row=tk.Frame(detection,bg=C['panel']);row.pack(fill='x',pady=(8,8));row.columnconfigure(0,weight=1,uniform='mode');row.columnconfigure(1,weight=1,uniform='mode')
        mode_buttons=[]
        for i,(title,mode) in enumerate(zip(('⚡  Fast mode','Detailed mode'),MODES)):
            btn=ttk.Button(row,text=title,style='Secondary.TButton',command=lambda mode=mode:values['mode'].set(mode))
            btn.grid(row=0,column=i,sticky='ew',padx=(0,5) if i==0 else (5,0));mode_buttons.append(btn)
            tip(btn,'Detect speech starts without transcription.' if i==0 else 'Use word timestamps with Faster-Whisper.')
        mode_info=label(detection,'',size=10,color=C['muted'],bg=C['panel'],wraplength=d.content_width-36,justify='left',anchor='w');mode_info.pack(fill='x',pady=(0,12))

        def field(parent,title,key,desc,choices=None,unit=None):
            line=tk.Frame(parent,bg=C['panel']);line.pack(fill='x',pady=(0,11))
            line.columnconfigure(0,weight=1);line.columnconfigure(1,minsize=158)
            explanation=tk.Frame(line,bg=C['panel']);explanation.grid(row=0,column=0,sticky='ew',padx=(0,12))
            label(explanation,title,size=11,weight='bold',bg=C['panel']).pack(anchor='w')
            label(explanation,desc,size=10,color=C['muted'],bg=C['panel'],wraplength=max(100,d.content_width-228),justify='left',anchor='w').pack(fill='x',pady=(3,0))
            control=tk.Frame(line,bg=C['panel']);control.grid(row=0,column=1,sticky='e')
            widget=ttk.Combobox(control,textvariable=values[key],values=choices,state='readonly',width=14,font=font(11)) if choices else ttk.Entry(control,textvariable=values[key],width=12,font=font(11),justify='right')
            widget.pack(side='left')
            if unit:label(control,unit,size=10,color=C['muted'],bg=C['panel']).pack(side='left',padx=(5,0))
            tip(widget,desc)
            return widget

        model=field(detection,'Speech model','model','Detailed only. Tiny is fastest; Base is balanced; Small and Medium use more resources.',MODELS)
        language=field(detection,'Audio language','language','Detailed only. Select the spoken language, e.g. Japanese for Japanese anime. Auto detect is available.',tuple(LANGUAGES))
        timing=d.card('TIMING SEARCH')
        field(timing,'Manual offset','offset','Shift the expected original subtitle timing. Negative = earlier, positive = later. Range: −3600 to +3600. Default 0.',unit='s')
        field(timing,'Max search advance','advance','Search this far BEFORE the expected cue start. Range: 0–15. Default 1.25.',unit='s')
        field(timing,'Max search delay','delay','Search this far AFTER the expected cue start. Range: 0–15. Default 3.',unit='s')
        label(timing,'The green appearance bar is separate from these search limits.',size=10,color=C['accent'],bg=C['panel'],wraplength=d.content_width-36,justify='left',anchor='w').pack(fill='x')
        error=label(d.footer,'',size=9,bg=C['panel'],color=C['warn'],wraplength=d.content_width-300,justify='left',anchor='w')
        def update_mode(*_):
            fast=values['mode'].get()==MODES[0]
            for i,btn in enumerate(mode_buttons):btn.configure(style='Mint.TButton' if i==(0 if fast else 1) else 'Secondary.TButton')
            mode_info.configure(text='Recommended for most films and anime. Language-independent; detects when speech starts.' if fast else 'Uses word timings for finer matching. Slower; downloads the selected model on first use.')
            for widget in (model,language):widget.configure(state='disabled' if fast else 'readonly')
        values['mode'].trace_add('write',update_mode);update_mode()
        def reset():
            defaults=AppSettings()
            for key,value in (('mode',defaults.mode),('model',defaults.model),('language',defaults.language),('offset',defaults.global_offset),('advance',defaults.search_advance),('delay',defaults.search_delay)):
                values[key].set(str(value))
            error.configure(text='Defaults restored. Apply to save.',fg=C['accent'])
        def apply():
            try:saved=validate_form({k:v.get() for k,v in values.items()},self.start_buffer.get())
            except ValueError as exc:error.configure(text=str(exc),fg=C['warn']);return
            old_signature=analysis_signature(self.settings)
            if self._pending_recalc is not None:self.after_cancel(self._pending_recalc);self._pending_recalc=None
            self.max_advance.set(saved.search_advance);self.max_delay.set(saved.search_delay)
            self.settings={'mode':saved.mode,'model':saved.model,'language':saved.language,'offset':str(saved.global_offset)}
            self.mode_label.configure(text='⚡ Fast mode' if saved.mode.startswith('Fast') else 'Detailed mode')
            self._save_preferences();d.close()
            self._needs_rescan=bool(self._loaded and analysis_signature(self.settings)!=(self._scan_config or old_signature))
            if self._needs_rescan:
                self.status.configure(text='Analysis method changed. Click Analyze & sync to apply it.',fg=C['warn']);self.output_label.configure(text='Reanalyze with the new method before exporting.',fg=C['warn']);self._controls()
            elif self._loaded:self._recalculate()
        reset_btn=ttk.Button(d.footer,text='Reset defaults',style='Secondary.TButton',command=reset);reset_btn.pack(side='left');tip(reset_btn,'Restore default settings without saving. Your appearance preference is unchanged.')
        apply_btn=ttk.Button(d.footer,text='Apply',style='Primary.TButton',command=apply);apply_btn.pack(side='right');tip(apply_btn,'Validate and save these settings.')
        cancel_btn=ttk.Button(d.footer,text='Cancel',style='Secondary.TButton',command=d.close);cancel_btn.pack(side='right',padx=7);tip(cancel_btn,'Discard the changes in this dialog.')
        error.pack(side='left',fill='x',expand=True,padx=8)
        d._values=values;d._apply_button=apply_btn;d._mode_buttons=mode_buttons;d._model_widget=model;d._language_widget=language
        return d.show()

    def _analyze(self):
        if self._busy or not self.movie or not self.subtitle:return
        if (self._manual or self._reverted) and not messagebox.askyesno('Reanalyze?','This will replace the current preview and manual timing edits. Continue?'):return
        try:doc=subtitles.read(self.subtitle);self._alignment_options();p=Path(self.movie);stat=p.stat()
        except Exception as e:self._show_error(e);return
        self._clear_preview();self.document=doc;self._scan_started=time.monotonic();self._scan_elapsed=None;self._scan_cached=False;self._cancel=threading.Event();self._busy=True;self._controls();self.progress.configure(mode='indeterminate');self.progress.start(12);self.progress_pct.configure(text='…');self.status.configure(text='Analyzing with your selected timing: '+description(self.start_buffer.get()),fg=C['muted'])
        movie=self.movie;model=self.settings['model'];language=LANGUAGES[self.settings['language']];fast=self.settings['mode'].startswith('Fast');key=(movie,'fast' if fast else 'detailed',model if not fast else '',str(language) if not fast else '',str(stat.st_mtime_ns),str(stat.st_size))
        def worker():
            try:
                if self._cache and self._cache[0]==key:
                    _,words,duration,detected=self._cache;self._queue.put(('progress','Using cached speech timing…',95));self._queue.put(('cached',))
                else:
                    if fast:words,duration,detected=analyze_speech_starts(movie,self._cancel,lambda msg,p:self._queue.put(('progress',msg,p)))
                    else:
                        words,duration,language_code=analyze_video(movie,model,language,self._cancel,lambda msg,p:self._queue.put(('progress',msg,p)));detected='Detailed mode · audio language: '+language_code
                    self._cache=(key,words,duration,detected)
                if self._cancel.is_set():raise Cancelled()
                self._queue.put(('done',words,duration,detected,fast))
            except Cancelled:self._queue.put(('cancelled',))
            except Exception as e:
                try:log=str(record_error(type(e),e,e.__traceback__))
                except OSError:log=None
                self._queue.put(('error',str(e),log))
        threading.Thread(target=worker,daemon=True).start()
    def _stop(self):
        self._cancel.set();self.cancel.configure(state='disabled');self.status.configure(text='Cancelling after the current analysis block…')
    def _poll(self):
        try:
            while True:
                msg=self._queue.get_nowait();kind=msg[0]
                if kind=='progress':
                    if self._cancel.is_set():continue
                    self.status.configure(text=msg[1]);
                    if msg[2] is not None:self.progress.stop();self.progress.configure(mode='determinate',value=msg[2]);self.progress_pct.configure(text=f'{msg[2]:.0f}%')
                elif kind=='cached':
                    self._scan_cached=True
                elif kind=='done':
                    self._scan_elapsed=time.monotonic()-self._scan_started if self._scan_started is not None else None
                    self._busy=False;self._loaded=(msg[1],msg[2],msg[3],msg[4]);self._scan_config=analysis_signature(self.settings);self._needs_rescan=False;self.progress.stop();self.progress.configure(mode='determinate',value=100);self.progress_pct.configure(text='100%');self._recalculate(initial=True)
                else:
                    self._busy=False;self.progress.stop();self.progress.configure(mode='determinate',value=0);self.progress_pct.configure(text='0%');self.status.configure(text='Analysis cancelled.' if kind=='cancelled' else 'Analysis failed.',fg=C['warn']);self._controls()
                    if kind=='error':self._show_error(msg[1],msg[2] if len(msg)>2 else None)
        except queue.Empty:pass
        self.after(100,self._poll)
    def _effective(self):
        return [Result(r.original,self._manual[i],'Manual timing','Manual',r.anchor) if i in self._manual else r for i,r in enumerate(self._results)]
    def _recalculate(self,initial=False):
        self._pending_recalc=None
        if not self._loaded or not self.document or self._busy or self._needs_rescan:return
        try:
            words,duration,detected,fast=self._loaded
            self._results=(align_speech_spans if fast else align)(self.document.cues,words,self._alignment_options(),duration or None)
            if initial:self._selected=next((i for i,r in enumerate(self._results) if r.changed),0)
            self._refresh_preview();self._dirty=True
            duration_text='Cached audio' if self._scan_cached else f'Scan complete in {self._scan_elapsed:.1f} s' if self._scan_elapsed is not None else 'Timing ready'
            self.status.configure(text=f'{duration_text} · {len(self._results):,} cues · {description(self.start_buffer.get())}',fg=C['green'])
        except Exception as e:self._preview_error=str(e);self.status.configure(text='Could not update timing: '+str(e),fg=C['warn'])
        self._controls()
    def _refresh_preview(self):
        precision=2 if self.document and self.document.extension=='.ass' else 3
        safe=resolve_timing(self._effective(),self._reverted,set(self._manual),precision=precision)
        self._preview=safe.cues;self._constrained=safe.adjusted;self._preview_error=None
        self._show_cue()
        changes=sum(abs(a.start-b.start)>.001 or abs(a.end-b.end)>.001 for a,b in zip(self.document.cues,self._preview)) if self.document else 0
        constrained=f' · {len(self._constrained)} constrained' if self._constrained else ''
        protected=f' · {self.document.protected_count} protected' if self.document and self.document.protected_count else ''
        next_action='Update export to save this preview.' if self.output else 'Export to save the current preview.'
        self.output_label.configure(text=f'{changes:,} updated cues{constrained}{protected}\n{next_action}',fg=C['muted'])
    def _show_cue(self):
        if not self._results:return
        self._selected=max(0,min(self._selected,len(self._results)-1));r=self._results[self._selected];cue=self._preview[self._selected]
        self.cue_counter.configure(text=f'{self._selected+1} / {len(self._results):,}')
        clean=re.sub(r'\{[^}]*\}|<[^>]*>','',r.original.text).replace(r'\N',' / ').replace('\n',' / ')
        self.cue_text.configure(text=clean[:220]+('…' if len(clean)>220 else ''),fg=C['text'])
        shift=cue.start-r.original.start;mode='Manual timing' if self._selected in self._manual else 'Original timing' if self._selected in self._reverted else r.status
        if self._selected in self._constrained:mode='Constrained to safe timing'
        self.preview_info.configure(text=f'{mode} · Start {shift:+.2f}s · Duration {cue.duration:.2f}s\nDrag the green bar to move it, or drag either edge.',fg=C['warn'] if self._preview_error else C['muted']);self._draw()
    def _step(self,delta):
        if not self._results or self._busy:return
        self._selected=max(0,min(len(self._results)-1,self._selected+delta));self._show_cue();self._controls()
    def _restore_current(self):
        self._manual.pop(self._selected,None);self._reverted.discard(self._selected);self._dirty=True;self._refresh_preview();self._controls()

    def _draw(self):
        if not hasattr(self,'canvas'):return
        canvas=self.canvas;canvas.delete('all');width=max(340,canvas.winfo_width());height=max(178,canvas.winfo_height());left=146;right=width-15
        rows=[('Speech',.29,C['speech']),('Original',.57,C['original']),('Corrected',.84,C['green'])]
        for title,fraction,color in rows:
            y=height*fraction;canvas.create_text(12,y,text=title,anchor='w',fill=C['muted'],font=font(10,'bold'));round_rect(canvas,left,y-12,right,y+12,4,fill=C['track'],outline='')
        if not self._preview or not self._loaded:
            canvas.create_text((left+right)/2,height*.5,text='Analyze to preview actual timing',fill=C['muted'],font=font(11,'bold'));return
        r=self._results[self._selected];cue=self._preview[self._selected];words,duration,_,fast=self._loaded
        if self._drag:self._time_range=self._drag['range']
        else:self._time_range=window(r.original,cue,self.max_advance.get(),self.max_delay.get(),duration or None)
        span=self._time_range
        def x(t):return max(left,min(right,span.x(t,left,right)))
        for tick in tick_values(span,right-left):
            tx=x(tick);canvas.create_line(tx,24,tx,height-6,fill=C['grid']);canvas.create_text(tx,12,text=format_label(tick),fill=C['muted'],font=font(9),anchor='center')
        speech_y=height*rows[0][1]
        for start,end in visible_spans(words,span):round_rect(canvas,x(start),speech_y-10,max(x(start)+1,x(end)),speech_y+10,3,fill=C['speech'],outline='')
        for value,fraction,color,corrected in ((r.original,rows[1][1],C['original'],False),(cue,rows[2][1],C['green'],True)):
            y=height*fraction;a,b=x(value.start),x(value.end);b=max(a+2,b)
            round_rect(canvas,a,y-12,b,y+12,3,fill=C['green_bg'] if corrected else '#59666e',outline=color,width=1)
            if b-a>95:canvas.create_text((a+b)/2,y,text=f'{format_label(value.start)} – {format_label(value.end)}',font=font(9,'bold'),fill='white')
            if corrected:
                for handle in (a,b):canvas.create_rectangle(handle-3,y-10,handle+3,y+10,fill='white',outline='')
                self._green_rect=(a,y-14,b,y+14);self._plot=(left,right)
        if r.anchor is not None and span.start<=r.anchor<=span.end:
            xx=x(r.anchor);canvas.create_line(xx,24,xx,height-6,fill=C['green'],dash=(3,4))
    def _drag_part(self,x,y):
        if not self._preview or not self._loaded or self._busy or self._preview_error or self._needs_rescan:return None
        a,y1,b,y2=getattr(self,'_green_rect',(0,0,0,0))
        if not y1<=y<=y2:return None
        if abs(x-a)<=8:return 'start'
        if abs(x-b)<=8:return 'end'
        if a<=x<=b:return 'body'
        return None
    def _hover_canvas(self,event):
        part=self._drag_part(event.x,event.y);self.canvas.configure(cursor='sb_h_double_arrow' if part in ('start','end') else 'fleur' if part=='body' else '')
    def _drag_begin(self,event):
        part=self._drag_part(event.x,event.y)
        if not part:return
        cue=self._preview[self._selected];limits=limits_for(self._preview,self.document.cues,self._selected,self._loaded[1] or None)
        self._drag={'part':part,'x':event.x,'cue':cue,'range':self._time_range,'limits':limits,'plot':self._plot,'before':self._manual.get(self._selected),'was_reverted':self._selected in self._reverted}
    def _drag_move(self,event):
        if not self._drag:return
        d=self._drag;delta=(event.x-d['x'])*d['range'].duration/max(1,d['plot'][1]-d['plot'][0]);candidate=drag_interval(d['cue'],delta,d['part'],d['limits'])
        self._manual[self._selected]=candidate;self._reverted.discard(self._selected);self._refresh_preview();self._controls()
    def _drag_end(self,event):
        if not self._drag:return
        d=self._drag;self._drag=None
        if abs(event.x-d['x'])<1:
            if d['before'] is None:self._manual.pop(self._selected,None)
            else:self._manual[self._selected]=d['before']
            if d['was_reverted']:self._reverted.add(self._selected)
        else:self._dirty=True
        self._refresh_preview();self._controls()

    def _review(self):
        if not self._results:return
        if self._review_window and self._review_window.winfo_exists():self._review_window.lift();return
        w=Dialog(self,'Find subtitle cue','Search by subtitle text or cue number, then select a line to edit.',width=930);self._review_window=w;f=w.card()
        label(f,'Search',size=11,weight='bold',bg=C['panel']).pack(anchor='w',pady=(0,6));query=tk.StringVar(master=w);entry=ttk.Entry(f,textvariable=query,font=font(11));entry.pack(fill='x',pady=(0,8));filter_frame=tk.Frame(f,bg=C['panel']);filter_frame.pack(fill='x')
        filter_value=tk.StringVar(master=w,value='All cues');combo=ttk.Combobox(filter_frame,textvariable=filter_value,values=('All cues','Changed cues','Manual edits'),state='readonly',font=font(11));combo.pack(side='left');tip(entry,'Find matching subtitle text or cue number.');tip(combo,'Filter by all subtitles, changed cues or manual edits.')
        table=tk.Frame(f,bg=C['panel']);table.pack(fill='both',expand=True,pady=(10,0));cols=('n','time','shift','text');tree=ttk.Treeview(table,columns=cols,show='headings',selectmode='browse',height=11);scroll=ttk.Scrollbar(table,command=tree.yview);tree.configure(yscrollcommand=scroll.set);scroll.pack(side='right',fill='y');tree.pack(side='left',fill='both',expand=True)
        for key,title,width in zip(cols,('Cue','Original start','Shift','Subtitle'),(50,115,75,max(100,w.content_width-300))):tree.heading(key,text=title);tree.column(key,width=width,stretch=key=='text',minwidth=40)
        def render(*_):
            tree.delete(*tree.get_children());q=query.get().strip().lower()
            for i,(r,c) in enumerate(zip(self._results,self._preview)):
                changed=abs(c.start-r.original.start)>.001 or abs(c.end-r.original.end)>.001
                if filter_value.get()=='Changed cues' and not changed:continue
                if filter_value.get()=='Manual edits' and i not in self._manual:continue
                if q and q not in r.original.text.lower() and q not in str(i+1):continue
                tree.insert('','end',iid=str(i),values=(i+1,srt.format_time(r.original.start),f'{c.start-r.original.start:+.2f}s',r.original.text.replace(r'\N',' / ').replace('\n',' / ')))
        def choose(_=None):
            if tree.selection():self._selected=int(tree.selection()[0]);w.close();self._show_cue();self._controls()
        def keep_original():
            if not tree.selection():return
            i=int(tree.selection()[0]);self._manual.pop(i,None);self._reverted.add(i);self._dirty=True;self._refresh_preview();render()
        query.trace_add('write',render);combo.bind('<<ComboboxSelected>>',render);tree.bind('<Double-1>',choose)
        keep_btn=ttk.Button(w.footer,text='Keep original timing',style='Secondary.TButton',command=keep_original);keep_btn.pack(side='left');tip(keep_btn,'Use the selected cue’s original source timestamps.')
        edit_btn=ttk.Button(w.footer,text='Edit selected cue',style='Primary.TButton',command=choose);edit_btn.pack(side='right');tip(edit_btn,'Open this cue in the timing editor.')
        close_btn=ttk.Button(w.footer,text='Close',style='Secondary.TButton',command=w.close);close_btn.pack(side='right',padx=7);tip(close_btn,'Close the cue search.')
        render();w.show();entry.focus_set();return w
    def _export(self):
        if self._pending_recalc is not None:
            self.after_cancel(self._pending_recalc); self._recalculate()
        if not self._preview or self._preview_error or not self.document or self._needs_rescan:return
        try:
            updated=bool(self.output and self._output_digest and update_exported_subtitle(self.subtitle,self.output,self.document,self._preview,self._output_digest))
            if not updated:self.output=export_new_subtitle(self.movie,self.subtitle,self._preview,self.document)
            self._output_digest=hashlib.sha256(self.output.read_bytes()).hexdigest()
        except Exception as e:
            self._show_error(e);return
        self._dirty=False
        self.output_label.configure(text=('Updated: ' if updated else 'Saved: ')+self.output.name+'\nReload the subtitle in your player.',fg=C['green']);self._controls()
    def _open_folder(self):
        if not self.output:return
        try:
            if sys.platform=='win32':subprocess.Popen(['explorer.exe','/select,',str(self.output)])
            elif sys.platform=='darwin':subprocess.Popen(['open','-R',str(self.output)])
            else:subprocess.Popen(['xdg-open',str(self.output.parent)])
        except OSError as e:messagebox.showerror('Cannot open folder',str(e))
    def _close(self):
        if self._busy and not messagebox.askyesno('Close app?','Analysis is still running. Stop and close?'):return
        if self._dirty and not self._busy and not messagebox.askyesno('Close app?','There are unsaved timing changes. Close without exporting?'):return
        self._save_preferences();self._cancel.set();self.destroy()

def main():SubtitleSyncApp().mainloop()
if __name__=='__main__':main()
