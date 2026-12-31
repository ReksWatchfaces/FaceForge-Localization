#!/usr/bin/env python3
"""Repair only suspicious Bulgarian rows in a previously generated OPUS-MT CSV."""
import argparse, csv, json, re, time, collections, gc
from pathlib import Path
import torch
from transformers import AutoTokenizer, AutoModelForSeq2SeqLM

MODEL="Helsinki-NLP/opus-mt-ru-bg"
PLACEHOLDER=re.compile(r'%(?:\d+\$)?[-#+ 0,(]*\d*(?:\.\d+)?[a-zA-Z]|\{[A-Za-z0-9_.-]+\}|\\[nrt]')
SPLIT=re.compile(r'(%(?:\d+\$)?[-#+ 0,(]*\d*(?:\.\d+)?[a-zA-Z]|\{[A-Za-z0-9_.-]+\}|\\[nrt])')
def problems(src, dst):
    p=[]
    if not dst.strip(): p.append("empty")
    if re.search(r'ZZPH\d+ZZ|ZZZZ|/{3,}|&{3,}|%{3,}|_{8,}',dst): p.append("corrupt_marker")
    if re.search(r'\b([\w]+)(?:\s+\1){2,}\b',dst,re.I): p.append("repeated_word")
    if collections.Counter(PLACEHOLDER.findall(src)) != collections.Counter(PLACEHOLDER.findall(dst)): p.append("placeholder_mismatch")
    if len(src)>20 and len(dst)>max(120,len(src)*2.5): p.append("overlong")
    letters=sum(c.isalpha() for c in dst)
    odd=sum(not(c.isalnum() or c.isspace() or c in '.,!?;:()[]{}<>%+-_/@#&\'"…—–') for c in dst)
    if odd>max(3,letters//3): p.append("odd_symbols")
    if re.search(r'[ыэё]',dst,re.I): p.append("russian_letters")
    latin=sum('LATIN' in __import__('unicodedata').name(c,'') for c in dst if c.isalpha())
    if letters and latin>letters*.55 and re.search(r'[А-Яа-я]',src): p.append("mostly_latin")
    return p

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("input",type=Path); ap.add_argument("--out",type=Path,default=Path("bg-repair-output"))
    ap.add_argument("--batch-size",type=int,default=16)
    a=ap.parse_args(); a.out.mkdir(parents=True,exist_ok=True)
    with a.input.open(encoding="utf-8-sig",newline="") as f: rows=list(csv.DictReader(f))
    if len(rows)<3500 or not {"russian","bg"}.issubset(rows[0]): raise SystemExit("Input CSV is not the expected complete Bulgarian baseline")
    flagged=[i for i,r in enumerate(rows) if problems(r["russian"],r["bg"])]
    print(f"Loaded {len(rows)} rows; flagged {len(flagged)} for selective repair.",flush=True)
    tokenizer=AutoTokenizer.from_pretrained(MODEL)
    original=torch.load
    def trusted(*args,**kwargs): kwargs["weights_only"]=False; return original(*args,**kwargs)
    torch.load=trusted
    try: model=AutoModelForSeq2SeqLM.from_pretrained(MODEL,torch_dtype=torch.float32,trust_remote_code=False)
    finally: torch.load=original
    model.eval(); torch.set_num_threads(4)
    # Split around placeholders instead of asking the model to reproduce them.
    jobs=[]; layouts={}
    for idx in flagged:
        pieces=SPLIT.split(rows[idx]["russian"]); layout=[]; n=0
        for piece in pieces:
            if not piece: continue
            if PLACEHOLDER.fullmatch(piece): layout.append(("literal",piece))
            else:
                layout.append(("job",n)); jobs.append((idx,n,piece)); n+=1
        layouts[idx]=layout
    translated={}
    start=time.monotonic()
    for pos in range(0,len(jobs),a.batch_size):
        batch=jobs[pos:pos+a.batch_size]; texts=[x[2] for x in batch]
        inp=tokenizer(texts,return_tensors="pt",padding=True,truncation=True,max_length=512)
        with torch.inference_mode():
            out=model.generate(**inp,max_new_tokens=128,num_beams=4,early_stopping=True,
                               repetition_penalty=1.2,no_repeat_ngram_size=3,
                               length_penalty=1.0)
        vals=tokenizer.batch_decode(out,skip_special_tokens=True)
        for (idx,n,_),v in zip(batch,vals): translated[(idx,n)]=v.strip()
        done=min(pos+a.batch_size,len(jobs))
        if done%160==0 or done==len(jobs): print(f"Repaired segments {done}/{len(jobs)}",flush=True)
    repaired=0; remains=[]
    for idx in flagged:
        candidate="".join(part if kind=="literal" else translated.get((idx,part),"") for kind,part in layouts[idx])
        old=rows[idx]["bg"]; why=problems(rows[idx]["russian"],candidate)
        if candidate.strip() and not why:
            rows[idx]["bg"]=candidate; repaired+=1
        else:
            remains.append({"row":idx+2,"source":rows[idx]["russian"],"previous":old,"candidate":candidate,"remaining_issues":why})
    out=a.out/"opus-mt-bg-repaired.csv"
    with out.open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.DictWriter(f,fieldnames=["russian","bg"]);w.writeheader();w.writerows(rows)
    still=[]
    for i,r in enumerate(rows):
        why=problems(r["russian"],r["bg"])
        if why: still.append({"row":i+2,"source":r["russian"],"translation":r["bg"],"issues":why})
    report={"baseline_rows":len(rows),"flagged_for_repair":len(flagged),"repaired_rows":repaired,
            "still_flagged_rows":len(still),"segments_translated":len(jobs),
            "repair_seconds":round(time.monotonic()-start,1),
            "status":"PASS" if not still else "NEEDS_REVIEW"}
    (a.out/"bg-repair-report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    (a.out/"bg-still-flagged.json").write_text(json.dumps(still,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(report,ensure_ascii=False,indent=2),flush=True)
    if still: raise SystemExit(f"{len(still)} Bulgarian rows still need review; see bg-still-flagged.json")
if __name__=="__main__": main()
