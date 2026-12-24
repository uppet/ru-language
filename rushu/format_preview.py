"""Stateless local validation of an indentation-only preview (never executes)."""
import re
import threading

from rulang.frontend import Node, Token, RuError, parse, comment_marker, block_comment_end
from .kernel import KernelError, MAX_SOURCE

_SLOTS = threading.BoundedSemaphore(2)
_PREFIX = re.compile(r"^[ \t]*")
_QUOTES = {"'": "'", '"': '"', "‘": "’", "“": "”"}


def protected_lines(source):
    """Line prefixes inside literal/block-comment bodies must not be touched."""
    protected = set()
    i = line = 0
    while i < len(source):
        start = i
        ch = source[i]
        if ch == "#" or source.startswith("//", i) or comment_marker(source, i, "批"):
            end = source.find("\n", i)
            i = len(source) if end < 0 else end
        elif comment_marker(source, i, "解"):
            end = block_comment_end(source, i)
            if end is None:
                raise KernelError("块注释尚未结束")
            i = end
        elif ch in _QUOTES:
            i += 1
            while i < len(source) and source[i] != _QUOTES[ch]:
                i += 2 if source[i] == "\\" else 1
            if i >= len(source):
                raise KernelError("字符串尚未结束")
            i += 1
        else:
            if ch == "\n":
                line += 1
            i += 1
            continue
        count = source.count("\n", start, i)
        protected.update(range(line + 1, line + count + 1))
        line += count
    return protected


def structure(value):
    if isinstance(value, Node):
        return ("node", value.kind, structure(value.token), structure(value.data))
    if isinstance(value, Token):
        return ("token", value.kind, value.value)
    if isinstance(value, dict):
        return ("dict", tuple((k, structure(v)) for k, v in value.items()))
    if isinstance(value, (tuple, list)):
        return (type(value).__name__, tuple(structure(v) for v in value))
    return value


def validate_format_request(body):
    source, candidate = body.get("code"), body.get("candidate")
    if not all(isinstance(s, str) and len(s) <= MAX_SOURCE for s in (source, candidate)):
        raise KernelError("整理文本须为文字，且不超过 200000 字符")
    try:
        source.encode("utf-8")
        candidate.encode("utf-8")
    except UnicodeError:
        raise KernelError("整理文本须为有效 UTF-8 文字") from None
    if "\r" in source or source.startswith("\ufeff"):
        raise KernelError("暂不整理含 CR 或 BOM 的代码，以保留原始文本")
    if not _SLOTS.acquire(blocking=False):
        raise KernelError("代码整理检查正忙，请稍后重试", 429)
    try:
        before = structure(parse(source))
        protected = protected_lines(source)
        old, new = source.split("\n"), candidate.split("\n")
        if len(old) != len(new):
            raise KernelError("整理不能改变换行")
        for i, (a, b) in enumerate(zip(old, new)):
            if a == b:
                continue
            if i in protected or not a.strip() or _PREFIX.sub("", a) != _PREFIX.sub("", b):
                raise KernelError("整理只能修改非空代码行的行首缩进")
        if before != structure(parse(candidate)):
            raise KernelError("整理改变了代码结构，已拒绝")
    except (RuError, RecursionError) as error:
        raise KernelError("无法安全整理： " + str(error)) from None
    finally:
        _SLOTS.release()
    return {"valid": True}
