"""Reconstruct Diodes LDO tables from the reviewed PDF revisions, offline."""

import hashlib
import io
from pathlib import Path
import re
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / ".local" / "datasheets"
DIGESTS = {
    "AP7333": "cc084f75d5f4566c3ebdb6a1b35d669ca29ea204cf65c3f6d94267efebdd9682",
    "AP7313": "1ef834aad1c7bc4bc71e67fc6a468f62df10f7659a58af665e85d8e51da9244c",
}
MAX_BYTES = 8 * 1024 * 1024


def url(family):
    return f"https://www.diodes.com/datasheet/download/{family}.pdf"


def fetch():
    """Explicit, optional download. Never replace an existing local manual."""
    CACHE.mkdir(parents=True, exist_ok=True)
    for family, expected in DIGESTS.items():
        dest = CACHE / f"{family}.pdf"
        if dest.exists():
            if hashlib.sha256(dest.read_bytes()).hexdigest() != expected:
                raise ValueError(f"{dest.name} 与已核对版本不同，请保留原件并另行核对。")
            continue
        request = Request(url(family), headers={"User-Agent": "LDO-Checker/1.0 (+https://github.com/Killuazyt/lceda-ldo-substitute-checker)",
                                                "Accept": "application/pdf"})
        with urlopen(request, timeout=40) as response:
            data = response.read(MAX_BYTES + 1)
        if hashlib.sha256(data).hexdigest() != expected:
            raise ValueError(f"{family} 下载内容与已核对版本不同，未保存。")
        with dest.open("xb") as out:
            out.write(data)


def one(text, pattern):
    matches = list(re.finditer(pattern, text))
    if len(matches) != 1:
        raise ValueError(f"无法唯一定位手册字段 {pattern[:42]}，请复核原文。")
    return matches[0].groups()


def numbers(text, pattern):
    return [float(n) for n in one(text, pattern)]


def ordering(text, family):
    outputs = re.findall(r"\b(\d\d) : (\d\.\d)V\b", text)
    packages = re.findall(rf"{family}-XX(S[AR])G-7 \1 (SOT23R?) ", text)
    if (len(outputs) != 9 or len(dict(outputs)) != 9 or len(packages) != 2
            or set(dict(packages)) != {"SA", "SR"} or {p for _, p in packages} != {"SOT23", "SOT23R"}):
        raise ValueError("订购代码表不完整或有重号。")
    parts, volts = {}, {}
    for code, voltage in outputs:
        if int(code) != round(float(voltage) * 10):
            raise ValueError("输出电压代码与订购表不一致。")
        for suffix, package in packages:
            part = f"{family}-{code}{suffix}G-7"
            parts[part], volts[part] = package, float(voltage)
    return parts, volts


def pin_table(text):
    columns = one(text, r"Description (SOT23R?) (SOT23R?) ")
    pins = {col: {} for col in columns}
    for role in ("IN", "OUT", "GND"):
        pair = one(text, rf"\b{role} ([123]) ([123]) ")
        for col, number in zip(columns, pair):
            pins[col][number] = role
    if set(pins) != {"SOT23", "SOT23R"} or any(len(p) != 3 for p in pins.values()):
        raise ValueError("引脚表列或脚号冲突。")
    return pins


def electrical(ratings, specs, application):
    absolute, operating = ratings.split("Recommended Operating Conditions")
    current = numbers(operating, r"Output Current \(Note 4\) (\d+) (\d+) mA")
    dropout = numbers(specs, r"Dropout Voltage \(Note 5\) IOUT = (\d+)mA (\d+) (\d+) mV")
    iq = numbers(specs, r"IOUT = (\d+)mA \d+ (\d+) VDropout")
    accuracy = numbers(specs, r"Output Voltage Accuracy TA = (-?\d+)oC to (\d+)oC, IOUT = (\d+)mA (-?\d+) (\d+) %")
    if current[1] != dropout[0] or current[1] != iq[0] or dropout[2] < dropout[1]:
        raise ValueError("静态电流或压差与满载测试条件不一致。")
    test_c, headroom = numbers(specs, r"TA = (\d+)oC, VIN = VOUT \+(\d+)V, CIN = 1uF, COUT = 1uF")
    power = {}
    for pkg in ("SOT23", "SOT23R"):
        power[pkg] = {
            "absoluteMw": numbers(absolute, rf"{pkg} (\d+) mW")[0],
            "thetaJaTypicalCPerW": numbers(specs, rf"{pkg} \(Note 6\) (\d+) oC/W")[0],
        }
    return {
        "inputV": numbers(operating, r"Input voltage (\d+) (\d+) V"),
        "absoluteInputV": numbers(absolute, r"Input Voltage (\d+) V")[0],
        "loadMa": current,
        "ambientC": numbers(operating, r"Ambient Temperature (-?\d+) (\d+) °C"),
        "junctionC": numbers(absolute, r"Junction Temperature Range (-?\d+) ~ (\d+) °C"),
        "powerAtC": numbers(operating, r"ambient temperature at (\d+)°C")[0],
        "package": power,
        "testC": test_c, "testHeadroomV": headroom,
        "iqMaxUa": iq[1],
        "dropout": {"atMa": dropout[0], "typMv": dropout[1], "maxMv": dropout[2],
                    "aboveV": numbers(specs, r"output voltages above ([\d.]+)V")[0]},
        "accuracy": {"ambientC": accuracy[:2], "atMa": accuracy[2], "pct": accuracy[3:]},
        "loadRegPct": numbers(specs, r"IOUT from 1mA to \d+mA (-?[\d.]+) ([\d.]+) %"),
        "lineRegMaxPctPerV": numbers(specs, r"([\d.]+)\s*%/V")[0],
        "cinRecommendedUf": numbers(application, r"Input Capacitor .*?A (\d+)uF ceramic capacitor")[0],
        "coutUf": numbers(application, r"from (\d+)uF to ([\d.]+)uF, Equivalent"),
        "esrMohm": numbers(application, r"(\d+)mΩ to (\d+)mΩ"),
        "dielectrics": list(one(application, r"temperature characteristic is (\w+) or (\w+)\.")),
    }


def parse_pdf(path):
    path = Path(path)
    if path.stat().st_size > MAX_BYTES:
        raise ValueError(f"{path.name} 超过受支持手册的大小。")
    data = path.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    family = next((k for k, v in DIGESTS.items() if v == digest), None)
    if family is None:
        raise ValueError(f"{path.name} 的 SHA-256 不匹配。仅支持已核对的 AP7333 和 AP7313 Rev. 2。")
    try:
        from pypdf import PdfReader
    except ImportError as exc:
        raise RuntimeError("请运行 python -m pip install -r requirements.txt 安装 PDF 解析依赖。") from exc
    pdf = PdfReader(io.BytesIO(data))
    app_page = 9 if family == "AP7333" else 10
    pages = {}
    for n in (2, 3, 4, 5, app_page):
        text = pdf.pages[n - 1].extract_text(extraction_mode="layout", layout_mode_space_vertically=False)
        text = " ".join(text.split()).replace("µ", "u").replace("μ", "u")
        if not text.startswith(family + " ") or f"Rev. 2 {n} of {len(pdf.pages)}" not in text:
            raise ValueError(f"第 {n} 页型号或版次不匹配。")
        pages[n] = text
    parts, volts = ordering(pages[2], family)
    return {
        "datasheet": {"title": family, "manufacturer": "Diodes Incorporated",
                      "revision": "Rev. 2, November 2009", "url": url(family), "sha256": digest,
                      "orderingPage": 2, "pinoutPage": 3, "ratingsPage": 4,
                      "electricalPage": 5, "applicationPage": app_page},
        "parts": parts, "outputsV": volts, "pinouts": pin_table(pages[3]),
        "limits": electrical(pages[4], pages[5], pages[app_page]),
    }


def catalog(paths=None):
    paths = paths or [CACHE / f"{family}.pdf" for family in DIGESTS]
    docs = {}
    for path in paths:
        if not path.is_file():
            raise ValueError(f"未找到 {path}。可运行 python scripts/ldo.py fetch 或传入 --datasheet。")
        doc = parse_pdf(path)
        docs[doc["datasheet"]["title"]] = doc
    return docs
