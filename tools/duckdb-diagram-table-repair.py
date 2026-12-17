import json, re, glob, os
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageChops
from xml.etree import ElementTree as ET
from functools import lru_cache

ROOT=Path("note-assets/1a5d49f3-4ac5-49cc-a1cd-48c014530351")
SPEC=json.loads(Path("tools/duckdb-diagram-table-specs.json").read_text())
INK="#17334F"; HEADER="#D5E7F5"; LINE="#C1D6E7"; WHITE="#FFFFFF"; ALT="#F1F7FB"
FONT="/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
BOLD="/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
@lru_cache(None)
def font(size,bold=False):
    return ImageFont.truetype(BOLD if bold else FONT,size,index=2)
def tw(s,f): return f.getlength(s)
def wrap(s,f,w):
    lines=[]
    for part in str(s).split("\n"):
        # Preserve English identifiers and SQL type names; allow natural CJK wrapping.
        tokens=re.findall(r"[A-Za-z0-9_]+|[ \t]+|.",part)
        buf=""
        for token in tokens:
            if buf and tw(buf+token,f)>w:
                if token in "，。、；：！？）】”’" or token in (")","]","}"):
                    buf+=token
                else:
                    lines.append(buf.rstrip());buf=token.lstrip()
            else:buf+=token
        lines.append(buf.rstrip())
    return lines
def label(d,box,s,maxsize=24,bold=False,color=INK,align="center"):
    x,y,w,h=box
    for size in range(maxsize,13,-1):
        f=font(size,bold); ls=wrap(str(s),f,w-14)
        lh=round(size*1.25)
        if len(ls)*lh<=h-6 and all(tw(t,f)<=w-12 for t in ls):break
    else: raise ValueError("Cell overflow: "+str(s))
    if align=="center":
        # Center the actual ink bounds, not the font's nominal baseline.
        bounds=[f.getbbox(t,anchor="ms") for t in ls]
        top=min(j*lh+b[1] for j,b in enumerate(bounds))
        bottom=max(j*lh+b[3] for j,b in enumerate(bounds))
        start=y+h/2-(top+bottom)/2
        assert start+top>=y and start+bottom<=y+h
        for j,(t,b) in enumerate(zip(ls,bounds)):
            xx=x+w/2-(b[0]+b[2])/2
            assert abs((xx+(b[0]+b[2])/2)-(x+w/2))<0.01
            assert xx+b[0]>=x and xx+b[2]<=x+w
            d.text((xx,start+j*lh),t,font=f,fill=color,anchor="ms")
    else:
        for j,t in enumerate(ls):
            xx=x+8 if align=="left" else x+w-8
            d.text((xx,y+h/2+(j-(len(ls)-1)/2)*lh),t,font=f,fill=color,anchor={"left":"lm","right":"rm"}[align])
    return size,ls
def numeric(s):return bool(re.fullmatch(r"[+-]?\d+(?:\.\d+)?",str(s)))
def table(im,box,rows,status=None,maxsize=24):
    x,y,w,h=box;n=len(rows[0]); assert n and all(len(r)==n for r in rows),rows
    d=ImageDraw.Draw(im);rh=min(64,h//len(rows))
    # Column widths are calculated from the actual labels, with a bounded minimum.
    weights=[max(48,min(290,max(tw(str(r[i]),font(maxsize,r is rows[0])) for r in rows)+22)) for i in range(n)]
    if n==1: widths=[w]
    else:
        minw=min(74,w//n); remain=w-minw*n; total=sum(weights)
        widths=[minw+int(remain*a/total) for a in weights];widths[-1]+=w-sum(widths)
    coords=[x]; 
    for cw in widths: coords.append(coords[-1]+cw)
    for i,r in enumerate(rows):
        yy=y+i*rh
        for j,v in enumerate(r):
            fill=HEADER if i==0 else WHITE if i%2 else ALT
            if i and str(v)=="NULL":fill="#FFF1D8"
            d.rectangle((coords[j],yy,coords[j+1],yy+rh),fill=fill,outline=LINE,width=1)
            a="center"
            label(d,(coords[j],yy,widths[j],rh),v,maxsize,i==0,INK,a)
        if i and status and status.get(i):
            c,symbol=status[i]
            d.rectangle((x,yy+1,x+4,yy+rh-1),fill=c)
    return coords,rh
def open_image(p):
    im=Image.open(p).convert("RGB");assert im.size==(1600,900),(p,im.size);return im
def save(im,p,old):
    # Entire header/footer remain bit-identical to the original.
    for b in [(0,0,1600,194),(0,756,1600,900)]:
        assert ImageChops.difference(im.crop(b),old.crop(b)).getbbox() is None,p
    im.save(p,optimize=True)
def panel(im,x,w,title,rows):
    d=ImageDraw.Draw(im)
    d.rounded_rectangle((x,250,x+w,690),radius=25,fill="#F6FAFD",outline=LINE,width=1)
    d.rounded_rectangle((x,250,x+w,328),radius=25,fill="#E1EFF7")
    label(d,(x+14,250,w-28,78),title,28,True,INK,"left")
    table(im,(x+15,350,w-30,320),rows,maxsize=23)
for name,p in SPEC["panels"].items():
    path=ROOT/name; old=open_image(path);im=old.copy()
    d=ImageDraw.Draw(im);d.rectangle((30,238,1570,705),fill=old.getpixel((25,238)))
    if "summary" in name: heads=["① 基础类型","② 时间与检查","③ 复合及其他类型"]
    else:heads=["① 输入数据","② 类型与规则","③ 输出与示意"] if name.startswith("data-types") else ["① 输入数据","② 运算机制","③ 输出结果"]
    for x,w,title,rows in zip([40,555,1080],[480,490,480],heads,p):panel(im,x,w,title,rows)
    save(im,path,old)
for name,parts in SPEC["sql"].items():
    path=ROOT/name;old=open_image(path);im=old.copy();d=ImageDraw.Draw(im)
    # Retain the operation card, arrows, counts, annotations and all original framing.
    for x,w,rows in [(56,478,parts[0]),(991,552,parts[1])]:
        d.rectangle((x,367,x+w,663),fill=old.getpixel((x+5,665)))
        table(im,(x,368,w,292),rows,maxsize=22)
    save(im,path,old)
for name,rows in SPEC["comparison"].items():
    path=ROOT/name;old=open_image(path);im=old.copy();d=ImageDraw.Draw(im)
    y=285 if name.startswith("chapter") else 245
    d.rectangle((39,y-1,1561,675),fill=old.getpixel((20,y)))
    table(im,(60,y,1480,420),rows,maxsize=25);save(im,path,old)
# SVG masters: inspect each for actual header-and-row geometry, not merely labels or colors.
NS="http://www.w3.org/2000/svg";ET.register_namespace("",NS)
def tag(e):return e.tag.rsplit("}",1)[-1]
def num(e,k):return float(e.get(k,"0"))
def near(a,b):return abs(a-b)<2
def txt(e):return "".join(e.itertext()).strip()
def isheader(e):return tag(e)=="rect" and e.get("fill","").upper()=="#EDF4FC" and num(e,"width")>=180 and num(e,"height")>=35
audit=[]; converted=[]
for src in sorted((ROOT/"svg-editable").glob("*.svg.txt")):
    path=ROOT/src.name.replace(".svg.txt",".png")
    root=ET.parse(src).getroot();children=list(root)
    headers=[i for i,e in enumerate(children) if isheader(e)]
    if not headers:audit.append([src.name,"no table header"]);continue
    groups=[];bad=[]
    for idx in headers:
        h=children[idx];x,y,w,hh=[num(h,k) for k in ["x","y","width","height"]]
        rowstarts=[idx];stop=len(children)
        for j in range(idx+1,len(children)):
            e=children[j]
            if tag(e)=="rect":
                if near(num(e,"x"),x) and near(num(e,"width"),w) and num(e,"y")>y and num(e,"y")<y+340 and 40<=num(e,"height")<=75 and not isheader(e):rowstarts.append(j)
                else:stop=j;break
        rows=[]; status={};remove=[]
        for ri,ri0 in enumerate(rowstarts):
            re0=children[ri0]; ry=num(re0,"y");rh=num(re0,"height");end=rowstarts[ri+1] if ri+1<len(rowstarts) else stop
            es=[e for e in children[ri0+1:end] if tag(e)=="text" and ry<=num(e,"y")<=ry+rh+2 and x<=num(e,"x")<=x+w+2]
            cells=[e for e in es if txt(e) not in ("✓","×","✔","✕")]
            cells.sort(key=lambda e:num(e,"x"))
            rows.append([txt(e) for e in cells]);remove.extend([re0]+es)
            marks=[txt(e) for e in es if e not in cells]
            if ri:
                fill=re0.get("fill","").upper()
                if marks:status[ri]=("#D96A75" if any(m in ("×","✕") for m in marks) else "#087F70",marks[0])
                elif fill in ("#FFF4DD","#FFF1D8","#FFF0F1","#FEE8E9"):status[ri]=("#D5A044" if "DD" in fill or "D8" in fill else "#D96A75","")
        if len(rows)<2 or not rows[0] or any(len(r)!=len(rows[0]) for r in rows):
            bad.append({"at":[x,y],"widths":[len(r) for r in rows]});continue
        # Do not overwrite non-table overlays (e.g. arrow labels).
        bottom=max(num(children[i],"y")+num(children[i],"height") for i in rowstarts)
        if bottom>748:bad.append({"at":[x,y],"reason":"outside body"});continue
        groups.append((idx,x,y,w,bottom-y,rows,status,remove))
    if not groups:audit.append([src.name,"unmodified",bad]);continue
    old=open_image(path);im=old.copy();d=ImageDraw.Draw(im)
    for idx,x,y,w,h,rows,status,remove in groups:
        x,y,w,h=map(round,(x,y,w,h))
        d.rectangle((x,y,x+w,y+h),fill=old.getpixel((x+1,max(y-3,195))))
        coords,rh=table(im,(x,y,w,h),rows,status,maxsize=21)
        # SVG vector master uses same grid, text alignment, row status strips and values.
        g=ET.Element("{"+NS+"}g",{"data-table-grid":"v1"})
        for i,row in enumerate(rows):
            yy=y+i*rh
            for j,v in enumerate(row):
                cw=coords[j+1]-coords[j];fill=HEADER if i==0 else WHITE if i%2 else ALT
                if i and v=="NULL":fill="#FFF1D8"
                ET.SubElement(g,"{"+NS+"}rect",{"x":str(coords[j]),"y":str(yy),"width":str(cw),"height":str(rh),"fill":fill,"stroke":LINE,"stroke-width":"1"})
                a="middle"
                xx=(coords[j]+coords[j+1])/2 if a=="middle" else coords[j+1]-8 if a=="end" else coords[j]+8
                # Reuse the measured font and wrapping to ensure exact content in source.
                for size in range(21,13,-1):
                    ls=wrap(v,font(size,i==0),cw-14)
                    if len(ls)*round(size*1.25)<=rh-6 and all(tw(t,font(size,i==0))<=cw-12 for t in ls):break
                bounds=[font(size,i==0).getbbox(s,anchor="ms") for s in ls]
                lh=round(size*1.25)
                top=min(k*lh+b[1] for k,b in enumerate(bounds))
                bottom=max(k*lh+b[3] for k,b in enumerate(bounds))
                start=yy+rh/2-(top+bottom)/2
                for k,s in enumerate(ls):
                    e=ET.SubElement(g,"{"+NS+"}text",{"x":str(xx),"y":str(start+k*lh),"font-size":str(size),"font-family":"Noto Sans CJK SC, sans-serif","font-weight":"700" if i==0 else "400","text-anchor":a,"fill":INK});e.text=s
            if i in status:
                ET.SubElement(g,"{"+NS+"}rect",{"x":str(x),"y":str(yy+1),"width":"4","height":str(rh-2),"fill":status[i][0]})
        pos=list(root).index(remove[0])
        for e in remove:root.remove(e)
        root.insert(pos,g)
    save(im,path,old);ET.ElementTree(root).write(src,encoding="unicode",xml_declaration=False)
    checked=ET.parse(src).getroot()
    for grid in checked.iter("{"+NS+"}g"):
        if grid.get("data-table-grid")=="v1":
            assert all(e.get("text-anchor")=="middle" for e in grid if tag(e)=="text"),src
    converted.append(src.name);audit.append([src.name,"converted",len(groups),bad])
# Existing summary diagrams have genuine cell grids. Preserve geometry, NULL amber and
# semantic comparison/flow graphics; standardize the ordinary green output-table color.
for path in sorted(ROOT.glob("summary-*.png")):
    if path.stem in ("summary-set-operations","summary-sample-filter"):continue
    old=open_image(path);im=old.copy();pix=im.load();changed=0
    for y in range(215,731):
        for x in range(60,1540):
            r,g,b=pix[x,y]
            if g>r+11 and g>b+3 and b>r+5:
                # Muted blue for ordinary output cells, preserving luminance and antialiasing.
                if r>=210:target=(241,247,251)
                elif r>=170:target=(213,231,245)
                else:
                    q=r/170
                    target=(round(23+(213-23)*q),round(51+(231-51)*q),round(79+(245-79)*q))
                pix[x,y]=target;changed+=1
    if path.stem=="summary-join-types":
        d=ImageDraw.Draw(im)
        d.rectangle((62,215,563,246),fill=old.getpixel((61,215)))
        label(d,(65,215,492,31),"共同输入：l(id, name) / r(id, dept)",21,True,INK,"left")
        for yy in range(220,246):
            for xx in range(564,578):
                rr,gg,bb=pix[xx,yy]
                if rr<100 and gg<120 and bb<150:pix[xx,yy]=old.getpixel((61,215))
    if changed:save(im,path,old)
print(json.dumps({"raster_panels":len(SPEC["panels"]),"raster_sql":len(SPEC["sql"]),"raster_comparisons":len(SPEC["comparison"]),"svg_converted":len(converted),"svg_audit":audit},ensure_ascii=False))
