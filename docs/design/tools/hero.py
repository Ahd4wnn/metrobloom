"""Make the site's hero pictures from the ChatGPT original: solid insides, a soft shadow under each pot, two sizes."""
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
root=Path(__file__).parents[1]; im=Image.open(root/"photos/hero/plants-chatgpt.png").convert("RGBA")
a=np.array(im); a[...,3]=np.clip(a[...,3].astype(int)*255//245,0,255); im=Image.fromarray(a)
s=Image.new("L",im.size); d=ImageDraw.Draw(s)
for x0,x1,y in ((160,265,943),(415,575,960),(680,885,970),(1000,1135,962),(1290,1410,955),(290,395,1002),(1178,1268,999)): d.ellipse((x0-14,y-12,x1+14,y+12),fill=120)
o=Image.new("RGBA",im.size,(60,12,0,0)); o.putalpha(s.filter(ImageFilter.GaussianBlur(9))); o.alpha_composite(im)
for w in (1536,900):
    f=root.parents[1]/f"web/public/photos/hero-{w}.webp"; o.resize((w,round(w*1024/1536)),Image.LANCZOS).save(f,quality=84); print(f.name,f.stat().st_size//1024,"KB")
