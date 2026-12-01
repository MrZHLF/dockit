# -*- coding: utf-8 -*-
"""天气查询（开源开放接口 Open-Meteo，免费无 key，仅查询时联网）。
城市搜索（中文）/ IP 定位 / 3 天预报。全部超时保护，失败给出可读错误。"""
import datetime as dt

import requests

GEO_API = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_API = "https://api.open-meteo.com/v1/forecast"
TIMEOUT = 8

# WMO 天气码 → (中文描述, 图标)
WEATHER_CODES = {
    0: ("晴", "☀️"), 1: ("基本晴", "🌤️"), 2: ("多云", "⛅"), 3: ("阴", "☁️"),
    45: ("雾", "🌫️"), 48: ("雾凇", "🌫️"),
    51: ("毛毛雨", "🌦️"), 53: ("毛毛雨", "🌦️"), 55: ("毛毛雨", "🌦️"),
    56: ("冻毛毛雨", "🌧️"), 57: ("冻毛毛雨", "🌧️"),
    61: ("小雨", "🌧️"), 63: ("中雨", "🌧️"), 65: ("大雨", "🌧️"),
    66: ("冻雨", "🌧️"), 67: ("冻雨", "🌧️"),
    71: ("小雪", "🌨️"), 73: ("中雪", "🌨️"), 75: ("大雪", "❄️"), 77: ("雪粒", "🌨️"),
    80: ("阵雨", "🌦️"), 81: ("阵雨", "🌧️"), 82: ("强阵雨", "🌧️"),
    85: ("阵雪", "🌨️"), 86: ("阵雪", "❄️"),
    95: ("雷雨", "⛈️"), 96: ("雷雨伴冰雹", "⛈️"), 99: ("雷雨伴冰雹", "⛈️"),
}


class WeatherError(Exception):
    """面向用户的天气错误"""


def describe(code) -> tuple[str, str]:
    try:
        return WEATHER_CODES.get(int(code), ("未知", "🌡️"))
    except (TypeError, ValueError):
        return ("未知", "🌡️")


def geocode(name: str) -> list[dict]:
    """城市名搜索（中文），返回 [{name, admin, country, lat, lon}]"""
    if not name.strip():
        raise WeatherError("请输入城市名")
    try:
        r = requests.get(GEO_API, params={"name": name.strip(), "count": 8,
                                          "language": "zh", "format": "json"},
                         timeout=TIMEOUT)
        r.raise_for_status()
        data = r.json()
    except requests.RequestException as e:
        raise WeatherError(f"城市搜索失败（请检查网络）：{e.__class__.__name__}")
    except ValueError as e:
        raise WeatherError(f"城市搜索返回异常：{e}")
    out = []
    for it in data.get("results") or []:
        out.append({"name": it.get("name", ""),
                    "admin": it.get("admin1") or "",
                    "country": it.get("country") or "",
                    "lat": float(it.get("latitude", 0)),
                    "lon": float(it.get("longitude", 0))})
    return out


IP_LOCATE_APIS = (
    "https://ipapi.co/json/",
    "https://ip.useragentinfo.com/json",
    "http://ip-api.com/json/?lang=zh-CN",
)


def locate_ip() -> dict:
    """IP 定位当前城市（会向定位服务暴露本机 IP，仅用户主动点击时调用）。
    依次尝试多个免费服务（含国内直连），全部失败才报错。"""
    last_err = ""
    for url in IP_LOCATE_APIS:
        try:
            r = requests.get(url, timeout=TIMEOUT, headers={"User-Agent": "DocKit"})
            r.raise_for_status()
            data = r.json()
        except Exception as e:
            last_err = f"{e.__class__.__name__}"
            continue
        city = data.get("city") or data.get("cityName") or ""
        lat = data.get("latitude") or data.get("lat")
        lon = data.get("longitude") or data.get("lon")
        region = data.get("region") or data.get("province") or ""
        if city and lat is not None and lon is not None:
            return {"name": city, "admin": region, "country": "中国",
                    "lat": float(lat), "lon": float(lon)}
        last_err = "返回缺少城市/坐标"
    raise WeatherError(f"自动定位失败（{last_err}），请手动搜索城市")


def _day_label(date_str: str, index: int) -> str:
    try:
        d = dt.date.fromisoformat(date_str)
    except ValueError:
        return date_str
    if index == 0:
        return "今天"
    if index == 1:
        return "明天"
    return "周" + "一二三四五六日"[d.weekday()]


def fetch(lat: float, lon: float, city: str) -> dict:
    """查询当前天气 + 3 天预报，返回渲染友好结构"""
    try:
        r = requests.get(FORECAST_API, params={
            "latitude": lat, "longitude": lon, "timezone": "auto",
            "current": "temperature_2m,weather_code,relative_humidity_2m,wind_speed_10m",
            "daily": "weather_code,temperature_2m_max,temperature_2m_min",
            "forecast_days": 3}, timeout=TIMEOUT)
        r.raise_for_status()
        data = r.json()
    except requests.RequestException as e:
        raise WeatherError(f"天气获取失败（请检查网络）：{e.__class__.__name__}")
    except ValueError as e:
        raise WeatherError(f"天气返回异常：{e}")
    cur = data.get("current") or {}
    daily = data.get("daily") or {}
    desc, icon = describe(cur.get("weather_code"))
    days = []
    codes = daily.get("weather_code") or []
    dmax = daily.get("temperature_2m_max") or []
    dmin = daily.get("temperature_2m_min") or []
    ddates = daily.get("time") or []
    for i in range(min(3, len(codes))):
        d_desc, d_icon = describe(codes[i])
        days.append({"label": _day_label(ddates[i], i) if i < len(ddates) else "",
                     "desc": d_desc, "icon": d_icon,
                     "max": round(float(dmax[i])) if i < len(dmax) else None,
                     "min": round(float(dmin[i])) if i < len(dmin) else None})
    return {"city": city, "temp": round(float(cur.get("temperature_2m", 0))),
            "desc": desc, "icon": icon,
            "humidity": cur.get("relative_humidity_2m"),
            "wind": round(float(cur.get("wind_speed_10m") or 0)),
            "daily": days, "updated": dt.datetime.now().strftime("%H:%M")}
