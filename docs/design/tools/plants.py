"""Draws temporary, mirror-symmetric plant figures (400x464). Real product photos replace them."""
import math, sys, pathlib
G=['#0E4A2E','#17613D','#23794E','#348F60']; POT='#E4E6E6'; POT2='#CFD3D3'
def leaf(x,y,ang,ln,w,f,belly=.45):
    a=math.radians(ang); ux,uy=math.sin(a),-math.cos(a); nx,ny=-uy,ux
    p=lambda t,s:(x+ux*ln*t+nx*w*s, y+uy*ln*t+ny*w*s)
    c=lambda *q:' '.join(f'{v:.1f}' for pt in q for v in pt)
    tip=p(1,0)
    return f'<path fill="{f}" d="M{x:.1f} {y:.1f}C{c(p(belly*.35,.62),p(belly+.2,.62),tip)}C{c(p(belly+.2,-.62),p(belly*.35,-.62),(x,y))}Z"/>'
def stem(x,y,ang,ln,f,w=4):
    a=math.radians(ang); return f'<path stroke="{f}" stroke-width="{w}" stroke-linecap="round" fill="none" d="M{x} {y}Q{x+math.sin(a)*ln*.2:.1f} {y-ln*.6:.1f} {x+math.sin(a)*ln:.1f} {y-math.cos(a)*ln:.1f}"/>'
def mir(s): return s+f'<g transform="translate(400 0) scale(-1 1)">{s}</g>'
def pot(w=132,h=104,y=360):
    x=200-w/2; i=14
    return f'<path fill="{POT}" d="M{x} {y}H{x+w}L{x+w-i} {y+h}H{x+i}Z"/><path fill="{POT2}" d="M{x} {y}H{x+w}L{x+w-2.2} {y+16}H{x+2.2}Z"/>'
def snake():
    s=''
    for a,l,f in [(24,190,0),(15,250,1),(7,300,2)]: s+=mir(leaf(200+a*1.1,366,a,l,44,G[f],.5))
    return s+leaf(200,366,0,336,46,G[3],.5)
def monstera():
    s=''
    for a,l,f,z in [(66,150,0,104),(38,215,1,116)]:
        r=math.radians(a); ex,ey=200+math.sin(r)*l*.62,360-math.cos(r)*l*.62
        s+=mir(stem(200,364,a,l*.66,G[0])+split(ex,ey,a,z*1.18,z,G[f]))
    return s+stem(200,364,0,130,G[0])+split(200,240,0,170,146,G[2])
def split(x,y,ang,ln,w,f):
    """Monstera leaf: heart outline with narrow slits cut in from the edge."""
    hw=lambda t: w/2*math.sin(math.pi*t**.62)**.8 if 0<t<1 else 0
    slits=[.3,.46,.62,.77]; pts=[]; t=.02
    while t<.995:
        hit=next((q for q in slits if q<=t<q+.02),None)
        if hit:
            pts+= [(hw(hit),-ln*hit),(hw(hit)*.36,-ln*(hit-.07)),(hw(hit+.045),-ln*(hit+.045))]; t=hit+.05
        else: pts.append((hw(t),-ln*t)); t+=.02
    d=f'M0 {-ln*.06:.1f}'+''.join(f'L{p:.1f} {q:.1f}' for p,q in pts)+f'L0 {-ln:.1f}'+''.join(f'L{-p:.1f} {q:.1f}' for p,q in reversed(pts))+'Z'
    return f'<path transform="translate({x:.1f} {y:.1f}) rotate({ang})" fill="{f}" stroke="{f}" stroke-width="3" stroke-linejoin="round" d="{d}"/>'
def frond(a,l,f,k0,k1,step,ll,lw,spread,sw):
    r=math.radians(a); g=stem(200,364,a,l,G[f],sw)
    for k in range(k0,k1+1):
        t=k/k1; bx=200+math.sin(r)*l*(.4*t*(1-t)+t*t); by=364-(1.2*t*(1-t)*l+math.cos(r)*l*t*t)
        dx=.4*(1-2*t)+2*t; tang=math.degrees(math.atan2(math.sin(r)*dx,1.2*(1-2*t)+2*math.cos(r)*t))
        size=ll*(1-.45*abs(t-.55)/.55)
        for sd in ((0,) if k==k1 else (-1,1)): g+=leaf(bx,by,tang+sd*spread,size,lw,G[f],.5)
    return g
def areca(): return ''.join(mir(frond(a,l,f,5,15,1,58,8,40,3)) for a,l,f in [(47,215,0),(27,270,1),(8,310,2)])
def zz(): return ''.join(mir(frond(a,l,f,2,7,1,50,26,50,6)) for a,l,f in [(42,205,0),(14,300,2)])
def lily():
    s=''
    for a,l,f in [(68,170,0),(44,215,1),(21,235,2)]: s+=mir(leaf(200,368,a,l,62,G[f],.6))
    s+=leaf(200,368,0,225,62,G[3],.6)
    fl=stem(200,360,14,262,G[1],4)+leaf(262,128,10,84,46,'#FFFFFF',.45).replace('/>',' stroke="#C9CECE" stroke-width="1.5"/>')
    return mir(fl)+s
def rubber():
    s=stem(200,364,0,290,G[0],7)
    for y,a,l,f in [(318,74,140,0),(262,62,146,1),(204,50,138,2),(150,34,116,3)]: s+=mir(leaf(200,y,a,l,66,G[f],.55))
    return s+leaf(200,110,0,92,40,G[3],.5)
# --- Fruit trees, flowering, outdoor and big plants ---
RED='#C2312B'; PINK='#C93A78'; SUN='#FFB31A'; ORANGE='#FF5500'
def tuft(x,y,r,w,rings=((12,1,0),(10,.8,1),(8,.58,2),(5,.36,3)),up=0):
    """A round head of leaves, dark outside and light inside."""
    return ''.join(leaf(x,y,360/n*k+(180/n if i%2 else 0)+up,r*z,w*(.6+.4*z),G[f],.55) for i,(n,z,f) in enumerate(rings) for k in range(n))
def dot(x,y,r,f,x2=''): return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="{f}"{x2}/>'
def flower(x,y,r,f,n=5,w=.8,eye=SUN,edge=''):
    return ''.join(leaf(x,y,360/n*k,r,r*w,f,.6).replace('/>',edge+'/>') for k in range(n))+dot(x,y,r*.2,eye)
def tree(fruit):
    trunk=f'<path fill="#6B4A33" d="M192 366L195 210H205L208 366Z"/>'+mir(stem(200,300,-48,110,'#6B4A33',8))
    return trunk+mir(tuft(118,196,92,44))+tuft(200,112,108,50)+fruit
def mango():
    f=lambda x,y,a=0: stem(x,y-22,0,14,G[0],3)+f'<path transform="translate({x} {y}) rotate({a})" fill="{SUN}" d="M0 -24C18 -24 24 -4 18 12C12 28 -12 28 -18 10C-23 -6 -16 -24 0 -24Z"/><path transform="translate({x} {y}) rotate({a})" fill="{ORANGE}" d="M0 -24C18 -24 24 -4 18 12C15 20 9 24 3 24C12 8 10 -12 0 -24Z"/>'
    return tree(mir(f(96,250,8)+f(150,226,-6))+f(200,190))
def lemon():
    f=lambda x,y: f'<path fill="#FFD23F" d="M{x} {y-23}C{x+4} {y-18} {x+17} {y-14} {x+17} {y+1}C{x+17} {y+15} {x+5} {y+17} {x} {y+23}C{x-5} {y+17} {x-17} {y+15} {x-17} {y+1}C{x-17} {y-14} {x-4} {y-18} {x} {y-23}Z"/>'
    return tree(mir(f(78,206)+f(126,250)+f(150,150))+f(200,82)+f(200,186))
def pomegranate():
    f=lambda x,y,r=21: f'<path fill="{RED}" d="M{x-8} {y+r+9}L{x-5} {y+r-4}H{x+5}L{x+8} {y+r+9}L{x+3} {y+r+4}L{x} {y+r+10}L{x-3} {y+r+4}Z"/>'+dot(x,y,r,RED)
    return tree(mir(f(98,232)+f(152,176,18))+f(200,204))
def bush(n=5):
    s=''
    for a,l,f in [(64,190,0),(42,236,0),(22,268,1),(54,150,1),(30,190,2),(10,232,2)]:
        r=math.radians(a); s+=mir(stem(200,366,a,l*.8,G[0],5)+tuft(200+math.sin(r)*l*.86,366-math.cos(r)*l*.86,58,30,((7,1,f),(5,.62,min(3,f+1)))))
    return s
def hibiscus():
    f=lambda x,y,r: flower(x,y,r,RED,5,.95,'#8E1F1B')+stem(x,y,0,r*.8,SUN,5)+dot(x,y-r*.8,5,SUN)
    return bush()+mir(f(92,214,44)+f(146,296,34))+f(200,134,50)
def marigold():
    def f(x,y,r): return ''.join(flower(x,y,r*z,c,n,.62,c) for z,c,n in [(1,'#E04A00',12),(.78,ORANGE,11),(.54,'#FF8A1F',9),(.32,SUN,7)])
    return bush()+mir(f(88,232,40)+f(140,160,38)+f(150,300,32))+f(200,232,44)+f(200,110,38)
def bougainvillea():
    f=lambda x,y,r=24: flower(x,y,r,PINK,3,1.05,'#FFF6DF')
    s=''
    for a,l in [(58,290),(34,300),(12,316)]:
        r=math.radians(a); g=stem(200,366,a,l,'#6B4A33',5)
        for k in range(3,11):
            t=k/10; bx=200+math.sin(r)*l*(.4*t*(1-t)+t*t); by=366-(1.2*t*(1-t)*l+math.cos(r)*l*t*t)
            g+=leaf(bx,by,a-58,38,22,G[1])+leaf(bx,by,a+58,38,22,G[2])
        for k in range(5,11):
            t=k/10; bx=200+math.sin(r)*l*(.4*t*(1-t)+t*t); by=366-(1.2*t*(1-t)*l+math.cos(r)*l*t*t)
            g+=f(bx+(9 if k%2 else -9),by)
        s+=mir(g)
    return s
def jasmine():
    e=' stroke="#C9CECE" stroke-width="1.5"'
    f=lambda x,y,r=22: flower(x,y,r,'#FFFFFF',5,.6,SUN,e)
    return bush()+mir(f(70,250)+f(104,186)+f(152,250)+f(146,128)+f(122,308,19))+f(200,190)+f(200,96)+f(200,300,20)
def fiddle():
    def l(x,y,a,n,w,f): return leaf(x,y,a,n,w,G[f],.95)
    s=f'<path fill="#6B4A33" d="M194 366L197 90H203L206 366Z"/>'
    for y,a,n,f in [(292,84,118,0),(252,66,126,0),(206,76,128,1),(162,54,124,1),(122,62,112,2),(92,34,98,2)]: s+=mir(l(200,y,a,n,78,f))
    return s+l(200,96,0,92,60,3)
def strelitzia():
    s=''
    for a,n,f in [(52,300,0),(30,336,1),(11,352,2)]:
        r=math.radians(a); q=.52; s+=mir(stem(200,366,a,n*q,G[0],7)+leaf(200+math.sin(r)*n*q*.98,366-math.cos(r)*n*q*.98,a,n*.52,84,G[f],.5))
    fl=stem(200,366,26,176,G[1],6)
    x,y=277,208
    fl+=leaf(x,y,72,60,16,G[0])+leaf(x+4,y-2,-8,56,18,ORANGE)+leaf(x+6,y-2,18,58,18,ORANGE)+leaf(x+8,y-2,42,54,16,SUN)+leaf(x+6,y-2,30,40,9,'#2F4BA0')
    return s+mir(fl)
def croton():
    s=''
    for a,n,c,d in [(74,170,G[0],RED),(56,210,G[0],ORANGE),(38,246,G[1],SUN),(20,276,RED,SUN),(48,150,ORANGE,SUN),(28,184,G[2],SUN)]:
        s+=mir(leaf(200,366,a,n,50,c,.6)+leaf(200,366,a,n*.9,14,d,.6))
    return s+leaf(200,366,0,300,52,G[2],.6)+leaf(200,366,0,268,15,SUN,.6)
def bamboo():
    s=''
    for x,h,f in [(140,268,0),(170,318,1)]:
        g=f'<path stroke="{G[f+1]}" stroke-width="12" d="M{x} 366V{366-h}"/>'+''.join(f'<path stroke="{G[0]}" stroke-width="3" d="M{x-8} {366-k}H{x+8}"/>' for k in range(50,h,54))
        for k in range(104,h+1,54): g+=''.join(leaf(x,366-k,b,m,18,G[c]) for b,m,c in [(-78,70,0),(-52,82,1),(-24,70,2),(40,58,1)])
        s+=mir(g)
    return s+f'<path stroke="{G[3]}" stroke-width="12" d="M200 366V28"/>'+''.join(f'<path stroke="{G[1]}" stroke-width="3" d="M192 {366-k}H208"/>' for k in range(50,338,54))+leaf(200,40,-30,64,18,G[2])+leaf(200,40,30,64,18,G[2])+leaf(200,36,0,34,14,G[3])
out=pathlib.Path(sys.argv[1]); out.mkdir(parents=True,exist_ok=True)
FIT=dict(bougainvillea=.7,monstera=.9,strelitzia=.8,fiddle=.9,bamboo=.92,hibiscus=.95,jasmine=.95,marigold=.95)  # keep every plant inside the shared frame
for n,fn in dict(snake=snake,monstera=monstera,areca=areca,zz=zz,lily=lily,rubber=rubber,mango=mango,lemon=lemon,pomegranate=pomegranate,hibiscus=hibiscus,marigold=marigold,
    bougainvillea=bougainvillea,jasmine=jasmine,fiddle=fiddle,strelitzia=strelitzia,croton=croton,bamboo=bamboo).items():
    (out/f'{n}.svg').write_text(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 464"><g transform="translate({200-200*FIT.get(n,1):.1f} {366-366*FIT.get(n,1):.1f}) scale({FIT.get(n,1)})">{fn()}</g>{pot()}</svg>',encoding='utf-8')
