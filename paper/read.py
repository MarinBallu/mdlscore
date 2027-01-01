"""Ask a Claude model what each program prints. Usage: read.py programs.json out.jsonl model readings [workers]"""
import json,subprocess,sys,os,tempfile,threading; from concurrent.futures import ThreadPoolExecutor
PROMPT="What does this Python program print? Reply with just what it prints.\n\n```python\n{}```\n"
def ask(code,model):
    with tempfile.TemporaryDirectory() as d:
        p=subprocess.run(["claude","-p","--model",model,"--tools","","--output-format","json"],input=PROMPT.format(code),capture_output=True,text=True,cwd=d,timeout=600)
    return json.loads(p.stdout)
if __name__=="__main__":
    src,out,model,n=sys.argv[1:5]; W=int(sys.argv[5]) if len(sys.argv)>5 else 8; P=json.load(open(src)); done=set(); lock=threading.Lock()
    if os.path.exists(out): done={(r["id"],r["reading"]) for r in map(json.loads,open(out))}
    todo=[(p,k) for k in range(int(n)) for p in P if (p["id"],k) not in done]
    def go(t):
        p,k=t
        try:
            r=ask(p["code"],model); u=r["usage"]; a=(r.get("result") or "").strip().strip("`").strip()
            row=dict(id=p["id"],reading=k,model=list(r["modelUsage"])[0],output_tokens=u["output_tokens"],thinking_tokens=u.get("output_tokens_details",{}).get("thinking_tokens"),input_tokens=u["input_tokens"]+u["cache_creation_input_tokens"]+u["cache_read_input_tokens"],answer=a[:300],correct=a==p["answer"],stop=r["stop_reason"],error=r["is_error"],usd=r["total_cost_usd"])
        except Exception as e: print("failed",p["id"],k,type(e).__name__,str(e)[:150],flush=True); return
        if row["error"]: print("error",p["id"],k,row["answer"],flush=True); return
        with lock: open(out,"a").write(json.dumps(row)+"\n")
    list(ThreadPoolExecutor(W).map(go,todo)); print("done",len(todo))
