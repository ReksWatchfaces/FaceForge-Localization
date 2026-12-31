#!/usr/bin/env python3
"""Full-corpus CPU benchmark for Helsinki-NLP OPUS-MT; does not modify the APK."""
import argparse, csv, gc, json, re, time
from pathlib import Path
import torch
from transformers import AutoTokenizer, AutoModelForSeq2SeqLM

LITERAL = re.compile(r'const-string(?:/jumbo)?\s+([vp]\d+),\s*("(?:\\.|[^"\\])*")')
CYRILLIC = re.compile(r"[А-Яа-яЁё]")
PLACEHOLDER = re.compile(r'%(?:\d+\$)?[-#+ 0,(]*\d*(?:\.\d+)?[a-zA-Z]|\{[A-Za-z0-9_.-]+\}|\\[nrt]|\[[A-Z][A-Z0-9_]*\]')
MODELS = {"bg":"Helsinki-NLP/opus-mt-ru-bg","en":"Helsinki-NLP/opus-mt-ru-en","es":"Helsinki-NLP/opus-mt-ru-es"}

def extract(root):
    found=set()
    for base in root.glob("smali*/ru/sheriff79/faceforge"):
        for path in base.rglob("*.smali"):
            for line in path.read_text(encoding="utf-8",errors="replace").splitlines():
                m=LITERAL.search(line)
                if not m: continue
                try: value=json.loads(m.group(2))
                except Exception: continue
                if CYRILLIC.search(value) or value in {
                    "About App","About application","My Number","О.Приложение","О приложение","О приложении",
                    "von","Superfat","С sheriff's","Fatty","Стрелба","Стрелци.","Стрелци","Стрелки","Стрелки.",
                    "Digital","Analog","Цифров","Цифровой","Night","Squares","Glowing","Капката","Капля",
                    "Sperfat","Antique Brass","Antique Brass Finish","Serifs","S Serifs","Glowing Power",
                    "Neez","Neon","Counter-odmeter","Counter-odometer","Counter Odometer","Drop","Hybrid"
                }: found.add(value)
    for p in root.glob("smali*/androidx/compose/ui/spatial/RectList.smali"):
        for line in p.read_text(encoding="utf-8",errors="replace").splitlines():
            m=LITERAL.search(line)
            if m:
                try:
                    v=json.loads(m.group(2))
                    if CYRILLIC.search(v): found.add(v)
                except Exception: pass
    return sorted(found)

def translate_all(strings, lang, outdir, batch_size):
    model_id=MODELS[lang]
    print(f"Loading {model_id}",flush=True)
    t0=time.monotonic()
    tokenizer=AutoTokenizer.from_pretrained(model_id)
    # OPUS-MT's official Helsinki-NLP checkpoints use legacy PyTorch serialization.
    # Transformers 5.x explicitly requests weights_only=True, which rejects this
    # trusted legacy checkpoint format. Restrict the compatibility override to
    # this allowlisted official model load, then immediately restore torch.load.
    if not model_id.startswith("Helsinki-NLP/opus-mt-"):
        raise RuntimeError(f"Refusing legacy checkpoint loading for untrusted model: {model_id}")
    original_torch_load = torch.load
    def load_trusted_legacy_checkpoint(*args, **kwargs):
        kwargs["weights_only"] = False
        return original_torch_load(*args, **kwargs)
    torch.load = load_trusted_legacy_checkpoint
    try:
        model=AutoModelForSeq2SeqLM.from_pretrained(model_id, torch_dtype=torch.float32, trust_remote_code=False)
    finally:
        torch.load = original_torch_load
    model.eval()
    load_sec=time.monotonic()-t0
    translated=[]
    bad=[]
    torch.set_num_threads(4)
    for start in range(0,len(strings),batch_size):
        batch=strings[start:start+batch_size]
        protected=[]; token_maps=[]
        for source in batch:
            saved=[]
            def sub(m):
                token=f"ZZQPH{len(saved):04d}QZZ"
                saved.append((token,m.group(0)))
                return token
            protected.append(PLACEHOLDER.sub(sub,source))
            token_maps.append(saved)
        inputs=tokenizer(protected,return_tensors="pt",padding=True,truncation=True,max_length=512)
        with torch.inference_mode():
            output=model.generate(**inputs,max_new_tokens=256,num_beams=1)
        values=tokenizer.batch_decode(output,skip_special_tokens=True)
        for source,value,saved in zip(batch,values,token_maps):
            for token,original in saved:
                if token not in value:
                    bad.append({"language":lang,"source":source,"issue":f"placeholder lost: {original}","translation":value})
                value=value.replace(token,original)
            if not value.strip():
                bad.append({"language":lang,"source":source,"issue":"empty translation","translation":value})
            translated.append(value)
        done=min(start+batch_size,len(strings))
        if done%240==0 or done==len(strings):
            print(f"{lang}: {done}/{len(strings)}",flush=True)
    del model,tokenizer
    gc.collect()
    elapsed=time.monotonic()-t0
    return translated, {"model":model_id,"load_seconds":round(load_sec,1),"total_seconds":round(elapsed,1),"strings":len(strings),"strings_per_second":round(len(strings)/max(elapsed,0.01),2)}, bad

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("decoded",type=Path)
    ap.add_argument("--out",type=Path,default=Path("opus-mt-test-output"))
    ap.add_argument("--batch-size",type=int,default=12)
    ap.add_argument("--languages",nargs="+",choices=tuple(MODELS),default=["en","es"],help="Languages to translate; use en es to preserve an existing Bulgarian translation.")
    args=ap.parse_args()
    strings=extract(args.decoded)
    print(f"Extracted {len(strings)} unique UI strings using the FaceForge localization selector.",flush=True)
    if len(strings)<3500:
        raise SystemExit(f"Corpus unexpectedly small ({len(strings)}); refusing to call this a full test")
    args.out.mkdir(parents=True,exist_ok=True)
    all_rows={s:{"russian":s} for s in strings}
    metrics={"unique_strings":len(strings),"languages":{}}
    all_bad=[]
    for lang in args.languages:
        values,stats,bad=translate_all(strings,lang,args.out,args.batch_size)
        metrics["languages"][lang]=stats
        all_bad.extend(bad)
        for source,value in zip(strings,values): all_rows[source][lang]=value
        with (args.out/f"opus-mt-{lang}.csv").open("w",encoding="utf-8-sig",newline="") as f:
            w=csv.writer(f); w.writerow(["russian",lang]); w.writerows((s,v) for s,v in zip(strings,values))
    with (args.out/"opus-mt-all-languages.csv").open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.writer(f); w.writerow(["russian","bulgarian","english","spanish"])
        for s in strings: w.writerow([s,all_rows[s].get("bg",""),all_rows[s].get("en",""),all_rows[s].get("es","")])
    metrics["issues"]=len(all_bad)
    metrics["languages_requested"]=args.languages
    metrics["all_strings_translated"]=all(all(all_rows[s].get(x,"").strip() for x in args.languages) for s in strings)
    metrics["total_model_seconds"]=round(sum(x["total_seconds"] for x in metrics["languages"].values()),1)
    (args.out/"opus-mt-metrics.json").write_text(json.dumps(metrics,ensure_ascii=False,indent=2),encoding="utf-8")
    (args.out/"opus-mt-issues.json").write_text(json.dumps(all_bad,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(metrics,ensure_ascii=False,indent=2),flush=True)
    if metrics["issues"]:
        raise SystemExit(f"OPUS-MT benchmark found {metrics['issues']} placeholder/empty-output issues")
if __name__=="__main__": main()
