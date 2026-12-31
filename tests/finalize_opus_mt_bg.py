#!/usr/bin/env python3
"""Second-pass full-string Bulgarian repair; placeholders are protected and QA is explicit."""
import argparse,csv,json,re,time,collections
from pathlib import Path
import torch
from transformers import AutoTokenizer,AutoModelForSeq2SeqLM

MODEL="Helsinki-NLP/opus-mt-ru-bg"
PH=re.compile(r'%(?:\d+\$)?[-#+ 0,(]*\d*(?:\.\d+)?[a-zA-Z]|\{[A-Za-z0-9_.-]+\}|\\[nrt]|\[[A-Z][A-Z0-9_]*\]')
SPLIT=re.compile(r'('+PH.pattern+r')')
def issues(src,dst):
    out=[]
    if not dst.strip(): out.append("empty")
    if re.search(r'ZZQPH\d+QZZ|ZZZZ|/{3,}|&{3,}|%{3,}|_{8,}',dst): out.append("corrupt_marker")
    if re.search(r'\b([\w]+)(?:\s+\1){2,}\b',dst,re.I): out.append("repeated_word")
    if collections.Counter(PH.findall(src))!=collections.Counter(PH.findall(dst)): out.append("placeholder_mismatch")
    if len(src)>20 and len(dst)>max(120,len(src)*2.5): out.append("overlong")
    if re.search(r'[ыэё]',dst,re.I): out.append("russian_letters")
    letters=sum(c.isalpha() for c in dst)
    latin=sum('LATIN' in __import__('unicodedata').name(c,'') for c in dst if c.isalpha())
    if letters>3 and latin>letters*.55 and re.search(r'[А-Яа-я]',src): out.append("mostly_latin")
    return out
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("input",type=Path); ap.add_argument("--out",type=Path,default=Path("bg-final-output"))
    ap.add_argument("--batch-size",type=int,default=8)
    a=ap.parse_args();a.out.mkdir(parents=True,exist_ok=True)
    with a.input.open(encoding="utf-8-sig",newline="") as f: rows=list(csv.DictReader(f))
    if len(rows)!=4001 or not rows or not {"russian","bg"}.issubset(rows[0]): raise SystemExit("Expected exactly 4001 Russian/Bulgarian rows")
    todo=[i for i,r in enumerate(rows) if issues(r["russian"],r["bg"])]
    print(f"Second pass: {len(todo)} flagged full strings of {len(rows)}",flush=True)
    tokenizer=AutoTokenizer.from_pretrained(MODEL)
    old=torch.load
    def trusted(*args,**kwargs): kwargs["weights_only"]=False; return old(*args,**kwargs)
    torch.load=trusted
    try: model=AutoModelForSeq2SeqLM.from_pretrained(MODEL,dtype=torch.float32,trust_remote_code=False)
    finally: torch.load=old
    model.eval();torch.set_num_threads(4)
    masked={}; reverse={}
    texts=[]
    for i in todo:
        src=rows[i]["russian"]; parts=SPLIT.split(src); built=[]
        for p in parts:
            if PH.fullmatch(p):
                key=f"ZZQPH{len(reverse)}QZZ";reverse[key]=p;built.append(key)
            else: built.append(p)
        masked[i]="".join(built);texts.append(masked[i])
    candidates={}
    for pos in range(0,len(todo),a.batch_size):
        ids=todo[pos:pos+a.batch_size]; batch=[masked[i] for i in ids]
        enc=tokenizer(batch,return_tensors="pt",padding=True,truncation=True,max_length=512)
        with torch.inference_mode():
            gen=model.generate(**enc,max_new_tokens=128,num_beams=5,early_stopping=True,
                repetition_penalty=1.35,no_repeat_ngram_size=3,length_penalty=1.0)
        vals=tokenizer.batch_decode(gen,skip_special_tokens=True)
        for i,v in zip(ids,vals):
            for k,p in reverse.items(): v=v.replace(k,p)
            candidates[i]=v.strip()
        done=min(pos+a.batch_size,len(todo))
        if done%80==0 or done==len(todo): print(f"Full-string retry {done}/{len(todo)}",flush=True)
    accepted=0; rejected=[]
    for i in todo:
        src=rows[i]["russian"]; candidate=candidates[i]; why=issues(src,candidate)
        if candidate.strip() and not why:
            rows[i]["bg"]=candidate;accepted+=1
        else:
            rejected.append({"row":i+2,"source":src,"previous":rows[i]["bg"],"candidate":candidate,"issues":why})
    out=a.out/"opus-mt-bg-final.csv"
    with out.open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.DictWriter(f,fieldnames=["russian","bg"]);w.writeheader();w.writerows(rows)
    remaining=[]
    for i,r in enumerate(rows):
        why=issues(r["russian"],r["bg"])
        if why: remaining.append({"row":i+2,"source":r["russian"],"translation":r["bg"],"issues":why})
    report={"rows":len(rows),"second_pass_attempted":len(todo),"second_pass_accepted":accepted,
      "remaining_flagged":len(remaining),"empty_translations":sum(not r["bg"].strip() for r in rows),
      "placeholder_mismatches":sum("placeholder_mismatch" in issues(r["russian"],r["bg"]) for r in rows),
      "status":"PASS" if not remaining else "NEEDS_REVIEW"}
    (a.out/"bg-final-report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    (a.out/"bg-final-flagged.json").write_text(json.dumps(remaining,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(report,ensure_ascii=False,indent=2),flush=True)
    if remaining: raise SystemExit(f"{len(remaining)} rows still flagged; not declaring translation complete")
if __name__=="__main__":main()
