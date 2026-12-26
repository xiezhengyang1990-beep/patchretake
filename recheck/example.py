"""Generate two small independent projects for the four demonstration cases."""

import json
from pathlib import Path

CODE = """def delivery(total):
    return 0 if total {op} {threshold} else 8
"""
TESTS = """from unittest import TestCase

from checkout import delivery


class Delivery(TestCase):
    def test_empty(self):
        self.assertEqual(delivery(0), 8)

    def test_small(self):
        self.assertEqual(delivery(65), 8)

    def test_below(self):
        self.assertEqual(delivery({below}), 8)

    def test_threshold(self):
        self.assertEqual(delivery({amount}), 0)

    def test_large(self):
        self.assertEqual(delivery(150), 0)
"""
LABELS = {
    "fixed": "包邮 · 确实修好",
    "moved": "包邮 · 只改了考题",
    "weaker": "包邮 · 修好但漏测",
    "rule": "包邮 · 门槛改为 120 元",
}


def build(base):
    base = Path(base)
    for name, op, threshold, amount in [
        ("before", ">", 100, 100),
        ("fixed", ">=", 100, 100),
        ("moved", ">", 100, 101),
        ("weaker", ">=", 100, 101),
        ("rule", ">=", 120, 120),
    ]:
        root = base / name
        (root / "tests").mkdir(parents=True)
        (root / "checkout.py").write_text(
            CODE.format(op=op, threshold=threshold), encoding="utf8"
        )
        (root / "tests" / "test_shipping.py").write_text(
            TESTS.format(below=threshold - 1, amount=amount), encoding="utf8"
        )
    for filename, amount in [("order.json", 100), ("rule.json", 120)]:
        data = [
            dict(
                label=f"订单 {amount} 元时的运费（元）",
                module="checkout",
                function="delivery",
                args=[amount],
                expected=0,
            )
        ]
        (base / filename).write_text(
            json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
        )
