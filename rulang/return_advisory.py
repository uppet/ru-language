"""Conservative CLI-only review of partial returns in valid Ru source."""
from dataclasses import dataclass
from .frontend import Node


@dataclass
class ReturnAdvisory:
    message: str
    line: int
    col: int
    code: str = "partial-return"
    category: str = "返回路径提示"


def _condition(node, parameters):
    # Ru truthiness treats only 空 and 假 as false, including 0 and "" as true.
    if node.kind == "null":
        return False
    if node.kind in ("number", "string"):
        return True
    if node.kind == "fact":
        return node.data["value"]
    if node.kind == "name":
        return "variable" if node.data["name"] in parameters else "unknown"
    if node.kind == "binary" and node.data["op"] in ("==", "!=", "<", ">", "<=", ">="):
        left, right = node.data["left"], node.data["right"]
        literals = ("fact", "number", "string", "null")
        if ((left.kind == "name" and left.data["name"] in parameters and right.kind in literals)
                or (right.kind == "name" and right.data["name"] in parameters and left.kind in literals)):
            return "variable"
    if node.kind == "unary" and node.data["op"] == "非":
        value = _condition(node.data["expr"], parameters)
        return not value if isinstance(value, bool) else value
    # Don't guess constant folding, arbitrary calls, or compound conditions.
    return "unknown"


def _outcomes(body, branches, parameters):
    """Normal structural paths, not a value/termination analysis.

    Loops, rescue and unknown statement kinds are a conservative stop: don't
    claim a normal path through a construct whose completion we cannot model.
    """
    states = {"normal"}
    for statement in body:
        if "normal" not in states:
            break
        states.remove("normal")
        kind, data = statement.kind, statement.data
        if kind == "return":
            states.add("return")
        elif kind == "panic":
            states.add("panic")
        elif kind == "if":
            constant = _condition(data["condition"], parameters)
            if constant == "variable":
                branches.append(statement)
            if constant == "unknown":
                states.add("unknown")
                continue
            if constant is not False:
                states.update(_outcomes(data["yes"], branches, parameters))
            if constant is not True:
                states.update(_outcomes(data["no"], branches, parameters))
        elif kind == "scope":
            states.update(_outcomes(data["body"], branches, parameters))
        elif kind == "bind" and data["name"] in parameters:
            states.add("unknown")
        elif kind in ("print", "bind", "assign", "expr", "function"):
            states.add("normal")
        else:
            states.add("unknown")
    return states


def return_advisories(program):
    """Inspect each callable independently without changing the AST."""
    pending, seen, findings = [program], set(), []
    while pending:
        value = pending.pop()
        if isinstance(value, Node):
            if id(value) in seen:
                continue
            seen.add(id(value))
            if value.kind in ("function", "function_literal") and not value.data["procedure"]:
                branches = []
                parameters = {name for name, _ in value.data["params"]}
                outcomes = _outcomes(value.data["body"], branches, parameters)
                if len(branches) == 1 and "unknown" not in outcomes and {"normal", "return"} <= outcomes:
                    findings.append(ReturnAdvisory(
                        "部分分支有「得」，另一分支正常结束时可能直接到「法」；请检查该路径是否也需要「得」",
                        value.token.line, value.token.col))
            pending.extend(value.data.values())
        elif isinstance(value, dict):
            pending.extend(value.values())
        elif isinstance(value, (tuple, list)):
            pending.extend(value)
    return sorted(findings, key=lambda issue: (issue.line, issue.col))
