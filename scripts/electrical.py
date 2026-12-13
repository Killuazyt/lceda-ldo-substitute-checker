"""Board requirements and fixed-output LDO screening. Units are in field names."""

import json
import math

from check_pinout import clean, compare_pinout, unique_fields


FIELDS = {
    "vinMinV": "最低输入电压 (V)", "vinMaxV": "最高输入电压 (V)",
    "voutV": "目标输出电压 (V)", "tolerancePct": "允许输出误差 (%)",
    "loadMa": "持续负载 (mA)", "ambientC": "环境温度 (°C)",
    "cinUf": "有效输入电容 (µF)", "coutUf": "有效输出电容 (µF)",
    "coutEsrMohm": "输出电容 ESR (mΩ)", "coutDielectric": "输出电容介质",
}
PASS, FAIL, REVIEW = "pass", "conflict", "needs_review"
EXIT_CODES = {PASS: 0, FAIL: 1, REVIEW: 2}
NO_DOC = {"datasheet": None, "parts": {}, "pinouts": {}}
BOUNDARY = ("结果仅覆盖所列工况与引脚。电气项按正确接线计算。封装尺寸、贴装方向、"
            "瞬态响应及实板散热仍需复核，不能直接据此投产。")
METHOD = ("输入和负载按推荐工作范围核对。压差余量使用满载最大压差。误差估算叠加精度、"
          "负载调整率和线性调整率。功耗按 (最高输入 − 输出下沿) × 负载 + 最高输入 × 静态电流估算，"
          "结温按环境温度 + 功耗 × 典型热阻估算。估计值不代表全工况保证。")


def read_conditions(path):
    values = json.loads(path.read_text(encoding="utf-8-sig"),
                        object_pairs_hook=unique_fields) if path else {}
    if not isinstance(values, dict):
        raise ValueError("工况须为 JSON 对象。")
    unknown = values.keys() - FIELDS.keys() - {"note"}
    if unknown:
        raise ValueError(f"未知工况字段 {', '.join(sorted(unknown))}，请核对单位。")
    for key, value in values.items():
        if value is None:
            continue
        if key in ("note", "coutDielectric"):
            if not clean(value):
                raise ValueError(f"{key} 应为非空文本。")
        elif (type(value) not in (float, int) or not -273.15 <= value <= 1e6
              or not math.isfinite(value) or (key != "ambientC" and value < 0)):
            raise ValueError(f"{key} 数值无效，请核对字段与单位。")
    if values.get("voutV") == 0 or (values.get("tolerancePct") or 0) >= 100:
        raise ValueError("目标电压必须大于零，允许误差必须小于 100%。")
    if values.get("vinMinV") is not None and values.get("vinMaxV") is not None:
        if values["vinMinV"] > values["vinMaxV"]:
            raise ValueError("最低输入电压大于最高输入电压。")
    return values


def verdict(states):
    if FAIL in states:
        return FAIL
    return REVIEW if REVIEW in states or not states else PASS


def screen(part, doc, c, original_v):
    limits = doc["limits"]
    v = doc["outputsV"][part]
    package = limits["package"][doc["parts"][part]]
    app = doc["datasheet"]["applicationPage"]
    lo, hi = c.get("vinMinV"), c.get("vinMaxV")
    requested, tol = c.get("voutV"), c.get("tolerancePct")
    load, temp = c.get("loadMa"), c.get("ambientC")
    rows, metrics = [], {"nominalV": v}

    def row(key, label, state, detail, *pages):
        rows.append({"key": key, "label": label, "status": state, "detail": detail, "pages": list(pages)})

    missing = [name for key, name in FIELDS.items() if c.get(key) is None]
    if missing:
        row("missing", "工况缺项", REVIEW, "请补充" + "、".join(missing) + "。")

    vmin, vmax = limits["inputV"]
    outside = any(x is not None and not vmin <= x <= vmax for x in (lo, hi))
    if lo is not None or hi is not None:
        supplied = " 至 ".join("未知" if x is None else f"{x:g}" for x in (lo, hi))
        status = FAIL if outside else (REVIEW if None in (lo, hi) else PASS)
        row("input", "输入电压", status, f"工况 {supplied} V，推荐 {vmin:g} 至 {vmax:g} V。"
            f"绝对上限 {limits['absoluteInputV']:g} V 不能作为工作上限。", 4)

    target = requested if requested is not None else original_v
    if target is not None:
        # A different fixed nominal value is a conflict even if the tolerance band is broad.
        row("output", "标称输出", PASS if target == v else FAIL,
            f"目标 {target:g} V，候选 {v:g} V。", 2)
        if requested is not None and original_v is not None and original_v != requested:
            row("target", "工程目标", REVIEW, f"原件为 {original_v:g} V，工况要求 {requested:g} V，请核实改版意图。", 2)

    max_load = limits["loadMa"][1]
    if load is not None:
        metrics["loadMarginMa"] = round(max_load - load, 6)
        row("load", "持续负载", PASS if limits["loadMa"][0] <= load <= max_load else FAIL,
            f"要求 {load:g} mA，推荐上限 {max_load:g} mA，余量 {max_load-load:g} mA。", 4)
    if temp is not None:
        tmin, tmax = limits["ambientC"]
        row("ambient", "环境温度", PASS if tmin <= temp <= tmax else FAIL,
            f"工况 {temp:g} °C，推荐 {tmin:g} 至 {tmax:g} °C。", 4)

    applicable = not outside and temp == limits["testC"] and load is not None and load <= max_load
    if lo is not None:
        drop = limits["dropout"]
        delta = round((lo - v) * 1000, 6)
        metrics["headroomMv"] = delta
        info = f"最低输入与标称输出之差 {delta:g} mV。"
        if delta <= 0:
            row("dropout", "压差", FAIL, info + "线性稳压器缺少正向压差。", 5)
        elif v <= drop["aboveV"]:
            row("dropout", "压差", REVIEW, info + f"手册压差参数仅适用于高于 {drop['aboveV']:g} V 的输出。", 5)
        elif not applicable:
            row("dropout", "压差", REVIEW, info + f"最大压差的测试点为 {limits['testC']:g} °C、"
                f"{drop['atMa']:g} mA。工况未知或超出适用条件，未计算余量。", 5)
        else:
            margin = delta - drop["maxMv"]
            metrics["dropoutMarginMv"] = margin
            state = PASS if margin >= 0 else REVIEW
            row("dropout", "压差", state, info +
                f"以 {limits['testC']:g} °C、{drop['atMa']:g} mA 下最大 {drop['maxMv']:g} mV 初筛，"
                f"余量 {margin:g} mV。典型值 {drop['typMv']:g} mV 仅供参考。"
                + ("余量不足，需复核。" if state == REVIEW else ""), 5)

    if None not in (tol, requested, load, temp, lo, hi) and requested == v:
        accuracy = limits["accuracy"]
        base = max(map(abs, accuracy["pct"]))
        test_v = v + limits["testHeadroomV"]
        # Engineering allowance, not a guaranteed error bound for all load/line combinations.
        budget = round(base + max(map(abs, limits["loadRegPct"]))
                       + max(0, hi-test_v) * limits["lineRegMaxPctPerV"], 6)
        in_range = applicable and lo >= test_v and load >= 1
        text = (f"目标 ±{tol:g}%。{accuracy['atMa']:g} mA 下精度 ±{base:g}%，"
                f"调整率参考输入下限 {test_v:g} V。")
        if in_range:
            metrics["estimatedErrorPct"] = budget
            text += f"叠加负载及线性调整率后估计 ±{budget:g}%，全工况精度需实测。"
        else:
            text += "工况超出调整率或温度测试条件，无法估计全范围误差。"
        row("accuracy", "输出误差估计", PASS if in_range and budget <= tol else REVIEW, text, 5)

    if outside or (load is not None and load > max_load) or (lo is not None and lo <= v):
        row("power", "功耗与结温", REVIEW, "输入或负载无法满足稳压条件，跳过正常稳压状态的热估算。", 4, 5)
    elif None not in (hi, load, temp, tol) and hi > v:
        # The lower edge of the allowed rail gives the largest dissipation within that band.
        low_rail = v * (1 - tol / 100)
        mw = (hi - low_rail) * load + hi * limits["iqMaxUa"] / 1000
        theta = package["thetaJaTypicalCPerW"]
        tj = temp + mw * theta / 1000
        metrics.update(estimatedPowerMw=round(mw, 6), estimatedJunctionC=round(tj, 6))
        cap, rated_at = package["absoluteMw"], limits["powerAtC"]
        # Only reject on a definite excess, even at the upper output edge with IQ ignored.
        least_mw = max(0, hi - v * (1 + tol / 100)) * load
        state = REVIEW if temp != rated_at or mw >= cap else PASS
        if temp == rated_at and least_mw > cap:
            state = FAIL
        row("power", "功耗估计", state, f"按 {hi:g} V、输出下沿 {low_rail:g} V、满载静态电流上限 "
            f"{limits['iqMaxUa']:g} µA 估算 {mw:.2f} mW。{cap:g} mW 为 {rated_at:g} °C 下的绝对额定值。", 4, 5)
        tmin, tmax = limits["junctionC"]
        row("junction", "结温估计", PASS if tmin <= tj < tmax and state == PASS else REVIEW,
            f"典型热阻 {theta:g} °C/W，估计结温 {tj:.1f} °C，工作结温上限 {tmax:g} °C。"
            "参考板为单面 2 oz 铜的 FR-4 板，实际散热需复核。", 4, 5)

    cin, cout, esr, dielectric = (c.get(key) for key in ("cinUf", "coutUf", "coutEsrMohm", "coutDielectric"))
    if cin is not None:
        recommended = limits["cinRecommendedUf"]
        row("cin", "输入电容", PASS if cin >= recommended else REVIEW,
            f"有效值 {cin:g} µF，参考值 {recommended:g} µF，需就近布置。", 3, app)
    if cout is not None:
        a, b = limits["coutUf"]
        row("cout", "输出电容", PASS if a <= cout <= b else REVIEW,
            f"有效值 {cout:g} µF，推荐 {a:g} 至 {b:g} µF。", app)
    if esr is not None:
        a, b = limits["esrMohm"]
        row("esr", "输出电容 ESR", PASS if a <= esr <= b else REVIEW,
            f"工况 {esr:g} mΩ，推荐 {a:g} 至 {b:g} mΩ。", app)
    if dielectric is not None:
        allowed = limits["dielectrics"]
        row("dielectric", "电容介质", PASS if dielectric.strip().upper() in allowed else REVIEW,
            f"工况 {dielectric}，推荐 {' 或 '.join(allowed)}。", app)
    return rows, metrics


def assess(project, component, candidates, conditions, docs):
    by_part = {part: doc for doc in docs.values() for part in doc["parts"]}
    original = clean(component.get("manufacturerPart")).upper()
    original_doc = by_part.get(original, NO_DOC)
    results = []
    for raw in candidates:
        part = raw.strip().upper()
        doc = by_part.get(part, NO_DOC)
        pin = compare_pinout(component, part, original_doc, doc)
        checks, metrics = [], {}
        if pin["status"] != "needs_review":
            checks, metrics = screen(part, doc, conditions, original_doc["outputsV"][original])
        pin_state = {"pin_match": PASS, "pin_conflict": FAIL, "needs_review": REVIEW}[pin["status"]]
        results.append({
            "part": part, "package": pin["candidatePackage"], "pinStatus": pin["status"],
            "status": verdict([pin_state] + [x["status"] for x in checks]),
            "source": doc["datasheet"]["title"] if doc["datasheet"] else None,
            "pins": pin["pins"], "issues": pin["issues"], "checks": checks, "metrics": metrics,
        })
    return {
        "schemaVersion": 1, "project": project, "component": component, "conditions": conditions,
        "limitations": BOUNDARY, "method": METHOD,
        "originalSource": original_doc["datasheet"]["title"] if original_doc["datasheet"] else None,
        "sources": {name: doc["datasheet"] for name, doc in docs.items()},
        "results": results, "status": verdict([r["status"] for r in results]),
    }
