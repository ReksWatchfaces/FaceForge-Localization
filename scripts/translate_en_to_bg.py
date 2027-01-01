#!/usr/bin/env python3
"""Translate the approved English FaceForge catalogue to Bulgarian with OPUS-MT EN->BG."""
import argparse,csv,json,re
from pathlib import Path
import torch
from transformers import MarianMTModel,MarianTokenizer
def main():
 p=argparse.ArgumentParser()
 p.add_argument("--input",required=True,type=Path);p.add_argument("--output",required=True,type=Path);p.add_argument("--batch-size",type=int,default=64)
 a=p.parse_args()
 with a.input.open(encoding="utf-8-sig",newline="") as f: rows=list(csv.DictReader(f))
 if not rows or not {"russian","english","spanish"}.issubset(rows[0]): raise SystemExit("Expected approved russian,english,spanish catalogue")
 if len(rows)!=4001 or len({r["russian"] for r in rows})!=4001: raise SystemExit(f"Expected 4001 unique rows, got {len(rows)}")
 if any(not r["english"].strip() or not r["spanish"].strip() for r in rows): raise SystemExit("Approved EN/ES catalogue has empty values")
 model_id="Helsinki-NLP/opus-mt-en-bg"
 tok=MarianTokenizer.from_pretrained(model_id); model=MarianMTModel.from_pretrained(model_id)
 device="cuda" if torch.cuda.is_available() else "cpu";model.to(device).eval()\n if device=="cpu":\n  torch.set_num_threads(max(1, min(4, torch.get_num_threads())))
 src=[r["english"].strip() for r in rows]; out=[]
 with torch.inference_mode():
  for i in range(0,len(src),a.batch_size):
   batch=tok(src[i:i+a.batch_size],return_tensors="pt",padding=True,truncation=True,max_length=512)
   batch={k:v.to(device) for k,v in batch.items()}
   generated=model.generate(**batch,max_new_tokens=128,num_beams=1)
   out.extend(tok.batch_decode(generated,skip_special_tokens=True))
   print(f"EN->BG: completed {min(i+a.batch_size,len(src))}/{len(src)}",flush=True)
 ph=re.compile(r"%(?:\d+\$)?[-+# 0,(]*\d*(?:\.\d+)?[a-zA-Z]|\{[A-Za-z0-9_.-]+\}|\\[nrt]")
 errors=[]
 for i,(r,bg) in enumerate(zip(rows,out)):
  if not bg.strip(): errors.append((i,"empty"))
  if ph.findall(r["english"])!=ph.findall(bg): errors.append((i,"placeholder"))
 if errors: raise SystemExit(f"QA failed {len(errors)} rows: {errors[:20]}")
 a.output.parent.mkdir(parents=True,exist_ok=True)
 with a.output.open("w",encoding="utf-8-sig",newline="") as f:
  w=csv.DictWriter(f,fieldnames=["russian","english","bg"]);w.writeheader()
  for r,bg in zip(rows,out): w.writerow({"russian":r["russian"],"english":r["english"],"bg":bg.strip()})
 report={"status":"PASS","source":"approved English catalogue","model":model_id,"rows":len(rows),"empty_translations":0,"placeholder_mismatches":0}
 a.output.with_name("en-to-bg-report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
 print(json.dumps(report,ensure_ascii=False),flush=True)
if __name__=="__main__": main()
