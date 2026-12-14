# -*- coding: utf-8 -*-
"""卡拉彼丘 主武器 DPS / TTK 计算器

数据源：BWIKI《卡拉彼丘》武器页 wikitext 快照（26SP5 赛季，2026-09~12）
用法：  python src/calc_dps.py
输入：  data/weapons_raw.json   （每把武器的 wikitext 原文）
输出：  data/dps_result.json   （逐距离的 DPS / BTK / TTK）

计算口径
--------
单发间隔：优先采用页面标注的「单发间隔」；若与 RPM 换算值偏差 > 0.012s，
          则以 RPM 为准（页面数据偶有滞后），并在控制台打印校正记录。
弹匣内DPS：单发伤害 × 弹匣容量 ÷ (单发间隔 × (弹匣容量-1))
           首发起算，末发时刻为 (n-1)×interval，不含换弹。
循环DPS：  同一时间段 + 空仓换弹时间，即「持续输出」口径。
BTK / TTK：分别按 230 与 210 点有效生命计算击倒所需发数与耗时。
霰弹枪：   按全弹丸命中的总伤害计，不区分部位；距离档位为 10/15/20/25/30 米。
其他枪械： 区分上肢 / 头部 / 下肢，距离档位为 10/20/30/40/50 米。
"""
import json
import math
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW_PATH = ROOT / "data" / "weapons_raw.json"
OUT_PATH = ROOT / "data" / "dps_result.json"

RAW = json.loads(RAW_PATH.read_text(encoding="utf-8"))


def parse_block(wt, tplname):
    """从 wikitext 中取出指定模板的花括号块，解析成 {字段: 值}。"""
    m = re.search(r"\{\{" + tplname + r"\s*\n(.*?)\n\}\}", wt, re.S)
    if not m:
        return {}
    fields = {}
    for line in m.group(1).split("\n"):
        line = line.strip()
        if line.startswith("|") and "=" in line:
            k, v = line[1:].split("=", 1)
            k = k.strip()
            if k not in fields:          # 同名字段只取第一次出现
                fields[k] = v.strip()
    return fields


def num(s):
    """把「12米上肢：25」这类文本里的第一个数字取出来。"""
    if s is None:
        return None
    s = str(s)
    if "PC端" in s:                      # 页面同时列了PC端与移动端，取PC端
        mm = re.search(r"PC端[：:]\s*(-?\d+(?:\.\d+)?)", s)
        if mm:
            return float(mm.group(1))
    mm = re.search(r"-?\d+(?:\.\d+)?", s)
    return float(mm.group()) if mm else None


# ---------- 第一步：解析原始数据 ----------
weapons, notes = [], []
for name, v in RAW.items():
    wt = v.get("wt", "")
    w = parse_block(wt, "武器")
    det = parse_block(wt, "武器详细数据")
    if not w or not det:
        continue

    rpm = num(w.get("射速"))
    mag = num(w.get("弹匣容量"))
    iv_page = num(det.get("单发间隔"))
    bolt = num(det.get("拉栓时间"))
    fast_rl = num(det.get("快速换弹"))
    empty_rl = num(det.get("空仓换弹"))
    wtype = w.get("类型", "")
    is_shotgun = wtype == "霰弹枪"

    # 单发间隔：RPM 换算值更可靠，与页面值差异过大时以 RPM 为准
    iv_rpm = 60.0 / rpm if rpm else None
    interval, flag = iv_page, ""
    if iv_rpm and iv_page and abs(iv_rpm - iv_page) > 0.012:
        interval = iv_rpm
        flag = f"{iv_page}s→{iv_rpm:.4f}s"
        notes.append((name, f"页面单发间隔 {iv_page}s 与 {rpm:.0f}RPM 不符，"
                            f"按 RPM 校正为 {iv_rpm:.4f}s"
                            + (f"（含拉栓 {bolt}s）" if bolt else "")))
    elif iv_rpm and not iv_page:
        interval = iv_rpm

    dmg = {}
    dist_list = (10, 15, 20, 25, 30) if is_shotgun else (10, 20, 30, 40, 50)
    for dist in dist_list:
        if is_shotgun:                   # 霰弹枪只记全弹丸总伤害
            body = num(w.get(f"{dist}米"))
            head = leg = None
        else:
            body = num(w.get(f"{dist}米上肢"))
            head = num(w.get(f"{dist}米头部"))
            leg = num(w.get(f"{dist}米下肢"))
        dmg[dist] = {
            "body": body, "head": head, "leg": leg,
            "body_charge": num(w.get(f"{dist}米上肢蓄力")),
            "head_charge": num(w.get(f"{dist}米头部蓄力")),
        }

    users = [u.strip() for u in re.split(r"[、,，]", w.get("使用者", "")) if u.strip()]
    weapons.append({
        "name": name, "users": users, "type": wtype, "mode": w.get("开火模式", ""),
        "rpm": rpm, "mag": mag, "interval": interval, "iv_page": iv_page,
        "bolt": bolt, "fast_reload": fast_rl, "empty_reload": empty_rl,
        "pellets": num(w.get("攻击弹丸")), "base_dmg": num(w.get("基础伤害")),
        "dmg": dmg, "flag": flag, "is_shotgun": is_shotgun,
    })


# ---------- 第二步：计算 ----------
def calc(w, dist, part="body", charge=False):
    key = part
    if charge:
        key = {"body": "body_charge", "head": "head_charge"}.get(part)
        if not key:
            return None
    d0 = w["dmg"][dist][key]
    if d0 is None or not w["mag"] or not w["interval"] or w["mag"] <= 1:
        return None

    mag, iv = w["mag"], w["interval"]
    empty_time = iv * (mag - 1)                       # 首发 t=0，末发 t=(n-1)*iv
    dps_empty = d0 * mag / empty_time                 # 弹匣内
    cycle = empty_time + (w["empty_reload"] or 0)
    dps_cycle = d0 * mag / cycle                      # 含换弹

    btk230 = math.ceil(230 / d0)
    btk210 = math.ceil(210 / d0)
    return {
        "dmg": d0,
        "dps_empty": dps_empty, "dps_cycle": dps_cycle,
        "btk230": btk230, "ttk230": iv * (btk230 - 1),
        "btk210": btk210, "ttk210": iv * (btk210 - 1),
        "empty_time": empty_time,
    }


# ---------- 第三步：输出 ----------
result = []
for w in weapons:
    rec = {
        "name": w["name"], "users": w["users"], "type": w["type"], "mode": w["mode"],
        "rpm": w["rpm"], "mag": w["mag"], "interval": round(w["interval"], 5),
        "iv_page": w["iv_page"], "bolt": w["bolt"], "pellets": w["pellets"],
        "empty_reload": w["empty_reload"], "fast_reload": w["fast_reload"],
        "flag": w["flag"], "is_shotgun": w["is_shotgun"], "dists": {},
    }
    dist_list = (10, 15, 20, 25, 30) if w["is_shotgun"] else (10, 20, 30, 40, 50)
    for dist in dist_list:
        rec["dists"][str(dist)] = {
            "body": calc(w, dist, "body"),
            "head": calc(w, dist, "head"),
            "leg": calc(w, dist, "leg"),
            "body_charge": calc(w, dist, "body", charge=True),
            "head_charge": calc(w, dist, "head", charge=True),
        }
    result.append(rec)

OUT_PATH.write_text(
    json.dumps(result, ensure_ascii=False, indent=1),
    encoding="utf-8",
)

# ---------- 控制台校验 ----------
print("校正记录:")
for n, f in notes:
    print("  ", n, f)
print()
print("10米躯干 DPS 排序:")
ranked = sorted(
    [r for r in result if r["dists"]["10"]["body"]],
    key=lambda r: -r["dists"]["10"]["body"]["dps_empty"],
)
for i, r in enumerate(ranked, 1):
    c = r["dists"]["10"]["body"]
    print(f"{i:>2} {r['name']:<7}{r['type']:<11}{c['dmg']:>6.0f}"
          f"{c['dps_empty']:>7.0f}{c['dps_cycle']:>7.0f}"
          f"  TTK230 {c['ttk230']:.3f}({c['btk230']}发)"
          f"  TTK210 {c['ttk210']:.3f}")
print("\nsaved", len(result), "->", OUT_PATH.relative_to(ROOT))
