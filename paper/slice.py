"""Turn functions seen in a package's tests into standalone programs that print one result."""
import ast,builtins,dis,json,glob,os,sys,io,contextlib,signal,re,warnings; warnings.simplefilter("ignore")
STD={"math","itertools","functools","operator","collections","bisect","heapq","string"}; WORD=re.compile(r"\w+|[^\w\s]")
class No(Exception): pass
def root(pkg): p=f"src/{pkg}"; return p+"/src" if os.path.isdir(p+"/src") else p
trees={}
def tree(f):
    if f not in trees: trees[f]=ast.parse(open(f,encoding="utf8").read())
    return trees[f]
class Strip(ast.NodeTransformer):
    def visit_FunctionDef(s,n):
        s.generic_visit(n); n.returns=None
        for a in n.args.posonlyargs+n.args.args+n.args.kwonlyargs+[x for x in(n.args.vararg,n.args.kwarg) if x]: a.annotation=None
        if n.body and isinstance(n.body[0],ast.Expr) and isinstance(n.body[0].value,ast.Constant) and isinstance(n.body[0].value.value,str): n.body=n.body[1:] or [ast.Pass()]
        return n
    def visit_AnnAssign(s,n): return ast.Assign(targets=[n.target],value=n.value,lineno=0) if n.value else None
def free(code):
    for i in dis.get_instructions(code):
        if i.opname in("LOAD_GLOBAL","LOAD_NAME"): yield i.argval
    for c in code.co_consts:
        if hasattr(c,"co_code"): yield from free(c)
def build(R,f,name):
    out=[]; done={}
    def need(f,name):
        if name in done:
            if done[name]!=f: raise No("clash "+name)
            return
        T=tree(f); hit=None
        body=[]
        for n in T.body: body+= n.body if isinstance(n,(ast.Try,)) else [n]
        for n in body:
            if isinstance(n,(ast.FunctionDef,ast.ClassDef)) and n.name==name: hit=n
            elif isinstance(n,ast.Assign) and len(n.targets)==1 and isinstance(n.targets[0],ast.Name) and n.targets[0].id==name: hit=n
            elif isinstance(n,ast.AnnAssign) and isinstance(n.target,ast.Name) and n.target.id==name and n.value: hit=n
            elif isinstance(n,(ast.Import,ast.ImportFrom)) and any((a.asname or a.name)==name for a in n.names): hit=n
        if hit is None:
            if hasattr(builtins,name): return
            raise No("unresolved "+name)
        if isinstance(hit,(ast.Import,ast.ImportFrom)):
            a=next(a for a in hit.names if (a.asname or a.name)==name)
            if isinstance(hit,ast.Import) or (not hit.level and hit.module.split(".")[0] in STD):
                if (a.name if isinstance(hit,ast.Import) else hit.module).split(".")[0] not in STD: raise No("import "+name)
                done[name]=f; out.append((0,ast.Import([a]) if isinstance(hit,ast.Import) else ast.ImportFrom(hit.module,[a],0))); return
            if a.asname and a.asname!=a.name: raise No("alias")
            base=os.path.dirname(f)
            for _ in range(hit.level-1): base=os.path.dirname(base)
            if not hit.level: base=R
            p=os.path.join(base,*(hit.module or "").split(".")) 
            for c in(p+".py",p+"/__init__.py"):
                if os.path.isfile(c): return need(c,a.name)
            raise No("module")
        n=Strip().visit(ast.fix_missing_locations(ast.parse(ast.unparse(hit)).body[0]))
        if isinstance(n,ast.ClassDef):
            if not(len(n.bases)==1 and isinstance(n.bases[0],ast.Name) and isinstance(getattr(builtins,n.bases[0].id,None),type) and issubclass(getattr(builtins,n.bases[0].id),Exception)): raise No("class "+name)
            n.body=[ast.Pass()]; n.decorator_list=[]
        if isinstance(n,ast.FunctionDef):
            n.decorator_list=[d for d in n.decorator_list if "cache" not in ast.unparse(d)]
            if n.decorator_list: raise No("decorator")
            if any(isinstance(x,(ast.Global,ast.Import,ast.ImportFrom,ast.With)) for x in ast.walk(n)): raise No("construct")
        src=ast.unparse(n)
        if len(src)>4500: raise No("big")
        done[name]=f
        for g in dict.fromkeys(free(compile(src,"x","exec"))):
            if g!=name: need(f,g)
        out.append((2 if isinstance(n,(ast.FunctionDef,ast.ClassDef)) else 1,n))
    need(f,name); return out
class T(Exception): pass
def alarm(*a): raise T()
signal.signal(signal.SIGALRM,alarm)
def show(src,f,args):
    """repr of the result and the number of lines run"""
    g={}; signal.setitimer(signal.ITIMER_REAL,1.0); n=0
    def tr(fr,e,a):
        nonlocal n
        if fr.f_code.co_filename!="slice": return None
        if e=="line": n+=1
        return tr
    try:
        exec(compile(src,"slice","exec"),g); sys.settrace(tr); r=repr(eval(f"{f}({args})",g))
        return r,n
    finally: sys.settrace(None); signal.setitimer(signal.ITIMER_REAL,0)
def floaty(s): return bool(re.search(r"\d\.\d|inf|nan|e-\d",s))
if __name__=="__main__":
    pool=[]; why={}
    for cf in sorted(glob.glob("calls/*.json")):
        pkg=os.path.basename(cf)[:-5]; R=root(pkg)
        for k,calls in json.load(open(cf)).items():
            f,name=k.split("::")
            try:
                parts=build(R,f"{R}/{f}",name); parts=[n for o in(0,1,2) for p,n in parts if p==o]
                src="\n\n".join(ast.unparse(n) for n in parts); nf=sum(isinstance(n,ast.FunctionDef) for n in parts); w=len(WORD.findall(src))
                if nf<1: raise No("none")
                if not 80<=w<=900: raise No("size")
                fn=next(n for n in parts if isinstance(n,ast.FunctionDef) and n.name==name); pos=[a.arg for a in fn.args.posonlyargs+fn.args.args]; dfl=dict(zip(pos[len(pos)-len(fn.args.defaults):],[ast.unparse(d) for d in fn.args.defaults])); kwd={a.arg:ast.unparse(d) if d else None for a,d in zip(fn.args.kwonlyargs,fn.args.kw_defaults)}
                good=[]; bad=0
                for c,r in calls.items():
                    if len(c)>260 or not 1<=len(r)<=40 or r in("True","False","''","[]","()","{}","0","1") or floaty(c) or floaty(r): continue
                    v=eval(c); last=[a for a in pos if repr(v[a])!=dfl.get(a)]; cut=pos.index(last[-1])+1 if last else 0
                    args=", ".join([repr(v[a]) for a in pos[:cut]]+[f"{a}={v[a]!r}" for a in kwd if repr(v[a])!=kwd[a]])
                    try: got,n=show(src,name,args)
                    except BaseException as e: bad+=1; continue
                    if got!=r: bad+=1; continue
                    good.append((n,args,r))
                if bad: raise No("result differs")
                ok=[g for g in good if 25<=g[0]<=250]
                if len(good)<3 or not ok: raise No("too few or too short runs")
                n,args,r=min(ok,key=lambda g:(abs(g[0]-100),g[1]))
                pool.append(dict(pkg=pkg,file=f,name=name,src=src,args=args,result=r,lines_run=n,functions=nf,words=w,checks=[[a,x] for _,a,x in good]))
            except No as e: why[str(e).split()[0]]=why.get(str(e).split()[0],0)+1
            except (T,RecursionError,SyntaxError,KeyError,StopIteration) as e: why[type(e).__name__]=why.get(type(e).__name__,0)+1
    json.dump(pool,open("pool.json","w"),indent=1); print(len(pool),"usable;",why)
    for p in pool: print(p["pkg"],p["name"],"| lines",p["lines_run"],"funcs",p["functions"],"words",p["words"],"checks",len(p["checks"]),"|",p["args"][:50],"->",p["result"])
