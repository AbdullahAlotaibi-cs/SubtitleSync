"""Small native Tk design system for the user's dark mint Figma layout."""
import tkinter as tk

C=dict(bg='#0d0f10',card='#161819',panel='#151718',border='#292c2d',
       text='#f1f3f3',muted='#969c9e',accent='#9aead1',blue='#9aeed2',
       green='#9aead1',green_bg='#20483b',warn='#eccc88',track='#212526',
       speech='#515d67',original='#78858f',canvas='#101213',button='#242728',
       button_hover='#303535',badge='#18362e',grid='#2b3030',disabled='#202323')
FONT='Segoe UI'

def font(size=10,weight='normal'):
    # Pixel sizes keep this fixed layout independent of Tk point/DPI scaling.
    return FONT,-round(size*1.25),weight

def round_rect(canvas,x1,y1,x2,y2,r=7,**kw):
    r=max(0,min(r,(x2-x1)/2,(y2-y1)/2))
    return canvas.create_polygon(
        x1+r,y1,x2-r,y1,x2,y1,x2,y1+r,
        x2,y2-r,x2,y2,x2-r,y2,x1+r,y2,x1,y2,x1,y2-r,
        x1,y1+r,x1,y1,x1+r,y1,smooth=True,splinesteps=12,**kw)

class Panel(tk.Frame):
    """Rounded canvas shell with an ordinary native-widget interior."""
    def __init__(self,parent,fill=None,outer=None,padx=16,pady=12,radius=9,outline=None):
        fill=fill or C['panel'];outer=outer or C['bg']
        super().__init__(parent,bg=outer)
        self._fill=fill;self._outline=outline or C['border'];self._radius=radius
        self.surface=tk.Canvas(self,bg=outer,highlightthickness=0,bd=0)
        self.surface.place(x=0,y=0,relwidth=1,relheight=1)
        self.body=tk.Frame(self,bg=fill);self.body.pack(fill='both',expand=True,padx=padx,pady=pady)
        self.bind('<Configure>',self._paint)
    def _paint(self,event=None):
        self.surface.delete('all')
        round_rect(self.surface,1,1,max(2,self.winfo_width()-1),max(2,self.winfo_height()-1),self._radius,
                   fill=self._fill,outline=self._outline,width=1)
    def outline(self,color):
        self._outline=color;self._paint()

def rounded_image(master,fill,border):
    # Nine-slice ttk background; image generated locally, no Pillow dependency.
    n=20;r=6;image=tk.PhotoImage(master=master,width=n,height=n)
    for y in range(n):
        for x in range(n):
            cx=max(r-.5,min(n-r-.5,x));cy=max(r-.5,min(n-r-.5,y))
            d=((x-cx)**2+(y-cy)**2)**.5
            if d<=r-.5:
                edge=d>r-1.7 or x==0 or y==0 or x==n-1 or y==n-1
                image.put(border if edge else fill,(x,y))
    return image

def button_styles(master,style):
    specs={
        'Primary':(C['blue'],'#b2f6e1','#76d8ba','#142b24','#9aeed2'),
        'Secondary':(C['button'],C['button_hover'],'#343a39',C['text'],'#303434'),
        'Link':(C['button'],C['button_hover'],'#343a39',C['text'],'#303434'),
        'Mint':(C['badge'],'#245140','#1c4739',C['accent'],'#315147'),
    }
    images=[]
    for name,(normal,hover,pressed,fg,border) in specs.items():
        states=[rounded_image(master,v,border if i==0 else v)
                for i,v in enumerate((normal,hover,pressed,C['disabled']))]
        images.extend(states)
        full=name+'.TButton';element=name+'.Rounded'
        style.configure(full,font=font(10,'bold'),background=normal,foreground=fg,padding=(12,7),borderwidth=0)
        style.map(full,foreground=[('disabled','#696f70'),('!disabled',fg)],background=[('disabled',C['disabled']),('active',hover)])
        try:
            style.element_create(element,'image',states[0],('disabled',states[3]),('pressed',states[2]),('active',states[1]),border=7,sticky='nsew')
            style.layout(full,[(element,{'sticky':'nsew','children':[('Button.padding',{'sticky':'nsew','children':[('Button.label',{'sticky':'nsew'})]})]})])
        except tk.TclError:
            # Native Clam theme is an acceptable fallback on unusual Tk builds.
            pass
    return images

def layout_size(screen_width,screen_height,requested_height):
    """Two content-fit fixed layouts; always reserve screen space for window chrome."""
    width=max(560,min(1120,screen_width-48))
    height=max(350,min(requested_height,screen_height-96))
    return width,height
