import unittest

from rushu.format_preview import validate_format_request
from rushu.kernel import KernelError


class FormatPreviewTests(unittest.TestCase):
    def verify(self, code, candidate):
        return validate_format_request({"code": code, "candidate": candidate})

    def test_indentation_and_protected_text(self):
        source = "若 真 则\n显 '甲\n  乙'.\n解. 批\n  原样释.\n然."
        formatted = "若 真 则\n    显 '甲\n  乙'.\n    解. 批\n  原样释.\n然."
        self.assertTrue(self.verify(source, formatted)["valid"])
        for bad in (formatted.replace("  乙", " 乙"), formatted.replace("  原样", " 原样"),
                    formatted.replace("且", "非").replace("甲", "丙"), formatted + "\n"):
            with self.assertRaises(KernelError):
                self.verify(source, bad)

    def test_invalid_and_raw_line_endings_rejected(self):
        for code in ("若 真 则\n显 1.", "显 '\\q'.", "显 1.\r\n", "\ufeff显 1."):
            with self.assertRaises(KernelError):
                self.verify(code, code)
