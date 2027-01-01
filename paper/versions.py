"""Write each function in six equivalent styles. Usage: versions.py functions.json out.json"""
import ast,json,re,subprocess,sys,tempfile,builtins; from concurrent.futures import ThreadPoolExecutor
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
        elif isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id in names.values():
            for k in n.keywords: k.arg=names.get(k.arg,k.arg)
    return ast.unparse(t),names
def kw(args,names):
    c=ast.parse(f"f({args})").body[0].value
    for k in c.keywords: k.arg=names.get(k.arg,k.arg)
    return ast.unparse(c)[2:-1]
def check(src,name,checks):
    try: return all(show(src,name,a)[0]==r for a,r in checks)
    except BaseException as e: return False
def ask(prompt):
    with tempfile.TemporaryDirectory() as d: p=subprocess.run(["claude","-p","--model",MODEL,"--tools","","--output-format","json"],input=prompt,capture_output=True,text=True,cwd=d,timeout=600)
    r=json.loads(p.stdout); m=re.search(r"```(?:python)?\n(.*?)```",r["result"],re.S); return (m[1].strip() if m else ""),r["total_cost_usd"]
def write(t):
    f,style=t
    for attempt in(1,2,3):
        try: code,usd=ask(ASK.format(f["src"]+"\n",STYLES[style],f["name"]))
        except Exception as e: print(f["id"],style,"call failed",e,flush=True); continue
        if code: return f["id"],style,code,attempt
    return f["id"],style,"",attempt
