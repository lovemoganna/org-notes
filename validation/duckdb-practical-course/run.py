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
    else:return "REVIEW_REQUIRED"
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
if errors:raise SystemExit(1)
