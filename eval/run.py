"""Run the fixed local prompt set against a live Ollama model."""
import argparse,json,statistics,time
from collections import defaultdict
from datetime import datetime
from pathlib import Path
import requests
from eval.checks import evaluate

ROOT=Path(__file__).resolve().parent

def run(model,url):
    records=[]
    for item in map(json.loads,(ROOT/"prompts.jsonl").read_text(encoding="utf-8").splitlines()):
        started=time.perf_counter()
        response=requests.post(url.rstrip("/")+"/api/chat",json={"model":model,"stream":False,"think":False,"messages":[{"role":"user","content":item["prompt"]}]},timeout=(3,120))
        response.raise_for_status()
        text=response.json()["message"]["content"]
        checks=evaluate(text,item["checks"])
        records.append({**item,"response":text,"latency_seconds":round(time.perf_counter()-started,3),"checks":checks,"passed":all(c["passed"] for c in checks)})
    return records

def main():
    parser=argparse.ArgumentParser(); parser.add_argument("--model",required=True); parser.add_argument("--url",default="http://localhost:11434"); args=parser.parse_args()
    records=run(args.model,args.url); by=defaultdict(list)
    for record in records: by[record["category"]].append(record)
    summary={category:{"pass_rate":sum(r["passed"] for r in values)/len(values),"median_latency":statistics.median(r["latency_seconds"] for r in values)} for category,values in by.items()}
    output={"model":args.model,"created_at":datetime.now().isoformat(timespec="seconds"),"summary":summary,"records":records}
    out=ROOT/"results"; out.mkdir(exist_ok=True); path=out/f"{args.model.replace(':','-')}-{datetime.now():%Y%m%d-%H%M%S}.json"; path.write_text(json.dumps(output,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(summary,indent=2)); print(f"Saved {path}")
if __name__=="__main__": main()
