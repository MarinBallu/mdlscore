"""Write each function in six equivalent styles. Usage: versions.py functions.json out.json"""
import ast,contextlib,io,json,re,subprocess,sys,tempfile,builtins; from concurrent.futures import ThreadPoolExecutor
from slice import show
MODEL="sonnet"
STYLES=dict(
 short="Rewrite it to use as few tokens as possible.",
 packed="Rewrite it with as few statements as possible, by combining steps into larger expressions. Keep the names descriptive.",
 wordy="Rewrite it in a verbose, heavily structured style: small classes or helper functions, intermediate variables and docstrings.",
 clear="Rewrite it to be as easy to understand as possible.")
ASK="""Here is a Python program.

```python
{}```

{} It must behave the same: `{}` must still be callable with the same arguments and return equal results of the same types. Use only the standard library. Don't include any example calls or prints. Reply with just the code, in one Python code block."""
def rename(src,entry):
    """Meaningless names for everything the program defines, except keyword names used in the entry call."""
    t=ast.parse(src); names={}
    def new(n):
        if n not in names and not n.startswith("__"): names[n]=f"v{len(names)+1}"
    attrs={n.attr for n in ast.walk(t) if isinstance(n,ast.Attribute)}
    for n in ast.walk(t):
        if isinstance(n,(ast.FunctionDef,ast.ClassDef)): new(n.name)
        elif isinstance(n,ast.arg): new(n.arg)
        elif isinstance(n,ast.Name) and isinstance(n.ctx,ast.Store): new(n.id)
        elif isinstance(n,ast.ExceptHandler) and n.name: new(n.name)
    for n in ast.walk(t):
        if isinstance(n,(ast.FunctionDef,ast.ClassDef)): n.name=names.get(n.name,n.name)
        elif isinstance(n,ast.arg): n.arg=names.get(n.arg,n.arg)
        elif isinstance(n,ast.Name): n.id=names.get(n.id,n.id)
        elif isinstance(n,ast.ExceptHandler) and n.name: n.name=names[n.name]
        elif isinstance(n,ast.Nonlocal): n.names=[names.get(x,x) for x in n.names]
        elif isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and (n.func.id in names or n.func.id in names.values()):
            for k in n.keywords: k.arg=names.get(k.arg,k.arg)
    return ast.unparse(t),names
def kw(args,names):
    c=ast.parse(f"f({args})").body[0].value
    for k in c.keywords: k.arg=names.get(k.arg,k.arg)
    return ast.unparse(c)[2:-1]
def check(src,name,checks):
    try: return all(show(src,name,a)[0]==r for a,r in checks)
    except BaseException as e: return False
def eval_print(code):
    b=io.StringIO()
    with contextlib.redirect_stdout(b): exec(compile(code,"p","exec"),{"__name__":"p"})
    return b.getvalue().strip()
def ask(prompt):
    with tempfile.TemporaryDirectory() as d: p=subprocess.run(["claude","-p","--model",MODEL,"--tools","","--output-format","json"],input=prompt,capture_output=True,text=True,cwd=d,timeout=600)
    r=json.loads(p.stdout); m=re.search(r"```(?:python)?\n(.*?)```",r["result"],re.S); return (m[1].strip() if m else ""),r["total_cost_usd"]
def write(t):
    f,style=t
    try: return f["id"],style,ask(ASK.format(f["src"]+"\n",STYLES[style],f["name"]))[0],1
    except Exception as e: print(f["id"],style,"call failed",e,flush=True); return f["id"],style,"",1
if __name__=="__main__":
    F=json.load(open(sys.argv[1])); out=[]; log=[]
    good={}; todo=[(f,s) for f in F for s in STYLES]; by={f["id"]:f for f in F}
    for f in F:
        src,names=rename(f["src"],f["name"]); f["renamed"]=names.get(f["name"],f["name"]); f["rargs"]=kw(f["args"],names)
        ok=check(src,f["renamed"],[[kw(a,names),r] for a,r in f["checks"]]); print("renamed",f["id"],"ok" if ok else "FAILED")
        if ok: good[f["id"],"renamed"]=src
        good[f["id"],"original"]=f["src"]
    for attempt in(1,2,3):
        with ThreadPoolExecutor(8) as ex: got=list(ex.map(write,todo))
        bad=[]
        for (f,s),(i,_,code,_) in zip(todo,got):
            ok=bool(code) and check(code,f["name"],f["checks"]); log.append((i,s,attempt,ok))
            if ok: good[i,s]=code
            else: bad.append((f,s))
        print("attempt",attempt,"failed",[(f["id"],s) for f,s in bad],flush=True); todo=bad
    for f in F:
        for s in("original","renamed",*STYLES):
            if (f["id"],s) not in good: continue
            call=f"{f['renamed']}({f['rargs']})" if s=="renamed" else f"{f['name']}({f['args']})"
            code=good[f["id"],s].rstrip()+f"\n\n\nprint({call})\n"; out.append(dict(id=f"{f['id']}-{s}",group=f["id"],style=s,code=code,answer=eval_print(code)))
        assert len({o["answer"] for o in out if o["group"]==f["id"]})==1,f["id"]
    json.dump(out,open(sys.argv[2],"w"),indent=1); json.dump(log,open(sys.argv[2]+".log","w")); print(len(out),"versions of",len(F),"functions")
