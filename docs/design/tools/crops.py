"""Crop the stock photos for the site. tile 2:3, card 4:5, tall = plant only, top leaf to pot base, for true-height pictures."""
from pathlib import Path
from PIL import Image, ImageOps
src=Path(__file__).parents[1]/"photos/pexels"; out=Path(__file__).parents[3]/"web/public/photos"; out.mkdir(exist_ok=True)
tile=dict(big=(6044736,0,290,1400,2390),flowering=(30897108,0,0,1600,2400),fruit=(7816970,10,300,1410,2400),indoor=(8790104,500,0,1211,1067),outdoor=(13572270,420,0,1131,1067))
card=dict(snake=(10467813,0,280,1600,2280),marigold=(15246050,100,350,1500,2100),lemon=(39429283,0,110,1600,2110),areca=(3126442,150,130,1590,1930),rubber=(20649913,0,900,1240,2450),
  fiddle=(6044736,-96,240,1624,2390),bougainvillea=(19457781,160,390,1600,2190),jasmine=(35249115,0,60,1600,2060),monstera=(8790104,460,0,1313,1067),hibiscus=(30897108,0,350,1600,2350),croton=(13572270,380,0,1233,1067),orange=(7816970,30,715,1390,2415))
tall=dict(snake=(10467813,110,0,1240,2250),lemon=(39429283,340,130,1420,2133),fiddle=(6044736,240,260,960,2370),areca=(3126442,400,210,1340,1860),rubber=(20649913,130,930,820,2420),bougainvillea=(19457781,360,470,1440,2080),marigold=(15246050,320,420,1300,1915),orange=(7816970,300,920,1100,2415))
close=dict(snake=(10467813,480,250,1280,1250),lemon=(39429283,480,560,1120,1360),areca=(3126442,560,380,1280,1280),rubber=(20649913,200,960,760,1660),fiddle=(6044736,280,480,920,1280),marigold=(15246050,480,430,1320,1480),
  bougainvillea=(19457781,480,520,1200,1420),jasmine=(35249115,420,880,1220,1880),monstera=(8790104,540,120,1140,870),hibiscus=(30897108,380,820,1340,2020),croton=(13572270,480,200,1080,950),orange=(7816970,440,1200,1000,1900))
def mirror(im,p):
    """Repeat p pixels at the left and right edges, for photos slightly too narrow for the crop."""
    o=Image.new("RGB",(im.width+2*p,im.height)); f=ImageOps.mirror(im)
    o.paste(f.crop((im.width-p,0,im.width,im.height)),(0,0)); o.paste(im,(p,0)); o.paste(f.crop((0,0,p,im.height)),(p+im.width,0)); return o
for kind,w,d in(("tile",640,tile),("card",640,card),("tall",400,tall),("large",1088,card),("close",800,close)):
    for n,(i,*b) in d.items():
        im=Image.open(src/f"{i}.jpg").convert("RGB"); pad=100; im=mirror(im,pad).crop([v+pad if k%2==0 else v for k,v in enumerate(b)]); im.resize((w,round(w*im.height/im.width)),Image.LANCZOS).save(out/f"{kind}-{n}.webp",quality=80)
