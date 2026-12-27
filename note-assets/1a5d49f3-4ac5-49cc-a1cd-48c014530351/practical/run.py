import csv, json, re, tempfile, os, math, datetime
from pathlib import Path
import duckdb, openpyxl
source=Path(__file__).with_name("examples.sql").read_text(encoding="utf-8")
parts=re.split(r"^-- ([A-I]\d{2})[^\n]*\n",source,flags=re.M)
setup=parts[0]
cases=dict(zip(parts[1::2],parts[2::2]))
assert len(cases)==126
employees=[(1,"Alice","Sales",5000),(2,"Bob","Tech",7000),(3,"Charlie","Sales",6000)]
history=[(i,datetime.date(2026,m,1),s) for i,series in [(1,[4500,4800,5000]),(2,[6000,6500,7000]),(3,[5500,5800,6000])] for m,s in zip([8,9,10],series)]
def fixtures(p):
    (p/"fixtures").mkdir();(p/"output").mkdir()
    def wr(n,h,rows):
        with (p/"fixtures"/n).open("w",newline="",encoding="utf-8") as f:
            w=csv.writer(f);w.writerow(h);w.writerows(rows)
    wr("employees.csv",["id","name","dept","salary"],employees)
    wr("employees_bad.csv",["id","name","dept","salary"],employees+[(4,"David","Tech","N/A")])
    wr("employees_dirty.csv",["id","raw_name","dept","raw_salary","raw_checkin","email","employee_code"],[(1," Alice ","Sales","5000","01/10/2026 09:00:00","alice@example.com","00001"),(2,"Bob","Tech","7000","05/10/2026 09:15:00","bob@example.com","00002"),(3,"Charlie","Sales","6000","10/10/2026 08:45:00","charlie@example.com","00003"),(4,"David","Tech","N/A","invalid",None,"00004")])
    for m in (8,9,10):wr(f"salary_{m:02}.csv",["id","pay_month","salary"],[r for r in history if r[1].month==m])
    (p/"fixtures/employees.json").write_text(json.dumps([dict(zip(["id","name","dept","salary"],r)) for r in employees]))
    b=openpyxl.Workbook(); w=b.active;w.title="Employees";w.append(["id","name","dept","salary"])
    for r in employees:w.append(r)
    w=b.create_sheet("SalaryHistory");w.append(["id","pay_month","salary"])
    for r in history:w.append(r)
    b.save(p/"fixtures/employees.xlsx")
def verify(c,con,outputs):
    rows=lambda i=-1: outputs[i]["rows"]
    def col(j,i=-1):return [r[j] for r in rows(i)]
    if c=="A01": assert rows()[0]==[2026,10,5,9,15,32]
    elif c=="A04":assert rows()[0][1]==rows()[0][2] and rows()[0][0]==rows()[0][1].date()
    elif c=="A03": assert [r[1:] for r in rows()]==[[4,4,4,40],[1,1,4,41],[6,6,4,41]]
    elif c=="A11":assert rows()[0][:2]==[1,0]
    elif c=="A12":assert math.isclose(float(rows()[0][1]),5430) and math.isclose(float(rows()[0][2]),90.5)
    elif c=="A16":assert col(0,0)==[103,104]
    elif c=="A17":assert col(1)==[1,0,0,0,1]
    elif c=="A18":assert col(3)==[53,1] and col(4)==[202653,202701]
    elif c=="E01":assert rows()[0]==[9,3]
    elif c=="E02":assert math.isclose(float(rows()[0][0]),2270/18000,rel_tol=1e-8)
    elif c=="E06":assert all(math.isclose(float(a),b) for a,b in zip(rows()[0][0],[6000,6800,6900,6980])) and rows()[0][1]==7000
    elif c=="F09":assert rows()[-1][3]==150
    elif c=="F10":assert rows()[-1][3]==200
    elif c=="F13":assert col(3)==[1100,1300,1250,1550,1450]
    elif c=="F14":assert col(4)[:5]==[1,1,1,2,2]
    elif c=="G06":assert len(rows())==6
    elif c=="G08":assert col(3)==[500,1050,None]
    elif c=="G14":assert col(1)==[[],[6000,6500,7000],[6000]]
    elif c in ("H01","H07"):assert [tuple(r) for r in sorted(rows())]==employees
    elif c=="H02":assert len(rows())==9 and sum(r[2] for r in rows())==51100
    elif c=="H03":assert [tuple(r) for r in sorted(rows())]==employees[:2]
    elif c=="H04":assert sorted(col(1,0))==["00001","00002","00003","00004"] and set(col(2,0))=={"VARCHAR"} and all(isinstance(v,str) for r in rows() for v in r)
    elif c=="H05":assert len(rows())==9 and sum(r[2] for r in rows())==51100
    elif c=="H06":assert len(rows())==3 and col(1)==[3,3,3]
    elif c in ("H08","H09"):
        assert rows()[0][0]==3
        fmt="read_csv('output/employees.csv',header=true)" if c=="H08" else "read_xlsx('output/employees.xlsx',header=true)"
        assert con.execute("SELECT id,name,dept,salary FROM "+fmt+" ORDER BY id").fetchall()==employees
    elif c=="H10":assert rows()[0]==[9,51100];assert con.execute("SELECT id,pay_month,salary FROM read_parquet('output/salary_history.parquet') ORDER BY id,pay_month").fetchall()==history
    elif c=="H11":assert sorted(map(tuple,rows(0)))==employees and len(rows())>=1 and "David" in str(rows())
    elif c=="H12":assert col(0,0)==["id","name","dept","salary"] and any(r[0]=="salary" for r in rows())
    elif c=="I01":assert sorted(map(tuple,rows()))==employees+[(4,"David","Tech",None)]
    elif c=="I02":assert col(3)==[5500,7000,6000]
    elif c=="I03":assert col(0)==[1,3]
    elif c=="I04":assert len(rows(2))==5 and len(rows())==4 and con.execute("SELECT count(*) FROM demo_mut_alter").fetchone()[0]==3
    elif c=="I05":assert col(3)==[5200,7000,6000,None]
    elif c=="I06":assert col(3)==[5300,7000,6000,None]
    elif c=="I07":assert len(rows())==6 and col(2)==[5000,5500,7000,7500,6000,6500]
    elif c=="I08":assert rows(4)[0][0]==5000 and rows()[-1][0]==5100
    elif c=="I09":
        assert rows()[0][0]==3
        for q in ["(1,'00999','Duplicate',5000)","(4,'00004','David',-1)","(4,NULL,'David',5000)","(4,'00001','Duplicate code',5000)"]:
            try:con.execute("INSERT INTO demo_mut_constraints VALUES "+q)
            except duckdb.ConstraintException:pass
            else:raise AssertionError("missing constraint failure "+q)
        assert con.execute("SELECT count(*) FROM demo_mut_constraints").fetchone()[0]==3
    elif c=="I10":
        assert rows(2)[0][0]==0
        try:con.execute("SELECT * FROM demo_mut_drop")
        except duckdb.CatalogException:pass
        else:raise AssertionError("DROP did not remove table")

    elif c=="A02": assert rows()==[[n,2026,10,0] for n in ("Alice","Bob","Charlie")]
    elif c=="A05": assert [(r[0],str(r[1]),str(r[2])) for r in rows()]==[("Alice","2026-10-01","09:00:00"),("Bob","2026-10-05","09:15:00"),("Charlie","2026-10-10","08:45:00")]
    elif c=="A06": assert rows()==[["Alice","2026-10","09:00:00"],["Bob","2026-10","09:15:00"],["Charlie","2026-10","08:45:00"]]
    elif c=="A07": assert [str(r[2]) if r[2] is not None else None for r in rows(0)]==["2026-10-01 09:00:00","2026-10-05 09:15:00","2026-10-10 08:45:00",None] and str(rows()[0][0])=="2026-10-05 09:15:00"
    elif c=="A08": assert str(rows(0)[0][0])[:10]=="2026-10-01" and rows(0)[0][1]==3 and [str(v) for v in col(1)]==["2026-10-01 09:00:00","2026-10-05 09:00:00","2026-10-10 08:00:00"]
    elif c=="A09": assert len(rows())==3 and all(str(r[1])=="2026-10-01" and str(r[2])=="2026-10-31" for r in rows())
    elif c=="A10": assert [str(v)[:10] for v in col(2)]==["2027-01-01","2027-01-05","2027-01-10"] and [str(v)[:10] for v in col(3)]==["2026-09-24","2026-09-28","2026-10-03"]
    elif c=="A13":
        import calendar
        clocks=["2026-10-01 09:00:00","2026-10-05 09:15:00","2026-10-10 08:45:00"]
        assert [str(v) for v in col(3)]==clocks
        assert all(r[1]==calendar.timegm(datetime.datetime.fromisoformat(t).timetuple()) and r[2]==r[1]*1000 for r,t in zip(rows(),clocks))
    elif c=="A14": assert all(r[1]-r[2]==datetime.timedelta(hours=8) and r[2]==r[3] for r in rows()) and len(rows())==3
    elif c=="A15": assert [str(v)[11:16] for v in col(2)]==["08:00","08:15","09:00","10:15","11:00"]
    elif c=="B01": assert col(1)==["Al","Bo","Ch"]
    elif c in ("B02","B03"): assert col(1)==["01","02","03","04"]
    elif c=="B04": assert col(1)==[5,3,7]
    elif c=="B05": assert rows()==[[" Alice ","Alice","Alice "," Alice"]]
    elif c=="B06": assert rows()==[[n,n.lower(),n.upper()] for n in ("Alice","Bob","Charlie")]
    elif c=="B07": assert col(1)==["销售部","Tech","销售部"]
    elif c=="B08": assert rows()==[[n,f"{n} ({d})",f"{d}-{n}",f"{n}:{d}"] for _,n,d,_ in employees]
    elif c=="B09": assert rows()==[[1,"alice","example.com"],[2,"bob","example.com"],[3,"charlie","example.com"],[4,None,None]]
    elif c=="B10": assert col(1)==[[d,n] for _,n,d,_ in employees]
    elif c=="B11": assert col(1)==col(2)==[6,4,8,None]
    elif c=="B12": assert col(1)==[True,False,True]
    elif c=="B13": assert col(1)==[True]*4 and col(2)==[True,True,True,None]
    elif c=="B14": assert col(1)==["00001","00002","00003"] and col(2)==[d.ljust(8) for _,_,d,_ in employees]
    elif c=="B15": assert len(rows())==4 and all(r[1] is True and r[2] is True for r in rows())
    elif c=="B16": assert col(1)==["alice","bob","charlie",None]
    elif c=="B17": assert col(2)==["Alice","Bob","Charlie","David"]
    elif c=="B18": assert rows()[0][0]=="Alice" and rows()[0][1]==1 and all(0<=r[2]<=1 for r in rows()) and rows()[0][2]>max(r[2] for r in rows()[1:])
    elif c=="C01": assert [[r[2],r[3],float(r[4]),r[5]] for r in rows()]==[[5500,4500,500,2500],[7500,6500,1050,3500],[6500,5500,720,3000]]
    elif c=="C02": assert [float(v) for v in rows()[0]]==[3,2,3.14]
    elif c in ("C03","C04"): assert [[float(v) for v in r[1:]] for r in rows()]==([[3,2],[-2,-3]] if c=="C03" else [[2,2],[-2,-3]])
    elif c=="C05": assert col(2)==[100,200,50,300,100]
    elif c=="C06": assert [r[1:] for r in rows()]==[[1,2000],[2,1000],[2,0]]
    elif c=="C07": assert col(2)==[1,1,-1,1,-1]
    elif c=="C08": assert [r[1:] for r in rows()]==[[1000000,1000],[1000000,1000],[0,0]]
    elif c=="C09": assert all(math.isclose(r[1],math.log(e[3])) and math.isclose(r[2],math.log10(e[3])) for r,e in zip(rows(),employees)) and len(rows())==3
    elif c=="C10": assert [r[1:] for r in rows()]==[[6000,5000],[7000,6000],[6000,6000]]
    elif c=="C11": assert col(0)==[1,2,3] and all(0<=v<1 for v in col(2))
    elif c=="C12": assert all(math.isclose(a,b) for a,b in zip(col(2),[-1/6,1/6,0])) and col(3)==[None]*3
    elif c=="C13": assert [r[1:] for r in rows()]==[[False,False,True],[True,False,False],[False,True,False]]
    elif c=="D01": assert [r[2:] for r in rows()]==[[False,True,False],[False,True,True],[True,False,True]]
    elif c=="D02": assert col(1)==["Bob","Charlie"]
    elif c in ("D03","D04","D05"): assert col(0)==["Alice","Charlie"]
    elif c=="D06": assert rows()==[[4,"N/A",None]]
    elif c=="D07": assert col(2)==[False,True,False]
    elif c=="D08": assert rows()==[["Alice"]]
    elif c=="D09": assert col(1)==[None,False,None] and col(2)==[True,False,True]
    elif c=="D10": assert [r[1:] for r in rows()]==[[False,False],[False,True],[True,True]]
    elif c=="E03": assert rows()==[[6000,6000]]
    elif c=="E04": assert rows()==[["Sales"]]
    elif c=="E05": assert all(math.isclose(a,b,rel_tol=1e-8) for a,b in zip(rows()[0],[math.sqrt(2000000/3),1000,2000000/3,1000000]))
    elif c=="E07": assert rows()[0][0]==3 and abs(rows()[0][1]-3)<=1
    elif c=="E08": assert rows()[0][0]==6600 and 4500<=rows()[0][1]<=7000
    elif c=="E09": assert rows()==[["Bob","Alice"]]
    elif c=="E10": assert rows()==[["Sales","Alice, Charlie"],["Tech","Bob"]]
    elif c=="E11": assert rows()==[[1,[4500,4800,5000]],[2,[6000,6500,7000]],[3,[5500,5800,6000]]]
    elif c=="E12": assert rows()==[["Sales",2,11000],["Tech",1,7000]]
    elif c=="E13": assert rows()==[["Sales",0,11000],["Tech",0,7000],[None,1,18000]]
    elif c=="E14": assert rows()==[["Sales","Alice",5000,0],["Sales","Charlie",6000,0],["Tech","Bob",7000,0],["Sales",None,11000,1],["Tech",None,7000,1],[None,None,18000,3]]
    elif c=="E15":
        from collections import Counter
        assert Counter(col(3))=={0:6,1:2,2:3,3:1} and rows()[-1]==[None,None,51100,3]
        assert sum(r[2] for r in rows() if r[3]==0)==51100 and sum(r[2] for r in rows() if r[3]==1)==51100 and sum(r[2] for r in rows() if r[3]==2)==51100
    elif c=="E16": assert math.isclose(rows()[0][0],.9933992678,rel_tol=1e-8) and math.isclose(rows()[0][1],50/3)
    elif c=="F01": assert [r[2:] for r in rows()]==[[7000,1,1],[6500,2,2],[6000,3,3],[6000,3,3],[5800,5,4],[5500,6,5],[5000,7,6],[4800,8,7],[4500,9,8]]
    elif c=="F02": assert col(0)==["Bob","Charlie","Alice"] and col(2)==[1,1,2]
    elif c=="F03": assert col(0)==["Alice","Charlie","Bob"] and col(2)==[0,.5,1]
    elif c=="F04": assert col(0)==["Alice","Charlie","Bob"] and all(math.isclose(a,b) for a,b in zip(col(2),[1/3,2/3,1]))
    elif c=="F05": assert len(rows())==9 and all(r[3:]=={1:[4500,5000],2:[6000,7000],3:[5500,6000]}[r[0]] for r in rows())
    elif c=="F06": assert col(2)==[100,300,250,550,450]
    elif c=="F07": assert all(math.isclose(r[3],r[2]/({"Sales":11000,"Tech":7000}[r[1]])) and math.isclose(r[4],r[2]/18000) for r in rows()) and len(rows())==3
    elif c=="F08": assert col(3)==[4500,4650,4900,6000,6250,6750,5500,5650,5900]
    elif c=="F11": assert col(4)==[None,20,40,80,40,None,None]
    elif c=="F12":
        assert len(rows())==9
        for i,r in enumerate(rows()):
            if i%3==0:assert r[3] is None and r[4] is None
            else:assert r[3]==rows()[i-1][2] and math.isclose(r[4],(r[2]-r[3])/r[3])
    elif c=="F15": assert [(r[0],str(r[1]),r[2]) for r in rows()]==[(1,"2026-10-01",5000),(2,"2026-10-01",7000),(3,"2026-10-01",6000)]
    elif c=="G01": assert [r[1:] for r in rows()]==[[4500,5000],[6000,7000],[6000,6000]]
    elif c=="G02": assert col(1)==[2,3,1]
    elif c=="G03": assert col(1)==[False,True,True]
    elif c=="G04": assert col(1)==[[4500,5000],[6000,6500,7000],[6000]]
    elif c=="G05": assert [r[1:] for r in rows()]==[[9500,4750],[19500,6500],[6000,6000]]
    elif c=="G07": assert rows()==[[n,d,v] for _,n,d,v in employees]
    elif c=="G09": assert [[r[0],json.loads(r[1]),r[2]] for r in rows()]==[[n,v,d] for _,n,d,v in employees]
    elif c=="G10": assert col(1)==[True,True,True,False]
    elif c=="G11": assert len(rows())==3 and all(set(r[1])=={"dept","salary"} and r[2] in ("BIGINT","UBIGINT","DOUBLE") for r in rows())
    elif c=="G12": assert rows(0)==[[n,d,v] for _,n,d,v in employees] and rows()[0][0]=={"dept":"Sales","salary":5000}
    elif c=="G13": assert sorted((r[1],json.loads(r[2])) for r in rows(0))==[("dept","Sales"),("salary",5000)] and set(col(0))=={"$","$.dept","$.salary"}
    else:raise AssertionError("missing semantic assertion "+c)
    return "PASS"
print("DUCKDB_VERSION",duckdb.__version__)
with duckdb.connect(":memory:") as con:
    for ext in ("excel","json","icu"):con.execute("INSTALL "+ext)
errors=[];verified=0
for c,sql in cases.items():
    try:
        with tempfile.TemporaryDirectory() as temp:
            p=Path(temp);fixtures(p);os.chdir(p)
            with duckdb.connect(":memory:") as con:
                con.execute("SET autoinstall_known_extensions=false")
                for ext in ("excel","json","icu"):con.execute("LOAD "+ext)
                con.execute(setup)
                outputs=[]
                for st in con.extract_statements(sql):
                    cur=con.execute(st.query)
                    outputs.append({"columns":[v[0] for v in cur.description] if cur.description else [],"rows":[list(r) for r in cur.fetchall()] if cur.description else []})
                status=verify(c,con,outputs)
                if c.startswith("I"):assert con.execute("SELECT id,name,dept,salary FROM demo_employees ORDER BY id").fetchall()==employees
                verified+=status=="PASS"
                print("CASE",c,"EXECUTION_PASS",status,json.dumps(outputs,default=str,ensure_ascii=False),flush=True)
    except Exception as ex:
        errors.append((c,str(ex)));print("CASE",c,"FAIL",repr(ex),flush=True)
    finally:os.chdir(Path(__file__).resolve().parent)
print("SUMMARY",json.dumps({"cases":len(cases),"execution_pass":len(cases)-len(errors),"semantic_assertion_pass":verified,"errors":errors},ensure_ascii=False),flush=True)
if errors or verified!=len(cases):raise SystemExit(1)
