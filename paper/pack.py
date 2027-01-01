"""Rewrite a program mechanically: the same operations in fewer statements, or in more.

pack    folds a value into the statement that uses it, a loop that builds a collection into
        a comprehension, neighbouring assignments into one, and if/else into an expression.
unpack  gives every intermediate value its own statement.

Each single step is kept only if `check` accepts the program it gives.
"""
import ast
import copy

SCOPES = (ast.FunctionDef, ast.Lambda, ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)
EMPTY = {"[]": ast.ListComp, "set()": ast.SetComp, "{}": ast.DictComp}


def strip(source):
    """The same program without comments and docstrings, in a uniform layout."""
    tree = ast.parse(source)
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.ClassDef)) and ast.get_docstring(node) is not None:
            node.body = node.body[1:] or [ast.Pass()]
    return ast.unparse(tree)


def statements(source):
    return sum(isinstance(n, ast.stmt) for n in ast.walk(ast.parse(source)))


def slots(node):
    """The expressions a node always evaluates, once, as (parent, field, index), in order."""
    if isinstance(node, SCOPES[2:]):
        found = [(node.generators[0], "iter", None)]
    elif isinstance(node, SCOPES):
        found = []
    elif isinstance(node, ast.BoolOp):
        found = [(node, "values", 0)]
    elif isinstance(node, ast.IfExp):
        found = [(node, "test", None)]
    elif isinstance(node, ast.Compare):
        found = [(node, "left", None), (node, "comparators", 0)]
    elif isinstance(node, ast.Dict):
        found = [(node, f, i) for i, k in enumerate(node.keys) for f in ("keys", "values") if f == "values" or k]
    elif isinstance(node, (ast.If, ast.Return, ast.Expr, ast.Assign, ast.AugAssign, ast.For)):
        field = {ast.If: "test", ast.For: "iter"}.get(type(node), "value")
        found = [(node, field, None)] if getattr(node, field) else []
        if isinstance(node, ast.Assign):
            found += [(node, "targets", i) for i in range(len(node.targets))]
    elif isinstance(node, ast.expr):
        found = []
        for field, value in ast.iter_fields(node):
            if isinstance(value, ast.expr):
                found.append((node, field, None))
            elif isinstance(value, list):
                for i, item in enumerate(value):
                    if isinstance(item, ast.expr):
                        found.append((node, field, i))
                    elif isinstance(item, ast.keyword):
                        found.append((item, "value", None))
    else:
        found = []
    return found


def get(slot):
    parent, field, index = slot
    value = getattr(parent, field)
    return value if index is None else value[index]


def put(slot, new):
    parent, field, index = slot
    if index is None:
        setattr(parent, field, new)
    else:
        getattr(parent, field)[index] = new


def walk(node):
    """Every slot below a node, outermost first, in evaluation order."""
    for slot in slots(node):
        yield slot
        yield from walk(get(slot))


def uses(node, name):
    return [n for n in ast.walk(node) if isinstance(n, ast.Name) and n.id == name]


def target(statement):
    """The name a plain assignment sets."""
    if isinstance(statement, ast.Assign) and len(statement.targets) == 1 and isinstance(statement.targets[0], ast.Name):
        return statement.targets[0].id


def fold_value(first, second, function):
    """x = a; b(x)  ->  b(a), or b((x := a)) if x is used again."""
    name = target(first)
    if not name:
        return None
    first, second = copy.deepcopy((first, second))
    for slot in walk(second):
        found = get(slot)
        if isinstance(found, ast.Name) and found.id == name and isinstance(found.ctx, ast.Load):
            total = uses(function, name)
            loads = [n for n in total if isinstance(n.ctx, ast.Load)]
            argument = any(a.arg == name for a in ast.walk(function) if isinstance(a, ast.arg))
            alone = len(loads) == 1 and len(total) == 2 and not argument
            replaced = target(second) == name and len(uses(second.value, name)) == 1
            value = first.value
            put(slot, value if alone or replaced else ast.NamedExpr(ast.Name(name, ast.Store()), value))
            return [second]
    return None


def fold_choice(first, second, function):
    """if c: return a; return b  ->  return a if c else b, and the same for assignments."""
    if not isinstance(first, ast.If) or len(first.body) != 1:
        return None
    after = first.orelse or ([second] if second else [])
    if len(after) != 1:
        return None
    yes, no = first.body[0], after[0]
    if isinstance(yes, ast.Return) and isinstance(no, ast.Return) and yes.value and no.value:
        folded = ast.Return(ast.IfExp(first.test, yes.value, no.value))
    elif first.orelse and target(yes) and target(yes) == target(no):
        folded = ast.Assign(yes.targets, ast.IfExp(first.test, yes.value, no.value), lineno=0)
    else:
        return None
    return [folded, second] if first.orelse and second else [folded]


def fold_loop(first, second, function):
    """r = []; for x in y: r.append(x)  ->  r = [x for x in y], and the same for sets and dicts."""
    name = target(first)
    kind = EMPTY.get(ast.unparse(first.value)) if name else None
    generators, body = [], second
    while isinstance(body, (ast.For, ast.If)) and not body.orelse and len(body.body) == 1:
        if isinstance(body, ast.For):
            generators.append(ast.comprehension(body.target, body.iter, [], 0))
        elif generators:
            generators[-1].ifs.append(body.test)
        else:
            return None
        body = body.body[0]
    if not kind or not generators:
        return None
    if kind is ast.DictComp:
        if not (isinstance(body, ast.Assign) and isinstance(body.targets[0], ast.Subscript)
                and ast.unparse(body.targets[0].value) == name):
            return None
        value = ast.DictComp(body.targets[0].slice, body.value, generators)
    else:
        method = "append" if kind is ast.ListComp else "add"
        call = body.value if isinstance(body, ast.Expr) else None
        if not (isinstance(call, ast.Call) and ast.unparse(call.func) == f"{name}.{method}"):
            return None
        value = kind(call.args[0], generators)
    return None if uses(value, name) else [ast.Assign(first.targets, value, lineno=0)]


def fold_assignments(first, second, function):
    """x = a; y = b  ->  x, y = a, b"""
    def parts(statement):
        if target(statement):
            return [statement.targets[0]], [statement.value]
        if (isinstance(statement, ast.Assign) and len(statement.targets) == 1
                and isinstance(statement.targets[0], ast.Tuple) and isinstance(statement.value, ast.Tuple)
                and all(isinstance(n, ast.Name) for n in statement.targets[0].elts)
                and len(statement.targets[0].elts) == len(statement.value.elts)):
            return statement.targets[0].elts, statement.value.elts
    one, two = parts(first), parts(second)
    if not one or not two or any(uses(second, name.id) for name in one[0]):
        return None
    return [ast.Assign([ast.Tuple(one[0] + two[0], ast.Store())], ast.Tuple(one[1] + two[1], ast.Load()), lineno=0)]


def expression(block):
    """A block as one expression, or None if it can't be."""
    values = []
    for statement in block:
        if isinstance(statement, ast.Pass):
            continue
        if isinstance(statement, ast.Expr):
            value = statement.value
        elif target(statement):
            value = ast.NamedExpr(statement.targets[0], statement.value)
        elif isinstance(statement, ast.AugAssign) and isinstance(statement.target, ast.Name):
            name = statement.target.id
            value = ast.NamedExpr(ast.Name(name, ast.Store()),
                                  ast.BinOp(ast.Name(name, ast.Load()), statement.op, statement.value))
        elif isinstance(statement, ast.If):
            yes, no = expression(statement.body), expression(statement.orelse)
            value = yes and no and ast.IfExp(statement.test, yes, no)
        else:
            value = None
        if value is None or any(isinstance(n, (ast.Yield, ast.YieldFrom)) for n in ast.walk(value)):
            return None
        values.append(value)
    if not values:
        return ast.Constant(None)
    return values[0] if len(values) == 1 else ast.Tuple(values, ast.Load())


def fold_branches(first, second, function):
    """if c: a; b  ->  (a, b) if c else None"""
    value = expression([first]) if isinstance(first, ast.If) else None
    return value and [ast.Expr(value)] + ([second] if second else [])


def blocks(function):
    for node in ast.walk(function):
        for field in ("body", "orelse"):
            if isinstance(getattr(node, field, None), list):
                yield getattr(node, field)


def packings(tree):
    """Every program one fold away, the most ordinary folds first."""
    for fold in (fold_loop, fold_choice, fold_value, fold_assignments, fold_branches):
        yield from folded(tree, fold)


def folded(tree, fold):
    for f, function in enumerate(tree.body):
        if not isinstance(function, ast.FunctionDef):
            continue
        for b, block in enumerate(blocks(function)):
            for i, first in enumerate(block):
                second = block[i + 1] if i + 1 < len(block) else None
                if second is None and fold not in (fold_choice, fold_branches):
                    continue
                new = fold(first, second, function)
                if new:
                    changed = copy.deepcopy(tree)
                    list(blocks(changed.body[f]))[b][i:i + 2] = copy.deepcopy(new)
                    yield changed


def unpackings(tree):
    """Every program in which one more intermediate value has its own statement."""
    used = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
    name = next(f"t{i}" for i in range(1, 1000) if f"t{i}" not in used)
    for f, function in enumerate(tree.body):
        if not isinstance(function, ast.FunctionDef):
            continue
        for b, block in enumerate(blocks(function)):
            for i, statement in enumerate(block):
                top = 0 if isinstance(statement, (ast.Assign, ast.Return, ast.Expr, ast.AugAssign)) else None
                for s, slot in enumerate(walk(statement)):
                    value = get(slot)
                    if s == top or not isinstance(value, (ast.Call, ast.BinOp, ast.Compare, ast.BoolOp, ast.Subscript,
                                                          ast.IfExp, *SCOPES[2:])) or isinstance(
                            getattr(value, "ctx", None), ast.Store):
                        continue
                    if any(get(inner) is not value and isinstance(get(inner), (ast.Call, ast.BinOp, ast.Compare, ast.BoolOp,
                           ast.Subscript, ast.IfExp, *SCOPES[2:])) for inner in walk(value)):
                        continue  # the inner values go first
                    changed = copy.deepcopy(tree)
                    new_block = list(blocks(changed.body[f]))[b]
                    slot = list(walk(new_block[i]))[s]
                    new_block.insert(i, ast.Assign([ast.Name(name, ast.Store())], get(slot), lineno=0))
                    put(slot, ast.Name(name, ast.Load()))
                    yield changed


def rewrite(source, steps, check):
    """Take the first acceptable step again and again. Returns the program and the number of steps."""
    count, refused = 0, set()
    while True:
        for tree in steps(ast.parse(source)):
            new = ast.unparse(ast.fix_missing_locations(tree))
            if new in refused or new == source:
                continue
            if check(new):
                source, count = new, count + 1
                break
            refused.add(new)
        else:
            return source, count
