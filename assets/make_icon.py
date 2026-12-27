"""Mint app mark based on the user's SubtitleSync Figma design."""
from pathlib import Path
from PIL import Image,ImageDraw

OUT=Path(__file__).resolve().parent
S=512
im=Image.new('RGBA',(S,S),(0,0,0,0));d=ImageDraw.Draw(im)
d.rounded_rectangle((8,8,504,504),radius=104,fill='#9aeed2',outline='#b7f5e1',width=5)
ink='#245346';light='#4d937d'
# Subtle playhead and speech bars over a subtitle track.
d.rounded_rectangle((116,120,132,355),radius=8,fill=light)
for x,h in [(151,72),(189,112),(227,156),(265,102),(303,60),(341,92),(379,42)]:
    d.rounded_rectangle((x,218-h//2,x+17,218+h//2),radius=8,fill=ink)
d.rounded_rectangle((151,327,397,349),radius=11,fill=ink)
d.rounded_rectangle((151,370,325,386),radius=8,fill=light)
im.save(OUT/'subtitlesync-logo.png')
im.resize((48,48),Image.Resampling.LANCZOS).save(OUT/'subtitlesync-header.png')
im.save(OUT/'subtitlesync.ico',sizes=[(16,16),(24,24),(32,32),(48,48),(64,64),(128,128),(256,256)])
