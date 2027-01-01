"""pytest plugin: record calls to module-level functions whose arguments and result are plain data."""
import sys,os,json,ast,atexit,threading
ROOT=os.environ["CAP_ROOT"]; OUT=os.environ["CAP_OUT"]; seen={}; stack={}; names={}
def key(code):
    k=names.get(code)
    if k is None:
        f=code.co_filename; q=code.co_qualname
        ok=f.startswith(ROOT) and "test" not in f[len(ROOT):].lower() and "." not in q and "<" not in q and not code.co_flags&(0x20|0x80|0x200)
        k=names[code]=(os.path.relpath(f,ROOT)+"::"+q) if ok else ""
    return k
def plain(x,d=0):
    t=type(x)
    if t in(int,str,bool,type(None),float): return t is not str or len(x)<200
    if t in(tuple,list,set): return d<4 and len(x)<60 and all(plain(y,d+1) for y in x)
    if t is dict: return d<4 and len(x)<60 and all(plain(y,d+1) for kv in x.items() for y in kv)
    return False
def prof(frame,event,arg):
    if event=="call":
        k=key(frame.f_code)
        if not k or len(seen.setdefault(k,{}))>=150: return
        c=frame.f_code
        if c.co_flags&0xC: return
        n=c.co_argcount+c.co_kwonlyargcount; v=[frame.f_locals.get(a) for a in c.co_varnames[:n]]
        if all(map(plain,v)): stack[id(frame)]=(k,repr(dict(zip(c.co_varnames[:n],v))))
    elif event=="return":
        s=stack.pop(id(frame),None)
        if s and plain(arg) and arg is not None: seen[s[0]][s[1]]=repr(arg)
def pytest_collection_finish(session): sys.setprofile(prof)
def pytest_unconfigure(config):
    sys.setprofile(None); json.dump({k:v for k,v in seen.items() if v},open(OUT,"w"))
