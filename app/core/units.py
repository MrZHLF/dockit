# -*- coding: utf-8 -*-
"""单位换算库：长度 / 重量 / 温度 / 面积 / 体积 / 速度 / 数据大小"""

# 每类: (类别名, [(单位名, 相对基准的系数)], 温度类特殊处理)
UNIT_CATEGORIES: dict[str, list[tuple[str, float]]] = {
    "长度": [
        ("毫米 mm", 0.001), ("厘米 cm", 0.01), ("米 m", 1), ("千米 km", 1000),
        ("英寸 in", 0.0254), ("英尺 ft", 0.3048), ("码 yd", 0.9144),
        ("英里 mile", 1609.344), ("海里 n mile", 1852), ("里（市里）", 500),
    ],
    "重量": [
        ("毫克 mg", 0.000001), ("克 g", 0.001), ("千克 kg", 1), ("吨 t", 1000),
        ("盎司 oz", 0.028349523125), ("磅 lb", 0.45359237), ("斤（市斤）", 0.5), ("两", 0.05),
    ],
    "面积": [
        ("平方毫米 mm²", 0.000001), ("平方厘米 cm²", 0.0001), ("平方米 m²", 1),
        ("公顷 ha", 10000), ("平方千米 km²", 1000000), ("亩", 666.6667),
        ("平方英尺 ft²", 0.09290304), ("平方英里 mile²", 2589988.11),
    ],
    "体积": [
        ("毫升 mL", 0.001), ("升 L", 1), ("立方米 m³", 1000), ("加仑（美）gal", 3.785411784),
        ("品脱（美）pt", 0.473176473), ("杯 cup", 0.2365882), ("汤匙 tbsp", 0.0147868),
    ],
    "速度": [
        ("米/秒 m/s", 1), ("千米/小时 km/h", 0.2777778), ("英里/小时 mph", 0.44704),
        ("节 knot", 0.5144444), ("英尺/秒 ft/s", 0.3048),
    ],
    "数据大小": [
        ("位 bit", 0.125), ("字节 B", 1), ("千字节 KB", 1024), ("兆字节 MB", 1024 ** 2),
        ("吉字节 GB", 1024 ** 3), ("太字节 TB", 1024 ** 4),
    ],
}

UNIT_CATEGORIES["压力"] = [
    ("帕斯卡 Pa", 1.0), ("千帕 kPa", 1000.0), ("兆帕 MPa", 1e6),
    ("巴 bar", 1e5), ("毫巴 mbar", 100.0), ("标准大气压 atm", 101325.0),
    ("毫米汞柱 mmHg", 133.322), ("psi", 6894.757),
]
UNIT_CATEGORIES["功率"] = [
    ("瓦 W", 1.0), ("千瓦 kW", 1000.0), ("兆瓦 MW", 1e6),
    ("马力 hp", 745.7), ("公制马力 PS", 735.5),
]
UNIT_CATEGORIES["能量"] = [
    ("焦耳 J", 1.0), ("千焦 kJ", 1000.0), ("卡路里 cal", 4.184),
    ("千卡 kcal", 4184.0), ("千瓦时 kWh", 3.6e6), ("电子伏 eV", 1.602176634e-19),
]
UNIT_CATEGORIES["时间"] = [
    ("毫秒 ms", 0.001), ("秒 s", 1.0), ("分钟 min", 60.0),
    ("小时 h", 3600.0), ("天 d", 86400.0), ("周 week", 604800.0),
]

TEMPERATURE_UNITS = ["摄氏度 °C", "华氏度 °F", "开尔文 K"]


def convert(category: str, from_unit: str, to_unit: str, value: float) -> float:
    if category == "温度":
        return _convert_temp(from_unit, to_unit, value)
    units = dict(UNIT_CATEGORIES[category])
    if from_unit not in units or to_unit not in units:
        raise ValueError("未知单位")
    return value * units[from_unit] / units[to_unit]


def convert_all(category: str, from_unit: str, value: float) -> list[tuple[str, float]]:
    """把 value 从 from_unit 换算到该类别所有单位"""
    if category == "温度":
        c = _to_celsius(from_unit, value)
        return [(u, _from_celsius(u, c)) for u in TEMPERATURE_UNITS]
    units = UNIT_CATEGORIES[category]
    base = value * dict(units)[from_unit]
    return [(u, base / f) for u, f in units]


def _to_celsius(u: str, v: float) -> float:
    if u.startswith("华氏"):
        return (v - 32) * 5 / 9
    if u.startswith("开尔文"):
        return v - 273.15
    return v


def _from_celsius(u: str, c: float) -> float:
    if u.startswith("华氏"):
        return c * 9 / 5 + 32
    if u.startswith("开尔文"):
        return c + 273.15
    return c


def _convert_temp(fu: str, tu: str, v: float) -> float:
    return _from_celsius(tu, _to_celsius(fu, v))


def fmt(v: float) -> str:
    if v == 0:
        return "0"
    if abs(v) >= 1e12 or abs(v) < 1e-6:
        return f"{v:.6g}"
    s = f"{v:,.6f}".rstrip("0").rstrip(".")
    return s if s else "0"
