# -*- coding: utf-8 -*-
"""把计算结果注入网页，生成单文件交互表。

用法：python src/build_html.py
输入：data/dps_result.json（计算结果）+ docs/index.html（模板）
输出：docs/index.html（原地更新）

网页里的 const DATA 用的是压缩字段名，这里做一次映射：
    n  名称      u 使用者    t 类型     m 开火模式
    rpm 射速     mag 弹匣    iv 单发间隔  rl 空仓换弹
    p  弹丸数    sg 是否霰弹
    d  {距离: {body|head: [单发, 清空DPS, 循环DPS, TTK230, BTK230, TTK210, BTK210]}}

幂等性：数据内容未变时，不修改文件和「更新于」日期，避免产生空提交。
"""
import hashlib
import json
import re
import sys
from datetime import date
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parent.parent
DATA_PATH = ROOT / "data" / "dps_result.json"
HTML_PATH = ROOT / "docs" / "index.html"

DATA_LINE = re.compile(r"^const DATA = (\[.*\]);$", re.M)
SUB_LINE = re.compile(r"<div class=\"sub\">.*?</div>")
STAMP = re.compile(r"更新于 (\d{4}-\d{2}-\d{2})")


def compact(entry):
    """把一条计算记录压成网页使用的紧凑结构。"""
    dists = {}
    for dist, parts in entry["dists"].items():
        cell = {}
        for part in ("body", "head"):
            p = parts.get(part)
            if not p:                       # 该部位无数据（如霰弹枪无头部）
                continue
            cell[part] = [
                p["dmg"],
                round(p["dps_empty"]),
                round(p["dps_cycle"]),
                round(p["ttk230"], 3),
                p["btk230"],
                round(p["ttk210"], 3),
                p["btk210"],
            ]
        if cell:
            dists[dist] = cell
    return {
        "n": entry["name"], "u": entry["users"], "t": entry["type"],
        "m": entry["mode"], "rpm": entry["rpm"], "mag": entry["mag"],
        "iv": entry["interval"], "rl": entry["empty_reload"],
        "p": entry["pellets"], "sg": entry["is_shotgun"], "d": dists,
    }


def main():
    rows = [compact(e) for e in json.loads(DATA_PATH.read_text(encoding="utf-8"))]
    payload = json.dumps(rows, ensure_ascii=False, separators=(",", ":"))
    new_hash = hashlib.md5(payload.encode("utf-8")).hexdigest()

    html = HTML_PATH.read_text(encoding="utf-8")

    m = DATA_LINE.search(html)
    if not m:
        sys.exit("错误：在 docs/index.html 里找不到 `const DATA = [...];` 这一行")

    old_hash = hashlib.md5(m.group(1).encode("utf-8")).hexdigest()
    changed = old_hash != new_hash

    # 数据没变就沿用原日期，保证反复运行不产生改动
    if changed:
        stamp = date.today().isoformat()
    else:
        s = STAMP.search(html)
        stamp = s.group(1) if s else date.today().isoformat()

    new_data_line = "const DATA = " + payload + ";"
    new_sub = (
        '<div class="sub">数据源 BWIKI 武器页 '
        f"{len(rows)} 把主武器 · 点击表头排序 · "
        f"数据为裸枪，不含技能与改造 · 更新于 {stamp}</div>"
    )

    out = DATA_LINE.sub(lambda _: new_data_line, html, count=1)
    out, n_sub = SUB_LINE.subn(lambda _: new_sub, out, count=1)
    if n_sub != 1:
        sys.exit("错误：在 docs/index.html 里找不到 `<div class=\"sub\">…</div>`")

    if out == html:
        print("数据无变化，网页未改动。", len(rows), "把武器")
        return

    HTML_PATH.write_text(out, encoding="utf-8")
    print(f"已{'更新' if changed else '同步'}网页：{len(rows)} 把武器，"
          f"更新于 {stamp}，写入 {HTML_PATH.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
