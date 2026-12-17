from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageChops
import numpy as np
from collections import Counter
p=Path("note-assets/1a5d49f3-4ac5-49cc-a1cd-48c014530351/summary-aggregation-scope.png")
old=Image.open(p).convert("RGB");im=old.copy();d=ImageDraw.Draw(im)
for (x,y,X,Y),s in [((1403,407,1529,449),"avg_salary"),((1148,605,1274,647),"qualified_count"),((1275,605,1401,647),"qualified_total")]:
    region=np.array(im.crop((x+7,y+5,X-7,Y-5)))
    bg=Counter(map(tuple,region.reshape(-1,3))).most_common(1)[0][0]
    assert min(bg)>170,bg
    d.rectangle((x+1,y+5,X-2,Y-6),fill=tuple(map(int,bg)))
    clean=np.array(im.crop((x+1,y+5,X-1,Y-5)))
    assert (clean==bg).all()
    size=23
    while size>10:
        f=ImageFont.truetype("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",size,index=2)
        b=f.getbbox(s,anchor="ms")
        if b[2]-b[0]<=X-x-12 and b[3]-b[1]<=Y-y-14:break
        size-=1
    d.text(((x+X)/2-(b[0]+b[2])/2,(y+Y)/2-(b[1]+b[3])/2),s,font=f,fill="#17334F",anchor="ms")
    a=np.array(im.crop((x,y,X,Y)));dark=(a.min(axis=2)<150)&(a.mean(axis=2)<190)
    yy,xx=np.where(dark)
    assert len(xx) and abs((xx.min()+xx.max()+1)/2-(X-x)/2)<=2 and abs((yy.min()+yy.max()+1)/2-(Y-y)/2)<=2,(s,xx.min(),xx.max(),yy.min(),yy.max())
assert ImageChops.difference(im.crop((0,0,1600,194)),old.crop((0,0,1600,194))).getbbox() is None
assert ImageChops.difference(im.crop((0,756,1600,900)),old.crop((0,756,1600,900))).getbbox() is None
im.save(p,optimize=True)
print("Three headers cleared, re-rendered and verified")
