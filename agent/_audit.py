import ast, warnings, glob, io
warnings.simplefilter("error")
for fp in sorted(glob.glob("agent/*.py")):
    with io.open(fp, encoding="utf-8-sig") as f:
        src = f.read()
    try:
        ast.parse(src, filename=fp)
        print("OK  ", fp)
    except SyntaxError as e:
        print("FAIL", fp, "line", e.lineno, ":", e.msg)
