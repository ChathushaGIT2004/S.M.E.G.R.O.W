#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import html
import json
import sys
import threading
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib import request, error, parse

APP_DIR = Path(__file__).resolve().parent
CATALOG_FILE = APP_DIR / "model_catalog.json"
REPORT_DIR = APP_DIR / "reports"

DEPENDENCY_ORDER = [
    "users",
    "subscription_plans",
    "businesses",
    "business_users",
    "auth_credentials",
    "otp_verifications",
    "customers",
    "suppliers",
    "inventories",
    "taxes",
    "sales_documents",
    "sales_document_lines",
    "feedbacks",
    "stock_movements",
    "journal_entries",
    "journal_lines",
    "expenses",
    "payrolls",
    "employee_requests",
    "subscriptions",
    "tax_payment_records",
    "assets",
    "financial_transactions",
    "ai_insights",
    "activity_logs",
]

SPECIAL_VALUES = {
    "role": "OWNER",
    "pay_type": "MONTHLY",
    "inventory_type": "PRODUCT",
    "movement_type": "IN",
    "source_type": "PURCHASE",
    "document_type": "SALE",
    "sale_channel": "RETAIL",
    "type": "PRODUCT",
    "expense_type": "UTILITY",
    "request_type": "LEAVE",
    "verification_type": "EMAIL",
    "transaction_type": "INCOME",
    "transaction_method": "CASH",
    "transaction_purpose": "API TEST",
    "tax_type": "VAT",
    "applicable_to": "SALES",
    "depreciation_method": "STRAIGHT_LINE",
    "prediction_type": "SALES_FORECAST",
    "forecast_period": "MONTHLY",
    "risk_level": "LOW",
    "action_type": "CREATE",
    "module_type": "API_TEST",
    "entity_type": "TEST",
    "account_type": "ASSET",
}

STATUS_BY_MODULE = {
    "businesses":"active", "business_users":"active", "inventories":"active",
    "expenses":"pending", "payrolls":"pending", "employee_requests":"pending",
    "subscriptions":"active", "tax_payment_records":"pending",
    "assets":"active", "ai_insights":"completed"
}

def load_catalog():
    return json.loads(CATALOG_FILE.read_text(encoding="utf-8"))

def http_call(method, url, payload=None, timeout=10):
    headers={"Accept":"application/json"}
    data=None
    if payload is not None:
        data=json.dumps(payload).encode("utf-8")
        headers["Content-Type"]="application/json"
    req=request.Request(url=url,data=data,headers=headers,method=method)
    start=time.perf_counter()
    try:
        with request.urlopen(req,timeout=timeout) as res:
            body=res.read().decode("utf-8","replace")
            return res.status,body,round((time.perf_counter()-start)*1000,2),""
    except error.HTTPError as exc:
        body=exc.read().decode("utf-8","replace")
        return exc.code,body,round((time.perf_counter()-start)*1000,2),""
    except Exception as exc:
        return 0,"",round((time.perf_counter()-start)*1000,2),str(exc)

def as_json(body):
    try:return json.loads(body)
    except Exception:return None

def strict_success(status, body):
    obj=as_json(body)
    return 200 <= status < 300 and isinstance(obj,dict) and obj.get("success") is True

def response_data(body):
    obj=as_json(body)
    if isinstance(obj,dict) and obj.get("success") is True:
        return obj.get("data")
    return None

def first_record(data):
    if isinstance(data,list):
        return data[0] if data else None
    if isinstance(data,dict):
        # common API paging/wrapper patterns
        for key in ("items","records","results"):
            if isinstance(data.get(key),list) and data[key]:
                return data[key][0]
    return None

def value_for_field(module, col, variant, run_id, fk_value=None):
    name=col["name"]
    typ=col["type"].lower()
    today=date.today()
    if fk_value is not None:
        return fk_value
    if name == "status":
        return STATUS_BY_MODULE.get(module,"active")
    if name in SPECIAL_VALUES:
        return SPECIAL_VALUES[name]
    if name == "name": return f"API Test {variant} {run_id}"
    if name.endswith("_name"): return f"{name.replace('_',' ').title()} {variant} {run_id}"
    if name in ("title",): return f"API Test Title {variant} {run_id}"
    if name in ("description","expense_description","action_description","review_notes","remarks","comment","explanation"):
        return f"Successful API test {variant} {run_id}"
    if name == "email": return f"{module}.{variant.lower()}.{run_id}@smegrow.test"
    if name == "destination": return f"otp.{variant.lower()}.{run_id}@smegrow.test"
    if name == "nic": return f"NIC-{variant}-{run_id}"
    if name in ("registration_no","serial_number","tax_code","account_code","session_token"):
        return f"{name[:8].upper()}-{variant}-{run_id}"
    if name == "contact_number": return "0712345678" if variant=="A" else "0723456789"
    if name == "website": return "https://example.com"
    if name == "address": return f"API Test Address {variant}"
    if name == "industry": return "Retail"
    if name == "bank_acc_no": return f"BANK-{variant}-{run_id}"
    if name == "password_hash": return f"hash-{variant}-{run_id}"
    if name == "password_salt": return f"salt-{variant}-{run_id}"
    if name == "otp_hash": return f"otp-hash-{variant}-{run_id}"
    if name == "category": return "Test Category"
    if name == "contact_person": return f"Test Contact {variant}"
    if name == "reference_type": return "API_TEST"
    if name == "predicted_unit": return "LKR"
    if name == "model_name": return "smegrow-test-model"
    if name == "model_version": return "1.0"
    if name == "algorithm": return "test"
    if name == "ip_address": return "127.0.0.1"
    if name == "action_status": return "SUCCESS"

    # JSON fields
    if "jsonb" in typ:
        if name == "price": return {"retail":1500,"wholesale":1360}
        if name == "production_recipe": return {"raw_material":1.0}
        if name == "permission": return {"sales":True,"inventory":True}
        if name == "planfeatures": return ["sales","inventory","reports"]
        if name == "planpricing": return {"monthly":1000,"yearly":10000}
        if name == "tax_version": return [{"rate":18,"effective_from":"2026-01-01"}]
        if name == "prediction_result": return {"forecast":10000,"trend":"up"}
        if name == "input_data": return {"source":"api_test"}
        if name == "recommendations": return ["Maintain stock level"]
        if name == "model_metrics": return {"mae":1.0}
        if name == "device_info": return {"client":"SMEGROW tester"}
        if name == "old_value": return {"before":"test"}
        if name == "new_value": return {"after":"test"}
        return {}

    # Booleans
    if "boolean" in typ:
        if name in ("is_verified","is_used"): return False
        return True

    # Dates / datetimes
    if "datetime" in typ:
        if name == "expires_at": return (datetime.now().astimezone()+timedelta(days=7)).isoformat(timespec="seconds")
        if name == "locked_until": return None
        if name in ("last_login","verified_at"): return datetime.now().astimezone().isoformat(timespec="seconds")
        return datetime.now().astimezone().isoformat(timespec="seconds")
    if typ.startswith("date"):
        if name in ("period_end","payperiod_end_date","end_date","expiry_date","due_date"):
            return (today+timedelta(days=7)).isoformat()
        if name == "payment_date": return today.isoformat()
        return today.isoformat()

    # Numeric
    if "numeric" in typ:
        if "rate" in name: return 18
        if name in ("quantity","stock_amount"): return 2
        if name == "unit_price": return 1500
        if name == "discount": return 0
        if name == "tax": return 540
        if name == "subtotal": return 3540
        if name == "opening_balance": return 0
        if name == "confidence_score": return 0.85
        if name == "purchase_cost": return 10000
        if name == "current_value": return 9000
        if "amount" in name or "pay" in name or "value" in name or "cost" in name:
            return 1000
        return 100
    if "integer" in typ or "biginteger" in typ:
        if name == "rating": return 5
        if name == "failed_attempts": return 0
        if name == "max_attempts": return 5
        if name == "failed_login_attempt": return 0
        if name == "current_stock": return 100
        if name == "reorder_level": return 10
        if name == "available_stock": return 102
        if name == "useful_life_years": return 5
        if name == "reference_id" or name == "entity_id" or name == "tax_rate_id":
            return 1
        return 1

    if "text" in typ or "string" in typ:
        return f"API_TEST_{name}_{variant}_{run_id}"
    return None

class TestManager:
    def __init__(self, base_url, logger=print, reference_provider=None):
        self.catalog=load_catalog()
        self.base=base_url.rstrip("/")
        self.log=logger
        self.reference_provider=reference_provider
        self.run_id=datetime.now().strftime("%Y%m%d%H%M%S%f")
        self.created={}
        self.results=[]
        self.timeout=10

    def record(self,module,action,method,url,status,body,ms,ok,note,error_text=""):
        obj=as_json(body)
        success_value=obj.get("success") if isinstance(obj,dict) else None
        row={"module":module,"action":action,"method":method,"url":url,
             "status_code":status,"api_success":success_value,
             "verdict":"PASS" if ok else "FAIL","duration_ms":ms,
             "note":note,"response":(body or error_text)[:3000]}
        self.results.append(row)
        self.log(f"[{row['verdict']}] {module:24} {action:25} HTTP {status or '-'} success={success_value}")
        return row

    def call(self,module,action,method,url,payload=None):
        st,body,ms,err=http_call(method,url,payload,self.timeout)
        ok=strict_success(st,body) and not err
        self.record(module,action,method,url,st,body,ms,ok,
                    'PASS requires HTTP 2xx and JSON "success": true',err)
        return ok,response_data(body),body

    def find_existing(self,module):
        spec=self.catalog["modules"][module]
        if not spec["api_available"]:
            return None
        ok,data,_=self.call(module,"SETUP: find existing","GET",self.base+spec["endpoint"]+"?offset=0&limit=100")
        if ok:
            rec=first_record(data)
            if isinstance(rec,dict) and spec["id_field"] in rec:
                return rec
        return None

    def dependency_value(self, fk):
        table,field=fk.split(".",1)
        # Find module whose table matches.
        dep_module=None
        for name,spec in self.catalog["modules"].items():
            if spec["table"]==table:
                dep_module=name; break
        if dep_module:
            if dep_module in self.created:
                for key in ("one","setup","two"):
                    rec=self.created[dep_module].get(key)
                    if isinstance(rec,dict) and field in rec:
                        return rec[field]
            existing=self.find_existing(dep_module) if self.catalog["modules"][dep_module]["api_available"] else None
            if existing:
                self.created.setdefault(dep_module,{})["setup"]=existing
                return existing[field]
        # External / no API route.
        ext_key=f"{table}.{field}"
        if ext_key in self.catalog.get("external_references",{}):
            default=self.catalog["external_references"][ext_key]
        else:
            default=1
        if self.reference_provider:
            return self.reference_provider(ext_key, default)
        self.log(f"[INFO] Using external/default reference {ext_key}={default}")
        return default

    def build_payload(self,module,variant):
        spec=self.catalog["modules"][module]
        payload={}
        for c in spec["columns"]:
            if c["primary_key"] or c["server_default"]:
                continue
            # Nullable foreign keys are omitted to avoid circular/unnecessary dependencies.
            if c["foreign_key"]:
                if c["nullable"]:
                    continue
                payload[c["name"]]=self.dependency_value(c["foreign_key"])
                continue
            # Include required and useful optional model fields.
            include = (not c["nullable"]) or c["unique"] or c["name"] in {
                "dob","bank_acc_no","joined_date","address","contact_number","email","website","industry",
                "description","category","contact_person","current_stock","reorder_level","price","production_recipe",
                "comment","submitted_date","sale_channel","issued_date","expiry_date","supplier_id","remarks",
                "payment_date","review_notes","requested_amount","forecast_period","predicted_value","confidence_score",
                "title","module_type","entity_type","entity_id","old_value","new_value","action_status","device_info",
                "ip_address","password_salt","last_login","locked_until","period_start","period_end","tax_rate_id",
                "reference_type","reference_id","transaction_purpose"
            }
            if include:
                v=value_for_field(module,c,variant,self.run_id)
                if v is not None:
                    payload[c["name"]]=v
        return payload

    def patch_payload(self,module):
        spec=self.catalog["modules"][module]
        preferred=[
            "name","customer_name","supplier_name","asset_name","plan_name","title","description",
            "expense_description","comment","remarks","status","role","is_verified","current_stock",
            "reorder_level","transaction_method","action_description","review_notes","confidence_score"
        ]
        by={c["name"]:c for c in spec["columns"] if not c["primary_key"] and not c["server_default"] and not c["foreign_key"]}
        for name in preferred:
            if name in by:
                return {name:value_for_field(module,by[name],"PATCH",self.run_id)}
        for name,c in by.items():
            if not c["unique"]:
                return {name:value_for_field(module,c,"PATCH",self.run_id)}
        return {}

    def setup_record(self,module):
        self.created.setdefault(module,{})
        if "setup" in self.created[module]:
            return self.created[module]["setup"]
        existing=self.find_existing(module)
        if existing:
            self.created[module]["setup"]=existing
            return existing
        spec=self.catalog["modules"][module]
        if not spec["api_available"]:
            return None
        payload=self.build_payload(module,"SETUP")
        ok,data,_=self.call(module,"SETUP: POST dependency","POST",self.base+spec["endpoint"],payload)
        if ok and isinstance(data,dict) and spec["id_field"] in data:
            self.created[module]["setup"]=data
            return data
        return None

    def test_module(self,module,ops):
        spec=self.catalog["modules"][module]
        if not spec["api_available"]:
            self.log(f"[SKIP] {module}: model exists but no API route is registered.")
            return
        endpoint=spec["endpoint"]; pk=spec["id_field"]
        self.created.setdefault(module,{})
        self.log(f"\n===== {module.upper()} =====")

        if "GET" in ops:
            self.call(module,"GET collection","GET",self.base+endpoint+"?offset=0&limit=100")

        # POST test = two successful retained records.
        if "POST" in ops:
            for label,variant in (("one","A"),("two","B")):
                payload=self.build_payload(module,variant)
                ok,data,_=self.call(module,f"POST #{1 if label=='one' else 2} retained","POST",self.base+endpoint,payload)
                if ok and isinstance(data,dict) and pk in data:
                    self.created[module][label]=data
                    if "GET" in ops:
                        self.call(module,f"GET POST #{1 if label=='one' else 2} by ID","GET",
                                  f"{self.base}{endpoint}/{data[pk]}")

        # PATCH requires a real row. Prefer retained POST #2, then existing/setup.
        if "PATCH" in ops:
            target=self.created[module].get("two") or self.created[module].get("one")
            if not target:
                target=self.setup_record(module)
            if target and pk in target:
                patch=self.patch_payload(module)
                if not patch:
                    self.log(f"[FAIL] {module}: no safe PATCH field derived from model.")
                else:
                    self.call(module,"PATCH existing record","PATCH",
                              f"{self.base}{endpoint}/{target[pk]}",patch)
            else:
                self.log(f"[FAIL] {module}: could not obtain a real record for PATCH.")

        # DELETE always uses a freshly created temporary row, never a retained/user row.
        if "DELETE" in ops:
            payload=self.build_payload(module,"TEMP")
            ok,temp,_=self.call(module,"SETUP: POST temporary for DELETE","POST",
                                self.base+endpoint,payload)
            if ok and isinstance(temp,dict) and pk in temp:
                self.call(module,"DELETE temporary record","DELETE",
                          f"{self.base}{endpoint}/{temp[pk]}")
            else:
                self.log(f"[FAIL] {module}: temporary record creation failed; DELETE not attempted.")

    def run(self,modules,ops):
        self.log(f"Server: {self.base}")
        self.log(f"Modules: {', '.join(modules)}")
        self.log(f"Operations: {', '.join(sorted(ops))}")
        st,body,ms,err=http_call("GET",self.base+"/health",timeout=self.timeout)
        # health may not use APIResponse, so it is only connectivity.
        health_ok=200 <= st < 300 and not err
        self.record("SYSTEM","Health","GET",self.base+"/health",st,body,ms,health_ok,
                    "Health only requires HTTP 2xx",err)
        if not health_ok:
            return self.write_reports()
        for module in modules:
            self.test_module(module,ops)
        return self.write_reports()

    def write_reports(self):
        REPORT_DIR.mkdir(exist_ok=True)
        stamp=datetime.now().strftime("%Y%m%d_%H%M%S")
        passed=sum(r["verdict"]=="PASS" for r in self.results)
        failed=sum(r["verdict"]=="FAIL" for r in self.results)
        summary={"PASS":passed,"FAIL":failed,"TOTAL":len(self.results)}
        payload={"generated_at":datetime.now().astimezone().isoformat(timespec="seconds"),
                 "base_url":self.base,"summary":summary,"results":self.results}
        jp=REPORT_DIR/f"api_test_{stamp}.json"
        cp=REPORT_DIR/f"api_test_{stamp}.csv"
        hp=REPORT_DIR/f"api_test_{stamp}.html"
        jp.write_text(json.dumps(payload,indent=2,default=str),encoding="utf-8")
        fields=["verdict","module","action","method","status_code","api_success","duration_ms","url","note"]
        with cp.open("w",newline="",encoding="utf-8-sig") as f:
            w=csv.DictWriter(f,fieldnames=fields); w.writeheader()
            for r in self.results:w.writerow({k:r.get(k,"") for k in fields})
        rows=[]
        for r in self.results:
            cls=r["verdict"].lower()
            rows.append(f"<tr><td class='{cls}'><b>{r['verdict']}</b></td><td>{html.escape(r['module'])}</td>"
                        f"<td>{html.escape(r['action'])}</td><td>{r['method']}</td><td>{r['status_code']}</td>"
                        f"<td>{html.escape(str(r['api_success']))}</td><td>{r['duration_ms']}</td>"
                        f"<td><details><summary>view</summary><pre>{html.escape(r['response'])}</pre></details></td></tr>")
        hp.write_text(f"""<!doctype html><html><head><meta charset='utf-8'><title>SMEGROW API Test</title>
<style>body{{font-family:Arial;margin:24px;background:#f5f6f8}}.card{{background:white;padding:18px;border-radius:12px;margin-bottom:16px}}
table{{width:100%;border-collapse:collapse;background:white}}th,td{{padding:9px;border-bottom:1px solid #ddd;text-align:left;vertical-align:top}}
th{{background:#111827;color:white}}.pass{{color:#166534}}.fail{{color:#991b1b}}pre{{white-space:pre-wrap;max-width:900px}}</style></head>
<body><div class='card'><h1>SMEGROW Model-Based API Test</h1>
<p><b>PASS {passed}</b> &nbsp; <b>FAIL {failed}</b> &nbsp; TOTAL {len(self.results)}</p>
<p>API operation PASS rule: HTTP 2xx + response JSON <code>"success": true</code>.</p></div>
<table><thead><tr><th>Result</th><th>Module</th><th>Action</th><th>Method</th><th>HTTP</th><th>success</th><th>ms</th><th>Response</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table></body></html>""",encoding="utf-8")
        self.log(f"\nREPORT: {hp}")
        return summary,hp

def module_names():
    cat=load_catalog()
    return [m for m in DEPENDENCY_ORDER if m in cat["modules"] and cat["modules"][m]["api_available"]]

def choose_cli():
    mods=module_names()
    print("\nSMEGROW API TEST MANAGER")
    print("="*40)
    print("1. Entire API testing")
    print("2. One module")
    print("3. Selected modules")
    mode=input("Choose 1/2/3: ").strip()
    if mode=="1":
        selected=mods
    else:
        for i,m in enumerate(mods,1):
            print(f"{i:2}. {m}")
        if mode=="2":
            n=int(input("Module number: "))
            selected=[mods[n-1]]
        else:
            nums=input("Module numbers separated by commas (e.g. 1,5,8): ")
            selected=[mods[int(x.strip())-1] for x in nums.split(",") if x.strip()]
    print("\nOperations: GET, POST, PATCH, DELETE")
    raw=input("Enter ALL or comma-separated operations: ").strip().upper()
    ops={"GET","POST","PATCH","DELETE"} if raw in ("","ALL") else {x.strip() for x in raw.split(",")}
    return selected,ops

def run_cli(base):
    selected,ops=choose_cli()
    def ref_provider(key,default):
        raw=input(f"Existing reference needed for {key} [default {default}]: ").strip()
        return int(raw) if raw else default
    manager=TestManager(base,reference_provider=ref_provider)
    summary,report=manager.run(selected,ops)
    print("\nSUMMARY:",summary)
    print("HTML:",report)

def run_gui(base):
    try:
        import tkinter as tk
        from tkinter import ttk, messagebox, simpledialog
    except Exception:
        print("Tkinter unavailable; opening CMD interface.")
        return run_cli(base)

    root=tk.Tk()
    root.title("SMEGROW API Test Manager")
    root.geometry("850x680")

    top=ttk.Frame(root,padding=10); top.pack(fill="x")
    ttk.Label(top,text="SMEGROW API Test Manager",font=("Arial",16,"bold")).pack(anchor="w")
    ttk.Label(top,text='PASS = HTTP 2xx AND response contains "success": true').pack(anchor="w",pady=(2,8))

    url_var=tk.StringVar(value=base)
    row=ttk.Frame(top); row.pack(fill="x")
    ttk.Label(row,text="Base URL:").pack(side="left")
    ttk.Entry(row,textvariable=url_var,width=45).pack(side="left",padx=8)

    mode_var=tk.StringVar(value="Entire API")
    mode_frame=ttk.LabelFrame(root,text="Testing scope",padding=10); mode_frame.pack(fill="x",padx=10,pady=5)
    for text in ("Entire API","One module","Selected modules"):
        ttk.Radiobutton(mode_frame,text=text,value=text,variable=mode_var).pack(side="left",padx=10)

    mid=ttk.Frame(root,padding=10); mid.pack(fill="both",expand=True)
    left=ttk.LabelFrame(mid,text="Modules",padding=8); left.pack(side="left",fill="y")
    mods=module_names()
    listbox=tk.Listbox(left,selectmode=tk.EXTENDED,height=20,width=30,exportselection=False)
    for m in mods:listbox.insert(tk.END,m)
    listbox.pack(fill="y",expand=True)
    bfr=ttk.Frame(left); bfr.pack(fill="x",pady=5)
    ttk.Button(bfr,text="Select All",command=lambda:listbox.select_set(0,tk.END)).pack(side="left")
    ttk.Button(bfr,text="Clear",command=lambda:listbox.selection_clear(0,tk.END)).pack(side="left",padx=5)

    right=ttk.Frame(mid); right.pack(side="left",fill="both",expand=True,padx=(10,0))
    opbox=ttk.LabelFrame(right,text="Operations",padding=8); opbox.pack(fill="x")
    opvars={x:tk.BooleanVar(value=True) for x in ("GET","POST","PATCH","DELETE")}
    for x,v in opvars.items():
        ttk.Checkbutton(opbox,text=x,variable=v).pack(side="left",padx=10)

    logbox=tk.Text(right,height=24,wrap="word")
    logbox.pack(fill="both",expand=True,pady=(10,0))

    def logger(msg):
        def put():
            logbox.insert("end",msg+"\n"); logbox.see("end")
        root.after(0,put)

    def ref_provider(key,default):
        result={"v":default}
        evt=threading.Event()
        def ask():
            v=simpledialog.askinteger("Reference ID needed",
                f"No API-created value is available for:\n{key}\n\nEnter an existing ID from pgAdmin:",
                initialvalue=default,parent=root)
            result["v"]=default if v is None else v
            evt.set()
        root.after(0,ask); evt.wait()
        return result["v"]

    def run_pressed():
        mode=mode_var.get()
        sels=[mods[i] for i in listbox.curselection()]
        if mode=="Entire API":
            selected=mods
        elif mode=="One module":
            if len(sels)!=1:
                messagebox.showerror("Choose module","Select exactly one module.")
                return
            selected=sels
        else:
            if not sels:
                messagebox.showerror("Choose modules","Select one or more modules.")
                return
            selected=sels
        ops={k for k,v in opvars.items() if v.get()}
        if not ops:
            messagebox.showerror("Choose operation","Select at least one operation.")
            return
        logbox.delete("1.0","end")
        def worker():
            manager=TestManager(url_var.get().strip(),logger,ref_provider)
            summary,report=manager.run(selected,ops)
            root.after(0,lambda:messagebox.showinfo("Testing complete",
                f"PASS: {summary['PASS']}\nFAIL: {summary['FAIL']}\nTOTAL: {summary['TOTAL']}\n\nReport:\n{report}"))
        threading.Thread(target=worker,daemon=True).start()

    ttk.Button(right,text="RUN TEST",command=run_pressed).pack(pady=8,anchor="e")
    root.mainloop()

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--base-url",default="http://127.0.0.1:8000")
    ap.add_argument("--cli",action="store_true",help="Use interactive CMD interface instead of GUI")
    args=ap.parse_args()
    if args.cli:
        run_cli(args.base_url)
    else:
        run_gui(args.base_url)

if __name__=="__main__":
    main()
