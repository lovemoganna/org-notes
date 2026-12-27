"""Create the synthetic files used by H01-H12 in a new practice directory."""
import csv, json, datetime
from pathlib import Path
import openpyxl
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

if __name__=="__main__":
    p=Path.cwd()
    if (p/"fixtures").exists() or (p/"output").exists():
        raise SystemExit("Use a new empty practice directory to avoid overwriting files.")
    fixtures(p)
    print("Created fixtures and output directories.")
