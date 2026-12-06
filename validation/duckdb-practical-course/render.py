import base64, hashlib, json, sys, subprocess, io, zipfile, csv, datetime
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

here=Path(__file__).resolve().parent
specs=json.loads((here/'diagram-specs.json').read_text(encoding='utf-8'))
fontpath='/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'
boldpath='/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc'
def font(size,bold=False):
    return ImageFont.truetype(boldpath if bold else fontpath,size,index=2)
C={'bg':'#F1F6FA','navy':'#153153','navy2':'#193A5E','navy3':'#1D466F','white':'#F7FAFF','sub':'#9EC9F1','ink':'#132F53','muted':'#53749A','blue':'#165BA5','pale':'#E2F2F7','edge':'#C5DBEC','purple':'#4935A8','purpleBg':'#E0DDF9','purpleEdge':'#C8BFFD','teal':'#008B7D','green':'#DBF1E9'}
def render(spec):
    name,title,sub,tag,a,b,c,note=spec
    im=Image.new('RGB',(1600,900),C['bg']);d=ImageDraw.Draw(im)
    def rr(x,y,w,h,color,outline=None,r=20):
        d.rounded_rectangle((x,y,x+w,y+h),radius=r,fill=color,outline=outline,width=1)
    def tx(s,x,y,w,h,size,color,bold=False,center=False,minsize=16):
        for z in range(size,minsize-1,-1):
            f=font(z,bold);box=d.textbbox((0,0),s,font=f)
            tw,th=box[2]-box[0],box[3]-box[1]
            if tw<=w-8 and th<=h-4:break
        else:raise ValueError(f'{name}: text overflow {s}')
        xx=x+(w-tw)/2-box[0] if center else x-box[0]
        yy=y+(h-th)/2-box[1]
        d.text((xx,yy),s,font=f,fill=color)
        assert xx+box[0]>=x-1 and xx+box[2]<=x+w+1 and yy+box[1]>=y-1 and yy+box[3]<=y+h+1
    d.rectangle((0,0,1600,193),fill=C['navy'])
    for poly,color in [([(0,150),(310,0),(620,0),(220,194),(0,194)],C['navy2']), ([(225,194),(629,0),(1046,0),(642,194)],C['navy2']), ([(645,194),(1050,0),(1140,0),(739,194)],C['navy3']), ([(835,194),(1238,0),(1492,0),(1088,194)],C['navy2'])]:
        d.polygon(poly,fill=color)
    tx(title,54,22,1070,82,54,C['white'],True,minsize=35)
    tx(sub,56,106,1070,54,31,C['sub'],True)
    rr(1140,80,410,66,C['pale'],r=33);tx(tag,1145,80,400,66,28,C['blue'],True,True)
    for x,values,label,fill,ink,edge in [(40,a,'① 输入数据',C['pale'],C['blue'],C['edge']),(560,b,'② 运算机制',C['purpleBg'],C['purple'],C['purpleEdge']),(1080,c,'③ 输出结果',C['green'],C['teal'],C['edge'])]:
        rr(x,248,480,440,C['bg'],edge,24)
        rr(x+1,249,478,78,fill,r=24);tx(label,x+24,257,432,62,29,ink,True)
        n=len(values);gap=9;rh=min(62,(325-(n-1)*gap)//max(n,1))
        for j,v in enumerate(values):
            y=350+j*(rh+gap);rr(x+18,y,444,rh,fill,r=11)
            tx(v,x+28,y+2,424,rh-4,25,ink,False,True,minsize=16)
    rr(40,756,1520,113,C['pale'],'#AEDDE6',24);rr(70,782,64,64,'#C4F0EE',r=32)
    tx('i',70,782,64,64,40,'#007F96',True,True);d.line((154,779,154,845),fill='#B4D3E4',width=2)
    tx('核心认知',180,766,1340,42,26,C['blue'],True);tx(note,180,809,1340,46,24,C['ink'],minsize=19)
    buf=io.BytesIO();im.save(buf,format='PNG',optimize=True);data=buf.getvalue()
    assert Image.open(io.BytesIO(data)).size==(1600,900)
    return name+'.png',data
def emit(name,data):
    h=hashlib.sha256(data).hexdigest();print('ASSET_BEGIN',name,len(data),h,flush=True)
    b=base64.b64encode(data).decode()
    for i in range(0,len(b),4096):print('ASSET_CHUNK',name,i//4096,b[i:i+4096],flush=True)
    print('ASSET_END',name,flush=True)
group=int(sys.argv[1])
for spec in specs[group*5:(group+1)*5]:
    name,data=render(spec);emit(name,data)
if group==0:
    import ast, tempfile
    from openpyxl import Workbook
    # Reuse the verified runner's fixture function, without executing its module.
    tree=ast.parse((here/'run.py').read_text(encoding='utf-8'))
    nodes=[node for node in tree.body if isinstance(node,ast.FunctionDef) and node.name=='fixtures']
    import openpyxl
    env={'csv':csv,'json':json,'openpyxl':openpyxl,'employees':[(1,'Alice','Sales',5000),(2,'Bob','Tech',7000),(3,'Charlie','Sales',6000)],'history':[(i,datetime.date(2026,m,1),v) for i,seq in [(1,[4500,4800,5000]),(2,[6000,6500,7000]),(3,[5500,5800,6000])] for m,v in zip([8,9,10],seq)]}
    exec(compile(ast.Module(body=nodes,type_ignores=[]),'<verified-fixtures>','exec'),env)
    with tempfile.TemporaryDirectory() as t:
        p=Path(t);env['fixtures'](p);buf=io.BytesIO()
        with zipfile.ZipFile(buf,'w',zipfile.ZIP_DEFLATED) as z:
            for f in sorted((p/'fixtures').iterdir()):z.write(f,'fixtures/'+f.name)
            z.writestr('output/','')
            z.write(here/'examples.sql','examples.sql')
            z.write(here/'run.py','run.py')
            z.writestr('README.txt','DuckDB 1.4.3; unzip to a new directory. Run examples.sql in a new in-memory connection; paths are relative to this directory. For isolated regression tests install duckdb==1.4.3 openpyxl==3.1.5 pytz==2025.2, then run python run.py. Do not use a production database.')
        with zipfile.ZipFile(io.BytesIO(buf.getvalue())) as z:assert z.testzip() is None
        emit('practice-fixtures.zip',buf.getvalue())
