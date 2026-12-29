"""Execute the disassembled EX01 prefix against a matrix of window requests."""

from itertools import product
from pathlib import Path

body = (
    Path("window.new")
    .read_text()
    .split("updateAttributes(Landroid/view/WindowManager$LayoutParams;)V\n", 1)[1]
)
prefix = body.split(".line 2231", 1)[0]
ops = [
    line.strip().replace(",", "").split()
    for line in prefix.splitlines()
    if line.strip() and not line.strip().startswith(".")
]


def run(pkg, kind, mode, ratio):
    result = None
    registers = {"p1": None if kind is None else object()}
    for op, *args in ops:
        if op.startswith("if-"):
            assert args[-1] == ":cond_0"
            a = registers[args[0]]
            if (
                op == "if-eqz"
                and not a
                or op == "if-nez"
                and a
                or op == "if-ne"
                and a != registers[args[1]]
            ):
                break
        elif op == "iget":
            assert args[-1].endswith("->type:I")
            registers[args[0]] = kind
        elif op == "const/4":
            registers[args[0]] = int(args[1], 16)
        elif op == "const":
            registers[args[0]] = {"0x40000000": 2.0, "0x3f800000": 1.0}[args[1]]
        elif op == "const-string":
            registers[args[0]] = args[1].strip('"')
        elif op.startswith("move-result"):
            registers[args[0]] = result
        elif op == "cmpl-float":
            registers[args[0]] = int(registers[args[1]] != registers[args[2]])
        elif op.startswith("invoke-"):
            method = args[-1].split("->")[1]
            if method == "setColorMode(I)V":
                mode = registers["v0"]
            elif method == "setDesiredHdrHeadroom(F)V":
                ratio = registers["v0"]
            elif method == "getColorMode()I":
                result = mode
            elif method == "getDesiredHdrHeadroom()F":
                result = ratio
            elif method == "currentPackageName()Ljava/lang/String;":
                result = pkg
            elif method == "equals(Ljava/lang/Object;)Z":
                result = registers["v0"] == registers["v1"]
            else:
                raise ValueError(method)
        else:
            raise ValueError(op)
    return mode, ratio


cases = list(
    product(
        ["com.facebook.katana", "com.facebook.orca", "com.shopee.vn", None],
        [None, 1, 2, 1000],
        [0, 1, 2],
        [0.0, 1.0, 1.5, 2.0, 3.0],
    )
)
changes = []
for case in cases:
    if run(*case) != case[2:]:
        changes.append((case, run(*case)))
assert changes == [(("com.facebook.katana", 1, 2, 2.0), (0, 1.0))]
print("Guard cases", len(cases), "changes", changes)
