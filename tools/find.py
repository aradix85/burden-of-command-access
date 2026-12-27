r"""Look up a function or class and say how far what you read can be trusted.

    mod\start\start.exe tools\find.py update_txt
    ... tools\find.py Hex.get_map_xy get_txt          several names in one run; Class.name is
                                                      that class only
    ... tools\find.py ModalInterface --source          also print the decompiled source
    ... tools\find.py gen_and_prep_ChoicesColI --dis   also print the disassembly of the live bytecode

This is the tool for building the mod. For every definition with that name it says which module it
lives in and whether the live build still matches the decompiled source of release 1.1.10, function
by function. Where they differ or cannot be compared, the disassembly of the live bytecode is the
last word: it is always complete and exact.

It also carries what the other tools need from the live build, so that none of them depends on the
decompilation for a fact the bytecode can give: exact identifiers per module and the class graph.
"""
import collections
import dis
import io
import os
import re
import sys
import textwrap

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE, 'mod'))
SOURCES = os.path.join(BASE, 'decompiled')


def modules():
    """(the exe as boot.py read it, {short module name: its name in the PYZ}) for every hex_game
    module with code. Only under the game's Python, where start.exe started us through boot.py:
    marshal and dis read the bytecode of their own version alone."""
    import boot
    out = {}
    for name, (kind, _, _) in boot.archive.toc.items():
        if name.startswith('hex_game') and kind != boot.NAMESPACE_PACKAGE:
            short = name[len('hex_game.'):] if name != 'hex_game' else name
            out[short.replace('.', '__')] = name
    return boot.archive, out


def codeobject(archive, name):
    return archive.code(name)


def release(d, places):
    """The game's release as '1.1.37', from the numbers its _version module hands to Version()."""
    numbers = None
    for x in dis.get_instructions(codeobject(d, places['_version'])):
        if x.argval == 'Version' and x.opname.startswith('LOAD_'):
            numbers = []
        elif numbers is not None and x.opname.startswith('CALL'):
            return '.'.join(numbers)
        elif numbers is not None and type(x.argval) is int:
            numbers.append(str(x.argval))


def loop(co, path=''):
    """Every nested code object, by full dotted path starting at <module>."""
    name = path + co.co_name
    yield name, co
    for k in co.co_consts:
        if hasattr(k, 'co_code'):
            yield from loop(k, name + '.')


def identifiers(co):
    """Every name a module defines, uses or carries as a string constant - exact, from the code
    objects. Scanning the raw marshal bytes instead glues the next type byte onto a name
    (CasualtiesChangeSprite reads as CasualtiesChangeSpriteFN), which reports live names as gone."""
    seen = set()
    for _, sub in loop(co):
        seen.add(sub.co_name)
        seen.update(sub.co_names, sub.co_varnames, sub.co_freevars, sub.co_cellvars)
        seen.update(k for k in sub.co_consts if isinstance(k, str))
    return seen


def class_statements(co):
    """(class name, [base names]) for every class statement directly in this code object.
    Bases are reduced to their last dotted part; keyword arguments such as metaclass= are dropped.

    Written against what every Python since 3.11 does rather than against one version's opcodes:
    the class body is made into a function, the name follows as a string constant, then one value
    is pushed per argument, and a call ends it. Only the names of the keywords travel differently:
    as KW_NAMES before the call, or as a tuple constant that CALL_KW pops."""
    ins = [x for x in dis.get_instructions(co) if x.opname not in ('EXTENDED_ARG', 'CACHE')]
    for i, x in enumerate(ins):
        if x.opname != 'LOAD_BUILD_CLASS':
            continue
        j = next(k for k in range(i, len(ins)) if ins[k].opname == 'MAKE_FUNCTION')
        j = next(k for k in range(j, len(ins)) if ins[k].opcode in dis.hasconst)
        name = ins[j].argval
        pushed, keywords = [], 0  # one entry per value on the stack; None where it is not a name
        constant = ()  # the last constant pushed: for CALL_KW that is the tuple of keyword names
        for y in ins[j + 1:]:
            if y.opname == 'KW_NAMES':
                keywords = len(y.argval)
            elif y.opname == 'CALL_KW':
                keywords = len(constant)
                pushed.pop()
                break
            elif y.opname in ('PRECALL', 'CALL'):
                break
            elif y.opname in ('LOAD_ATTR', 'LOAD_METHOD'):
                pushed[-1] = y.argval
            elif y.opcode in dis.hasconst:
                constant = y.argval
                pushed.append(None)
            elif y.opname.startswith('LOAD_SMALL_INT'):
                pushed.append(None)
            elif y.opname.startswith('LOAD_'):
                pushed.extend(y.argval if isinstance(y.argval, tuple) else [y.argval])
            elif y.opname in ('BINARY_SUBSCR', 'BINARY_OP'):  # Generic[T] leaves Generic
                pushed.pop()
        yield name, [b for b in pushed[:len(pushed) - keywords] if b is not None]


def class_graph():
    """class name -> set of base class names, from the live bytecode. A name defined in more than
    one place gets the union of its bases."""
    data, places = modules()
    graph = {}
    for module in sorted(places):
        for _, sub in loop(codeobject(data, places[module])):
            for name, bases in class_statements(sub):
                graph.setdefault(name, set()).update(bases)
    return graph


def source(module, path):
    """(line number, text) of a definition in the decompiled file, by full path so that two
    methods of the same name in one file are not confused. Line based, so it also works in files
    Python cannot parse."""
    file = os.path.join(SOURCES, 'decompiled_%s.py' % module)
    if not os.path.exists(file):
        return None
    want = path.split('.')[1:]  # the first part is <module>
    if not want:
        return None
    lines = open(file, encoding='utf-8', errors='replace').readlines()
    head = re.compile(r'^(\s*)(?:async\s+)?(?:def|class)\s+(\w+)')
    stack = []
    for i, line in enumerate(lines):
        m = head.match(line)
        if not m:
            continue
        indent = len(m.group(1))
        while stack and stack[-1][0] >= indent:
            stack.pop()
        stack.append((indent, m.group(2)))
        if [name for _, name in stack] != want:
            continue
        out = [line]
        for following in lines[i + 1:]:
            if following.strip() and len(following) - len(following.lstrip()) <= indent:
                break
            out.append(following)
        return i + 1, ''.join(out)
    return None


_OPERAND = set(dis.hasname) | set(dis.hasconst) | set(dis.haslocal) | set(dis.hasfree)


def fingerprint(co):
    """What a function does, without where it sits: every instruction with the name or constant it
    uses, and the same for every nested code object. Compiler padding does not count, and neither
    do co_names and co_consts as lists: the compiler drops unreachable code but keeps its names and
    constants there, so the live function carries remnants of dead debug lines that no decompiler
    can see."""
    ops = collections.Counter()
    for x in dis.get_instructions(co):
        if x.opname in ('NOP', 'EXTENDED_ARG', 'CACHE', 'RESUME'):
            continue
        if hasattr(x.argval, 'co_code'):
            ops[x.opname, '<code>'] += 1
        elif isinstance(x.argval, frozenset):  # its repr follows the hash seed of the process
            ops[x.opname, repr(sorted(map(repr, x.argval)))] += 1
        elif x.opcode in _OPERAND:
            ops[x.opname, repr(x.argval)] += 1
        else:
            ops[x.opname, ''] += 1
    kids = sorted((k.co_name, fingerprint(k)) for k in co.co_consts if hasattr(k, 'co_code'))
    return sorted(ops.items()), kids


_COMPILED = {}


def compiled_module(module):
    """The decompiled file compiled as a whole, or None if Python cannot parse it."""
    if module not in _COMPILED:
        file = os.path.join(SOURCES, 'decompiled_%s.py' % module)
        try:
            text = open(file, encoding='utf-8', errors='replace').read()
            _COMPILED[module] = dict(loop(compile(text, module, 'exec')))
        except (SyntaxError, FileNotFoundError):
            _COMPILED[module] = None
    return _COMPILED[module]


def matches_source(module, path, live):
    """True if the live function does what the decompiled source of that definition does, False if
    not, None if the two cannot be compared.

    The function is taken from the decompiled file compiled as a whole. Where that file does not
    parse, the definition is compiled on its own behind the file's import lines: Python calls a
    method on an imported module differently from one on any other object, so without the imports
    the same source gives different bytecode. A definition nested deeper than a method cannot be
    compiled on its own without getting its closures wrong, so that one stays None. Class bodies
    are not functions and are not compared: they would differ whenever any one method differs."""
    if not live.co_flags & 0x1:  # CO_OPTIMIZED: functions have it, class and module bodies do not
        return None
    whole = compiled_module(module)
    if whole is not None:
        parent = whole.get(path.rpartition('.')[0])
        if parent is not None and parent.co_flags & 0x1:
            return None  # nested in a function: compared as part of that function
        mine = whole.get(path)
        return None if mine is None else fingerprint(mine) == fingerprint(live)
    parts = path.split('.')
    if len(parts) not in (2, 3):
        return None
    found = source(module, path)
    if found is None:
        return None
    text = textwrap.dedent(found[1])
    if len(parts) == 3:  # a method: compile it inside a class of the same name, for super() and mangling
        text = 'class %s:\n%s' % (parts[1], textwrap.indent(text, '    '))
    file = os.path.join(SOURCES, 'decompiled_%s.py' % module)
    imports = [line for line in open(file, encoding='utf-8', errors='replace')
               if line.startswith(('import ', 'from '))]
    try:
        compiled = compile(''.join(imports) + text, module, 'exec')
    except SyntaxError:
        return None
    for p, sub in loop(compiled):
        if p == path:
            return fingerprint(sub) == fingerprint(live)
    return None


def disassemble(co):
    buf = io.StringIO()
    dis.dis(co, file=buf)
    return buf.getvalue()


VERDICT = {True: 'matches the decompiled source',
           False: 'DIFFERS from the decompiled source - read it with --dis',
           None: 'cannot be compared with the source - read it with --dis'}


def main():
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    flags = {a for a in sys.argv[1:] if a.startswith('--')}
    if not args:
        sys.exit(__doc__)
    data, places = modules()

    found = set()
    for module in sorted(places):
        for path, sub in loop(codeobject(data, places[module])):
            asked = [a for a in args if ('.' + path).endswith('.' + a)]
            if not asked:
                continue
            found.update(asked)
            print('=' * 72)
            print('%s  in module %s' % (path, module))
            print('  live build:   %s' % VERDICT[matches_source(module, path, sub)])
            print('  bytecode:     %d instructions, %d arguments, line %d in the original'
                  % (len(sub.co_code) // 2, sub.co_argcount, sub.co_firstlineno))

            src = source(module, path)
            if src and '--source' in flags:
                print('\n--- decompiled source (line %d) ---' % src[0])
                print(src[1].rstrip())
            elif src:
                print('  source is at line %d of decompiled\\decompiled_%s.py' % (src[0], module))
            else:
                print('  no source found in the decompiled file')

            if '--dis' in flags:
                print('\n--- disassembly of the live bytecode ---')
                print(disassemble(sub))

    for name in args:
        if name not in found:
            print('%s not found in the bytecode of any hex_game module' % name)


if __name__ == '__main__':
    main()
