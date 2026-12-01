# -*- coding: utf-8 -*-
"""场景定义表 + 工具元信息解析（首页场景分组 + 左侧导航的唯一分组源）

设计原则（v1.15.0 信息架构统一）：
- 左侧导航与首页场景卡使用同一套分组，用户只需建立一张心智地图；
- 分组按"用户任务"划分，不按技术类别（视频剪辑不属于"文档转换"）；
- 工具 chip 颜色 = 所在场景色（同组同色相，降低视觉噪音）。

SCENES: (场景名, 场景图标, 场景主色, [工具 id 列表])
工具 id 支持 "page@tab" 形式（如 text@5 直达文本工具的字数统计标签）
"""
from app.ui.widgets import FlowLayout  # noqa: F401  （一并导出，方便首页使用）

SCENES = [
    ("文档办公", "folder", "#3B82F6", "转格式、修文档、识别文字、批量处理",
     ["w2p", "p2w", "o2p", "pdfkit", "ocr", "excel", "files", "files@2", "textconv"]),
    ("图片与视频", "photo", "#EC4899", "修图抠图、做表情包、截屏贴图",
     ["img", "idphoto", "vtools", "paint", "richedit", "qr", "shot"]),
    ("文本处理", "text", "#14B8A6", "字数词频、竖排古籍、打乱出题、字符工具",
     ["text", "text@5", "wordfreq", "textorg", "pinyin", "vtext", "textdisorder", "textbox",
      "diff"]),
    ("教学家长", "people", "#8B5CF6", "出练习卷、做字帖、收集错题、课堂点名",
     ["worksheet", "copybook", "doodle", "wordtest", "poetry", "wrongbook", "rollcall", "timer", "today"]),
    ("效率工具", "clock", "#F97316", "计算器、换算单位、决策转盘、日期密码",
     ["wheel", "calc", "uuid", "units", "pwd", "ts", "dc", "qrbatch"]),
    ("开发调试", "code", "#6366F1", "调试接口、格式化代码、测试正则、取色",
     ["api", "ws", "json", "codefmt", "net", "regex", "cheat", "color"]),
    ("休闲游戏", "game", "#10B981", "课间/下班来一局：QTE 卡点跳格",
     ["frogjump"]),
]

# 不进入场景分组的功能页（导航底部图标区 / 首页）
SYSTEM_PAGES = {"home", "set", "about", "history"}

# 隐藏入口的页面：注册表保留（navigate / 自测 / 历史数据兼容不受影响），
# 但不出现在导航、首页场景卡、Ctrl+K 面板、收藏区等任何用户可见入口。
# 2026-12-01：用户反馈「视频剪辑」功能太少，不再需要，隐藏入口。
HIDDEN_PAGES = {"videoedit"}

DISPLAY_OVERRIDES = {"text@5": "字数统计", "files@2": "邮件合并"}


def visible_pages(pages: list[dict]) -> list[dict]:
    """展示层统一过滤：剔除隐藏页，注册表本身保持不变。"""
    return [p for p in pages if p["id"] not in HIDDEN_PAGES]


def nav_group_of(page_id: str) -> str:
    """页面在左侧导航中的分组名（以 SCENES 为唯一事实源）"""
    for name, _icon, _color, _desc, ids in SCENES:
        for tid in ids:
            if tid.split("@")[0] == page_id:
                return name
    return "系统"


def resolve_tools(pages: list[dict]) -> list[tuple[str, str, str, list[dict]]]:
    """从主窗口注册表解析场景工具的标题/图标/色值。
    pages: MainWindow._pages（含 id/title/icon/tint）。
    失效 id 静默跳过；返回 [(场景名, 图标, 色, [工具 dict])]，工具 dict 含 id/title/icon/tint。
    色彩规范：工具一律使用所在场景的主色（同组同色相，消除杂色）。"""
    meta = {p["id"]: p for p in pages}
    out = []
    for name, icon, color, _desc, ids in SCENES:
        tools = []
        for tid in ids:
            base = tid.split("@")[0]
            if base not in meta:
                continue
            m = meta[base]
            title = DISPLAY_OVERRIDES.get(tid, m["title"])
            tools.append({"id": tid, "title": title,
                          "icon": m["icon"], "tint": color})
        out.append((name, icon, color, tools))
    return out


def all_scene_ids() -> list[str]:
    return [tid for _n, _i, _c, _d, ids in SCENES for tid in ids]
