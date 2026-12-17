from pathlib import Path
from io import BytesIO
from collections import Counter
from xml.etree import ElementTree as ET
import subprocess,json
import numpy as np
from scipy import ndimage
from PIL import Image, ImageDraw, ImageFont, ImageChops

ROOT=Path("note-assets/1a5d49f3-4ac5-49cc-a1cd-48c014530351")
BASE="4105a1a523e0c114437bc795c9a380e013352bc6"
NS="http://www.w3.org/2000/svg"
ET.register_namespace("",NS)
def load(p):return Image.open(p).convert("RGB")
def original(p):return load(BytesIO(subprocess.check_output(["git","show",BASE+":"+str(p)])))
def most(a):
    return Counter(map(tuple,a.reshape(-1,3))).most_common(1)[0]
def shift(im,box,tol=1):
    x,y,X,Y=box
    a=np.array(im.crop(box)); h,w=a.shape[:2]
    bg,n=most(a)
    if n<h*w*.52 or min(bg)<170:return {"state":"nonuniform"}
    diff=np.max(np.abs(a.astype(np.int16)-np.array(bg,dtype=np.int16)),axis=2)
    yy,xx=np.where(diff>28)
    if not len(xx):return {"state":"blank"}
    l,r,t,b=int(xx.min()),int(xx.max())+1,int(yy.min()),int(yy.max())+1
    if l<1 or r>w-1 or t<1 or b>h-1:return {"state":"edge","ink":[l,t,r,b],"box":box}
    dx=round((w-l-r)/2);dy=round((h-t-b)/2)
    if abs(dx)<=tol and abs(dy)<=tol:return {"state":"centered","dx":dx,"dy":dy}
    # Copy the existing glyph raster, including antialiasing, without recognizing or retyping it.
    l-=1;r+=1;t-=1;b+=1
    if min(l+dx,t+dy)<0 or r+dx>w or b+dy>h:return {"state":"edge"}
    patch=a[t:b,l:r].copy()
    # No other content may be overwritten by the moved text.
    dst=a[t+dy:b+dy,l+dx:r+dx].copy()
    tmp=a.copy();tmp[t:b,l:r]=bg
    if np.any(np.max(np.abs(tmp[t+dy:b+dy,l+dx:r+dx].astype(np.int16)-np.array(bg,dtype=np.int16)),axis=2)>8):return {"state":"collision"}
    tmp[t+dy:b+dy,l+dx:r+dx]=patch
    assert np.array_equal(tmp[t+dy:b+dy,l+dx:r+dx],patch)
    assert abs((l+r)/2+dx-w/2)<=1 and abs((t+b)/2+dy-h/2)<=1
    im.paste(Image.fromarray(tmp),(x,y))
    return {"state":"shifted","dx":dx,"dy":dy}
def center_cell(im,box):
    # The connected-component bounds omit the 3px rounded-cell margin.
    # Restore full row height; median per scanline excludes light rounded edges.
    x,y,X,Y=box; x+=2;X-=2;y-=3;Y+=3
    a=np.array(im.crop((x,y,X,Y))).astype(np.int16);h,w=a.shape[:2]
    bg=np.median(a,axis=1).astype(np.int16)[:,None,:]
    delta=a-bg
    dark=(np.max(np.abs(delta),axis=2)>24)&(a.min(axis=2)<160)&(a.mean(axis=2)<195)
    yy,xx=np.where(dark)
    if not len(xx):return {"state":"blank"}
    l,r,t,b=int(xx.min()),int(xx.max())+1,int(yy.min()),int(yy.max())+1
    if l==0 or r==w or t==0 or b==h:
        return {"state":"edge","ink":[l,t,r,b],"box":box}
    dx=round((w-l-r)/2);dy=round((h-t-b)/2)
    if abs(dx)<=1 and abs(dy)<=1:return {"state":"centered"}
    # Preserve the original glyphs; carry only ink contrast over the row background.
    l=max(0,l-1);r=min(w,r+1);t=max(0,t-1);b=min(h,b+1)
    if l+dx<0 or r+dx>w or t+dy<0 or b+dy>h:return {"state":"edge"}
    patch=delta[t:b,l:r].copy()
    # Remove pale edge noise without touching any cell border.
    patch=np.minimum(patch,0)
    keep=np.max(np.abs(patch),axis=2)>2
    patch[~keep]=0
    out=a.copy();old=out[t:b,l:r];old[keep]=np.broadcast_to(bg[t:b],old.shape)[keep]
    dest=out[t+dy:b+dy,l+dx:r+dx]
    destbg=np.broadcast_to(bg[t+dy:b+dy],dest.shape)
    if np.any((np.max(np.abs(dest-destbg),axis=2)>24)&keep):return {"state":"collision"}
    dest[keep]=np.clip(destbg+patch,0,255)[keep]
    im.paste(Image.fromarray(out.astype(np.uint8)),(x,y))
    return {"state":"shifted","dx":dx,"dy":dy}
def save(im,path,old,header=True):
    assert im.size==old.size==(1600,900)
    if header:assert not ImageChops.difference(im.crop((0,0,1600,194)),old.crop((0,0,1600,194))).getbbox()
    assert not ImageChops.difference(im.crop((0,756,1600,900)),old.crop((0,756,1600,900))).getbbox()
    if ImageChops.difference(im,old).getbbox():im.save(path,optimize=True);return True
    return False
# Exact, visually verified exceptions. Refit only the affected original cell text.
EXACT={
"summary-aggregation-scope.png":{
(1403,407,1529,449):"avg_salary",
(1148,605,1274,647):"qualified_count",
(1275,605,1401,647):"qualified_total"},
"summary-case-choices.png":{
(407,641,901,659):"5000",
(1020,641,1273,659):"5000",
(1275,641,1528,659):"No"}}
def refit_cell(im,box,s,header):
    x,y,X,Y=box;w=X-x;h=Y-y
    # Use the original cell's flat fill and measured ink color.
    crop=np.array(im.crop((x+3,y,X-3,Y))).astype(np.int16)
    bg=np.median(crop,axis=1).astype(np.int16)[:,None,:]
    dark=(crop.min(axis=2)<150)&(crop.mean(axis=2)<190)
    assert dark.any(),(box,s)
    ink=tuple(int(v) for v in np.median(crop[dark],axis=0))
    # Only the text band, bounded by the true cell geometry, is redrawn.
    clean=crop.copy()
    mask=(np.max(np.abs(crop-bg),axis=2)>2)&(crop.mean(axis=2)<bg.mean(axis=2)-2)
    clean[mask]=np.broadcast_to(bg,clean.shape)[mask]
    im.paste(Image.fromarray(clean.astype(np.uint8)),(x+3,y))
    fp="/usr/share/fonts/opentype/noto/NotoSansCJK-"+("Bold" if header else "Regular")+".ttc"
    size=min(23 if header else 19,h+1)
    while size>10:
        f=ImageFont.truetype(fp,size,index=2)
        b=f.getbbox(s,anchor="ms")
        if b[2]-b[0]<=w-12 and b[3]-b[1]<=h-4:break
        size-=1
    assert b[2]-b[0]<=w-10 and b[3]-b[1]<=h-3,(box,s,b)
    xx=(x+X)/2-(b[0]+b[2])/2;yy=(y+Y)/2-(b[1]+b[3])/2
    ImageDraw.Draw(im).text((xx,yy),s,font=f,fill=ink,anchor="ms")
    # Check final ink extents and actual center, including antialiasing.
    a=np.array(im.crop((x+3,y,X-3,Y))).astype(np.int16)
    fg=(a.min(axis=2)<150)&(a.mean(axis=2)<190)
    ry,rx=np.where(fg)
    assert len(rx)>0 and min(rx)>0 and max(rx)<a.shape[1]-1 and min(ry)>0 and max(ry)<h-1,(box,s)
    assert abs((rx.min()+rx.max()+1)/2-(w-6)/2)<=2 and abs((ry.min()+ry.max()+1)/2-h/2)<=2,(box,s)
    return {"state":"refitted"}
report={}
for path in sorted(ROOT.glob("summary-*.png")):
    old=load(path); im=old.copy(); src=np.array(original(path))
    left=60 if path.stem=="summary-join-types" else 340
    region=src[215:735,left:1545]
    colors=Counter(map(tuple,region[::3,::3].reshape(-1,3))).most_common(25)
    boxes=[]
    for color,count in colors:
        if min(color)<175 or max(color)-min(color)>85 or count<12:continue
        mask=(region==color).all(axis=2)
        labs,n=ndimage.label(mask)
        for i,s in enumerate(ndimage.find_objects(labs),1):
            if s is None:continue
            y,x=s;w=x.stop-x.start;h=y.stop-y.start
            if not (28<=w<=535 and 16<=h<=70):continue
            if np.count_nonzero(labs[s]==i)<w*h*.58:continue
            box=(left+x.start,215+y.start,left+x.stop,215+y.stop)
            # Require an actual filled rectangular cell, not an isolated antialias shape.
            if any(abs(box[0]-q[0])<4 and abs(box[1]-q[1])<4 and abs(box[2]-q[2])<4 and abs(box[3]-q[3])<4 for q in boxes):continue
            boxes.append(box)
    stats=Counter(); issues=[]
    for x,y,X,Y in sorted(boxes,key=lambda b:(b[1],b[0])):
        # Rounded corners are outside the inner rectangle; its center equals the cell center.
        pad=3
        result=center_cell(im,(x,y,X,Y))
        if result["state"] not in ("shifted","centered","blank") and (x,y,X,Y) in EXACT.get(path.name,{}):
            result=refit_cell(im,(x,y,X,Y),EXACT[path.name][(x,y,X,Y)],path.name=="summary-aggregation-scope.png")
        stats[result["state"]]+=1
        if result["state"] not in ("shifted","centered","blank","refitted"):issues.append({"box":[x,y,X,Y],**result})
    if not boxes:raise ValueError("No cells found in "+str(path))
    report[path.name]={"cells":len(boxes),"states":dict(stats),"issues":issues,"changed":save(im,path,old)}
# The database/session panels are flow diagrams. Center their data nodes, do not replace them with tables.
fontpath="/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
def font(size):return ImageFont.truetype(fontpath,size,index=2)
donor_temp=load(ROOT/"section-52-create-temp-view.png")
donor_perm=load(ROOT/"section-61-create-view.png")
for src in sorted((ROOT/"svg-editable").glob("section-*.svg.txt")):
    idx=int(src.name.split("-")[1])
    if idx<51 or idx>67:continue
    path=ROOT/src.name.replace(".svg.txt",".png");old=load(path);im=old.copy()
    root=ET.parse(src).getroot();textnodes=list(root.iter("{"+NS+"}text"))
    counts=Counter();updates=0;badge=False
    for t in textnodes:
        x=float(t.get("x","0"));y=float(t.get("y","0"));s=t.text or ""
        if y==467 and x in (253,661,1069):
            result=shift(im,(int(x-145),416,int(x+145),507),tol=1)
            if result["state"]=="edge":
                # Long node labels already have exact text in the SVG source.
                # Copy the identical empty card background from a short-label peer.
                donor=donor_temp if idx<=59 else donor_perm
                left=int(x-166);right=int(x+161)
                im.paste(donor.crop((left,435,right,474)),(left,435))
                bg=im.getpixel((int(x),425))
                ImageDraw.Draw(im).rectangle((int(x-145),440,int(x+145),473),fill=bg)
                size=25
                while size>14 and font(size).getlength(s)>270:size-=1
                f=font(size);b=f.getbbox(s,anchor="ms");base=461.5-(b[1]+b[3])/2
                assert b[2]-b[0]<=276
                ImageDraw.Draw(im).text((x-(b[0]+b[2])/2,base),s,font=f,fill=t.get("fill"),anchor="ms")
                t.set("font-size",str(size));t.set("y",str(base));updates+=1
                result={"state":"refitted"}
            counts[result["state"]]+=1
            if result["state"]=="shifted":
                t.set("x",str(x+result["dx"]));t.set("y",str(y+result["dy"]));updates+=1
        elif x==1310 and y==123:
            f=font(28)
            if f.getlength(s)>292:
                # The underlying decorative header is identical within each family.
                # Take its intact badge background from a short-label peer, not a regenerated header.
                donor=donor_temp if idx<=59 else donor_perm
                im.paste(donor.crop((1040,91,1575,136)),(1040,91))
                draw=ImageDraw.Draw(im)
                bg=donor.getpixel((1310,93))
                draw.rectangle((1167,95,1453,131),fill=bg)
                size=28
                while size>14 and font(size).getlength(s)>284:size-=1
                f=font(size); b=f.getbbox(s,anchor="ms")
                assert b[2]-b[0]<=290 and b[3]-b[1]<=45
                baseline=113-(b[1]+b[3])/2
                draw.text((1310-(b[0]+b[2])/2,baseline),s,font=f,fill=t.get("fill"),anchor="ms")
                t.set("font-size",str(size));t.set("y",str(baseline));updates+=1;badge=True
    modified=save(im,path,old,header=not badge)
    if updates:
        ET.ElementTree(root).write(src,encoding="unicode",xml_declaration=False)
        ET.parse(src)
    report[path.name]={"nodes":dict(counts),"badge":badge,"changed":modified,"svg_updates":updates}
print("RESIDUAL_AUDIT "+json.dumps(report,ensure_ascii=False))
assert not any(r.get("issues") for r in report.values()),"Unresolved cell issues"
print("RESIDUAL_SUMMARY "+json.dumps({"summary_images":sum(n.startswith("summary-") for n in report),"flow_images":sum(n.startswith("section-") for n in report),"changed_images":sum(r["changed"] for r in report.values()),"cells":sum(r.get("cells",0) for r in report.values()),"shifted_cells":sum(r.get("states",{}).get("shifted",0) for r in report.values()),"summary_issues":sum(len(r.get("issues",[])) for r in report.values()),"badges":sum(r.get("badge",False) for r in report.values())}))
