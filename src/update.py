# -*- coding: utf-8 -*-
"""一键更新：重新计算并注入网页。

用法：python src/update.py

依次执行：
    1. calc_dps.py    解析原始数据并计算 DPS / TTK
    2. build_html.py  把结果注入 docs/index.html

任何一步失败即中止。数据没有实质变化时，网页不会被改动。
"""
import os
import subprocess
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parent.parent
STEPS = ("calc_dps.py", "build_html.py")

env = dict(os.environ, PYTHONIOENCODING="utf-8")

for name in STEPS:
    print(f"\n>>> {name}")
    result = subprocess.run(
        [sys.executable, str(ROOT / "src" / name)],
        cwd=str(ROOT),
        env=env,
    )
    if result.returncode != 0:
        sys.exit(f"中止：{name} 退出码 {result.returncode}")

print("\n完成。")
