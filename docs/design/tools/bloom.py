"""Draws the MetroBloom marigold: layered petals, exactly symmetric, no linear gradient."""
import sys, numpy as np
from PIL import Image

def oklab_to_srgb(L, a, b):
    l=(L+.3963377774*a+.2158037573*b)**3; m=(L-.1055613458*a-.0638541728*b)**3; s=(L-.0894841775*a-1.291485548*b)**3
    c=np.stack([4.0767416621*l-3.3077115913*m+.2309699292*s,-1.2684380046*l+2.6097574011*m-.3413193965*s,-.0041960863*l-.7034186147*m+1.707614701*s],-1).clip(0,1)
    return np.where(c<=.0031308,12.92*c,1.055*c**(1/2.4)-.055)

def bloom(size, layers=11, petals=16, ss=2):
    n=size*ss; y,x=np.mgrid[0:n,0:n]; x=(x+.5)/n*2-1; y=(y+.5)/n*2-1
    r=np.hypot(x,y); th=np.arctan2(x,-y)
    L=np.zeros_like(r); H=np.zeros_like(r); C=np.zeros_like(r); A=np.zeros_like(r)
    for k in range(layers):                       # outer layer first, inner layers painted over it
        R=.985*(1-k/layers)**.86
        N=petals if k<layers-3 else petals//2
        phase=(k%2)*np.pi/N
        u=np.abs(((th+phase)*N/(2*np.pi)+.5)%1-.5)*2      # 0 at petal centre, 1 at the seam
        edge=R*(1-.17*u**2.6)
        t=(r/edge).clip(0,1); inside=r<edge
        lift=t**5                                          # rim catches light, base falls into shadow
        l=.60+.13*lift-.07*u**4+.012*k/layers
        L=np.where(inside,l,L); H=np.where(inside,39+13*lift,H); C=np.where(inside,.205-.02*lift,C); A=np.where(inside,1,A)
    h=np.deg2rad(H); rgb=oklab_to_srgb(L,C*np.cos(h),C*np.sin(h))
    out=(np.concatenate([rgb,A[...,None]],-1)*255).round().astype('uint8')
    im=Image.fromarray(out,'RGBA').resize((size,size),Image.LANCZOS)
    a=np.asarray(im).astype(int); assert np.abs(a-a[:,::-1]).max()<=3, 'not symmetric'
    return im

if __name__=='__main__':
    bloom(1200).save(sys.argv[1],quality=88,method=5)
