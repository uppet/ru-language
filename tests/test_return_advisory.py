import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from rulang.frontend import parse
from rulang.return_advisory import return_advisories

ROOT = Path(__file__).resolve().parents[1]
PARTIAL = "算 求 条件 为 事实:\n 若 条件 则 得 1. 然.\n法.\n"


class ReturnAdvisoryTests(unittest.TestCase):
    def findings(self, source):
        return return_advisories(parse(source))

    def test_partial_and_nested_paths(self):
        for body in ("若 条件 则 得 1. 然.",
                     "若 条件 则 若 真 则 得 1. 然. 另 显 0. 然.",
                     "若 条件 则 得 1. 另若 真 则 显 2. 然.",
                     "段: 若 条件 则 得 1. 然. 落."):
            with self.subTest(body=body):
                result = self.findings("算 求 条件 为 事实:\n" + body + "\n法.")
                self.assertEqual([(i.code, i.line, i.col) for i in result],
                                 [("partial-return", 1, 1)])

    def test_no_advisory_for_complete_unknown_or_unreachable_paths(self):
        for body in ("若 条件 则 得 1. 另 得 2. 然.",
                     "若 条件 则 得 1. 然. 得 2.",
                     "若 条件 则 得 1. 另 卒 '错误'. 然.",
                     "若 真 则 得 1. 然.", "若 假 则 得 1. 然.", "若 1 == 1 则 得 1. 然.",
                     "若 0 则 得 1. 然.", "若 空 则 得 1. 然.",
                     "若 条件 则 得 1. 另 循 1 次 破. 环. 然.",
                     "若 条件 则 得 1. 然. 循 1 次 显 0. 环.",
                     "若 条件 则 得 1. 另 试 卒 1. 救 原因 显 原因. 终. 然.",
                     "得 1. 若 条件 则 得 2. 然.", "显 1.", "条件 取 真. 若 条件 则 得 1. 然.", "局部 取 真. 若 局部 则 得 1. 然.", "若 条件 则 得 1. 然. 若 非 条件 则 得 2. 然."):
            with self.subTest(body=body):
                self.assertEqual(self.findings("算 求 条件 为 事实: " + body + " 法."), [])
        self.assertEqual(self.findings("作 求 条件 为 事实: 若 条件 则 完. 然. 为."), [])

    def test_callable_boundaries(self):
        source = "算 外层 条件 为 事实:\n 算 内层 值 为 事实: 若 值 则 得 1. 然. 法.\n法."
        self.assertEqual([(i.line, i.col) for i in self.findings(source)], [(2, 2)])
        self.assertEqual(len(self.findings("值 取 算 条件 为 事实: 若 条件 则 得 1. 然. 法.")), 1)

    def test_cli_nonblocking_and_runtime_unchanged(self):
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / "main.ru"
            source.write_text(PARTIAL + "显 求 真.\n", encoding="utf-8")
            def cli(*args):
                return subprocess.run([sys.executable, str(ROOT / "ru"), *map(str,args)],
                                      cwd=temp, text=True, capture_output=True, timeout=60)
            for target in ("python", "c"):
                result = cli("check", source, "--target", target, "--strict-style")
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn(":1:1: warning: 返回路径提示", result.stderr)
            result = cli("build", source, "--target", "js", "--strict-style", "-o", Path(temp)/"main.js")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn(":1:1: warning: 返回路径提示", result.stderr)
            result = cli("run", source)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertNotIn("返回路径提示", result.stderr)
            source.write_text(PARTIAL + "显 求 假.\n", encoding="utf-8")
            result = cli("run", source)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("没有执行「得」", result.stderr)


if __name__ == "__main__":
    unittest.main()
