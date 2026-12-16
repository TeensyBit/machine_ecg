"""Minimal s-expression parser/serialiser for KiCad files."""
import re

_tok = re.compile(r'\s*(\(|\)|"(?:[^"\\]|\\.)*"|[^\s()"]+)')


def parse(text):
    pos = 0
    stack = [[]]
    for m in _tok.finditer(text):
        t = m.group(1)
        if t == '(':
            stack.append([])
        elif t == ')':
            x = stack.pop()
            stack[-1].append(x)
        elif t.startswith('"'):
            stack[-1].append(Str(bytes(t[1:-1], 'utf-8').decode('unicode_escape') if '\\' in t else t[1:-1]))
        else:
            stack[-1].append(t)
    return stack[0][0] if len(stack[0]) == 1 else stack[0]


class Str(str):
    pass


def q(s):
    return '"' + str(s).replace('\\', '\\\\').replace('"', '\\"') + '"'


def dump(x, ind=0):
    """Serialise nested lists. Str -> quoted, str -> bare."""
    if isinstance(x, list):
        if not x:
            return '()'
        flat = ' '.join(dump(i) for i in x)
        if len(flat) < 100 and '\n' not in flat:
            return '(' + flat + ')'
        pad = '\t' * (ind + 1)
        head = dump(x[0]) if not isinstance(x[0], list) else ''
        out = '(' + head
        for i in x[1:] if head else x:
            out += '\n' + pad + dump(i, ind + 1)
        return out + '\n' + '\t' * ind + ')'
    if isinstance(x, Str):
        return q(x)
    return str(x)


def find(node, name):
    return [c for c in node if isinstance(c, list) and c and c[0] == name]


def find1(node, name):
    r = find(node, name)
    return r[0] if r else None


def extract_symbol_text(path, name):
    """Return raw text of top-level (symbol "name" ...) from a .kicad_sym."""
    s = open(path).read()
    key = '(symbol "%s"' % name
    i = s.index('\n\t' + key) + 2
    depth = 0
    j = i
    instr = False
    while True:
        c = s[j]
        if instr:
            if c == '\\':
                j += 1
            elif c == '"':
                instr = False
        else:
            if c == '"':
                instr = True
            elif c == '(':
                depth += 1
            elif c == ')':
                depth -= 1
                if depth == 0:
                    return s[i:j + 1]
        j += 1
