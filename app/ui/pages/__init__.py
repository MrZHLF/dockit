# -*- coding: utf-8 -*-
"""页面注册表：把所有功能页面挂到主窗口导航。

v1.70 起页面模块**全面懒加载**：register_pages 只登记「模块名+类名」的
懒工厂，import 延迟到首次访问/空闲预构建时进行——欢迎页 0.4 秒即可点，
ocr/videotools 等重依赖（pymupdf/PyAV）不再阻塞启动。"""
import importlib


def register_pages(win):
    def HomeLazy():
        from app.ui.pages.home import HomePage
        return HomePage(win)

    def _lazy(mod_name, cls_name, *args):
        def _factory():
            mod = importlib.import_module(f"app.ui.pages.{mod_name}")
            return getattr(mod, cls_name)(*args)
        return _factory

    win.register("welcome", "欢迎页", "项目介绍与快速上手", "", "",
                 _lazy("welcome", "WelcomePage", win), "欢迎 欢迎 Welcome 首页", "#2E6BE6")
    win.register("home", "首页", "概览与快捷入口", "", "home",
                 HomeLazy, "主页 开始 quick", "#2E6BE6")

    # ---- 文档转换 ----
    win.register("w2p", "Word 转 PDF", "docx/doc/docm/rtf 转 PDF，保持排版", "文档转换", "doc",
                 _lazy("convert", "WordToPdfPage"), "docx doc word rtf pdf 转换 word2pdf", "#3B82F6")
    win.register("p2w", "PDF 转 Word", "将 PDF 还原为可编辑文档", "文档转换", "edit",
                 _lazy("convert", "PdfToWordPage"), "pdf word docx 转换 pdf2word", "#8B5CF6")
    win.register("o2p", "Office 转 PDF", "Excel / PowerPoint 导出 PDF", "文档转换", "page",
                 _lazy("convert", "OfficeToPdfPage"), "excel xlsx ppt pptx office 导出", "#10B981")
    win.register("pdfkit", "PDF 工具箱", "合并、拆分、页面编辑、加密解密、压缩", "文档转换", "lib",
                 _lazy("pdfkit", "PdfKitPage"), "pdf 合并 拆分 merge split 加密 解密 压缩 旋转 删除页", "#F59E0B")
    win.register("img", "图片工具", "格式转换、压缩、裁剪、图片与 PDF 互转", "文档转换", "photo",
                 _lazy("images", "ImagesPage"), "图片 png jpg webp 压缩 转换 合成 裁剪 crop 截取 剪裁", "#EC4899")
    win.register("textconv", "文本转换", "TXT/Markdown/HTML 与 PDF、Word 互转", "文档转换", "\uE8E9",
                 _lazy("textconvert", "TextConvertPage"), "txt markdown md html 文本 pdf word 提取文字", "#0EA5E9")
    win.register("ocr", "文字识别 OCR", "图片 / 扫描 PDF 提取文字，支持截图识字（离线）", "文档转换", "识",
                 _lazy("ocr", "OcrPage"), "ocr 文字识别 扫描 识字 截图 图片转文字 提取文字 扫描件", "#0EA5E9")

    # ---- 办公增强 ----
    win.register("files", "文件批量工具", "批量重命名、Word 批量替换文字", "办公增强", "folder",
                 lambda: _files_host(), "重命名 批量 替换 rename word 批量替换", "#6366F1")
    win.register("excel", "Excel 工具", "Excel 与 CSV 互转、多表合并", "办公增强", "Xls",
                 _lazy("excel", "ExcelPage"), "excel csv xlsx 表格 合并 互转", "#22C55E")

    # ---- 学习创作 ----
    win.register("worksheet", "口算练习卷", "随机生成加减乘除练习题，可打印", "学习创作", "123",
                 _lazy("worksheet", "WorksheetPage"), "练习题 口算 数学 加减乘除 打印 出题 学生 家长", "#F59E0B")
    win.register("rollcall", "随机点名", "课堂点名、活动抽奖", "学习创作", "people",
                 _lazy("rollcall", "RollCallPage"), "随机 点名 抽签 抽奖 课堂 班级", "#8B5CF6")
    win.register("paint", "画板", "绘画、形状标注、导出 PNG", "学习创作", "",
                 _lazy("paint", "PaintPage"), "画板 绘画 画笔 画图 涂鸦 标注 白板", "#10B981")
    win.register("richedit", "富文本编辑", "排版编辑、复制发布到网站", "学习创作", "",
                 _lazy("richedit", "RichEditPage"), "富文本 编辑 排版 文章 公众号 发布 复制 写作", "#0EA5E9")
    win.register("copybook", "字帖生成器", "田字格/米字格/拼音/英语字帖，可打印", "学习创作", "帖",
                 _lazy("copybook", "CopybookPage"), "字帖 田字格 米字格 方格 拼音 英语 四线 描红 练字 打印", "#F59E0B")
    win.register("wordtest", "单词默写卷", "中英默写卷生成，可打印与本地听写", "学习创作", "默",
                 _lazy("wordtest", "WordTestPage"), "单词 默写 听写 英语 卷子 单词表 打印", "#10B981")
    win.register("doodle", "涂鸦涂色本", "100 张线稿+导入图片转线稿：蜡笔/水彩/填色/贴纸/喷枪，作品夹管理，可打印", "学习创作", "涂",
                 _lazy("doodle", "DoodlePage"), "涂鸦 涂色 画画 绘画 线稿 模板 儿童 填色 打印 涂色页", "#10B981")
    win.register("wrongbook", "错题本", "截图收集错题，科目标签整理，一键组卷打印", "学习创作", "错",
                 _lazy("wrongbook", "WrongBookPage"), "错题本 错题 收集 组卷 打印 复习 科目 学生 家长", "#EF4444")
    win.register("poetry", "诗词启蒙", "615 篇蒙学古诗词：随机一首/每日一诗/背诵挖空", "学习创作", "诗",
                 _lazy("poetry", "PoetryPage"), "诗词 古诗 唐诗 三字经 千字文 声律启蒙 背诵 国学 随机 蒙学 启蒙", "#8B5CF6")

    # ---- 日期时间 ----
    win.register("today", "今日时钟", "年月日、农历节气与大屏实时时钟", "日期时间", "calendar",
                 _lazy("today", "TodayPage"), "今天 今日 时钟 日期 年月日 农历 节气 实时", "#3B82F6")
    win.register("ts", "时间戳工具", "时间戳互转、世界时钟、格式速查", "日期时间", "clock",
                 _lazy("timestamp", "TimestampPage"), "时间戳 timestamp unix 日期 时区 世界时钟", "#06B6D4")
    win.register("dc", "日期计算器", "日期间隔、推算与星期查询", "日期时间", "calendar",
                 _lazy("datecalc", "DateCalcPage"), "日期 计算 星期 工作日 倒计时", "#8B5CF6")
    win.register("timer", "倒计时 / 秒表", "毫秒级倒计时、计次秒表", "日期时间", "stopwatch",
                 _lazy("timer", "TimerPage"), "倒计时 秒表 计时 timer 定时 毫秒 番茄钟", "#F97316")

    # ---- 效率工具 ----
    win.register("shot", "截图工具", "框选截图、全局热键 Ctrl+Alt+A", "效率工具", "camera",
                 _lazy("shot", "ShotPage"), "截图 截屏 screenshot 框选 热键", "#0EA5E9")
    win.register("json", "JSON 工具", "格式化、校验、压缩与排序", "效率工具", "{ }",
                 _lazy("jsontool", "JsonPage"), "json 格式化 校验 压缩", "#6366F1")
    win.register("text", "文本工具", "编解码、哈希、清洗与统计", "效率工具", "Aa",
                 _lazy("texttool", "TextPage"), "base64 url unicode md5 sha 哈希 编码 解码 文本 去重", "#F59E0B")
    win.register("regex", "正则测试", "实时匹配与替换预览", "效率工具", ".*",
                 _lazy("regex", "RegexPage"), "正则 regex 匹配 替换", "#EF4444")
    win.register("uuid", "UUID 与进制", "生成 UUID、进制转换", "效率工具", "#",
                 _lazy("uuidtool", "UuidPage"), "uuid guid 进制 二进制 十六进制 hex", "#0EA5E9")
    win.register("units", "单位换算", "长度、重量、温度、数据大小等 7 类", "效率工具", "kg",
                 _lazy("unitstool", "UnitsPage"), "单位 换算 长度 重量 温度 面积 体积 速度 数据", "#F97316")
    win.register("calc", "计算器", "标准+科学：函数/阶乘/进制/历史/内存，全键盘", "效率工具", "=",
                 _lazy("calculator", "CalculatorPage"), "计算器 科学 函数 三角 阶乘 进制 历史 内存 求值", "#F97316")
    win.register("vtext", "古文竖排", "文字竖向排版：实例/字体字距/纸色字色/打印导出", "效率工具", "排",
                 _lazy("vtext", "VTextPage"), "竖排 古文 排版 文字 竖向 古籍 打印 字帖", "#F97316")
    win.register("textdisorder", "文本打乱", "字符/段落乱序与翻转，Word 导入导出，出排序练习题", "效率工具", "乱",
                 _lazy("textdisorder", "TextDisorderPage"), "打乱 乱序 文本 段落 翻转 练习题 排序 word 导出", "#F97316")
    win.register("textbox", "文本百宝箱", "摩斯码/提取URL邮箱手机号/Unicode/空白处理，17 种操作", "文本处理", "箱",
                 _lazy("textbox", "TextBoxPage"), "文本 摩斯码 提取 url 邮箱 手机号 数字 unicode 空格 空行 大写 小写 反转 分割", "#14B8A6")
    win.register("wheel", "决策转盘", "选择困难症救星：自定义选项，转盘/抽签帮你决定", "效率工具", "盘",
                 _lazy("wheel", "WheelPage"), "转盘 抽签 随机 选择 决策 困难 帮我选 抽奖 吃什么", "#F97316")
    win.register("pwd", "密码生成器", "高强度随机密码", "效率工具", "lock",
                 _lazy("password", "PasswordPage"), "密码 password 随机 安全", "#10B981")
    win.register("qr", "二维码生成", "文本或网址生成二维码", "效率工具", "qrcode",
                 _lazy("qrcode", "QrPage"), "二维码 qrcode qr 网址", "#EF4444")
    win.register("qrbatch", "二维码批量生成", "Word/TXT 导入链接批量生成二维码并打包", "效率工具", "批",
                 _lazy("qrbatch", "QrBatchPage"), "二维码 批量 生成 word 导入 打包 zip 链接", "#EF4444")

    # ---- 开发工具 ----
    win.register("api", "接口调试", "HTTP 请求、响应查看、cURL 导出", "开发工具", "code",
                 _lazy("api", "ApiPage"), "接口 http api postman 请求 调试 curl rest", "#2563EB")
    win.register("ws", "WebSocket 测试", "连接 ws/wss 服务收发消息调试", "开发工具", "WS",
                 _lazy("websocket", "WsPage"), "websocket ws wss 套接字 消息 调试", "#F97316")
    win.register("codefmt", "代码格式化", "SQL/XML/HTML/JS/CSS 美化压缩", "开发工具", "{;}",
                 _lazy("codefmt", "CodeFmtPage"), "格式化 sql xml html js javascript css 美化 压缩 代码", "#6366F1")
    win.register("diff", "文本对比", "两段文本逐行差异高亮", "开发工具", "A|B",
                 _lazy("difftool", "DiffPage"), "对比 diff 差异 文本 比较", "#8B5CF6")
    win.register("net", "网络工具", "本机 IP、Ping 测试、端口检查", "开发工具", "globe",
                 _lazy("nettool", "NetPage"), "网络 ip ping 端口 连通 host", "#10B981")
    win.register("color", "颜色工具", "HEX/RGB/HSL 转换、屏幕取色", "开发工具", "color",
                 _lazy("colortool", "ColorPage"), "颜色 hex rgb hsl 取色 color picker", "#EC4899")
    win.register("cheat", "开发速查", "HTTP 状态码、ASCII、Emoji、常用正则", "开发工具", "",
                 _lazy("cheatsheet", "CheatsheetPage"), "速查 状态码 ascii emoji 表情 正则 常用 对照表", "#0EA5E9")

    # ---- 系统 ----
    win.register("set", "设置", "主题、输出与偏好", "系统", "settings",
                 _lazy("settings", "SettingsPage"), "设置 主题 偏好 settings", "#64748B")
    win.register("about", "关于", "版本信息与使用说明", "系统", "info",
                 _lazy("about", "AboutPage"), "关于 版本 帮助 about", "#64748B")
    win.register("history", "输出历史", "每次成功转换/导出的输出文件记录", "系统", "clock",
                 _lazy("history", "HistoryPage"), "历史 输出 记录 找不到文件 输出中心", "#64748B")
    win.register("videoedit", "视频剪辑", "帧级剪辑：裁剪/排序/合并/配音/导出", "文档转换", "stopwatch",
                 _lazy("videoeditor", "VideoEditorPage"), "视频 剪辑 裁剪 合并 拼接 配音 音轨 导出 edl", "#EF4444")
    win.register("vtools", "视频工具箱", "提取音频 / 压缩 / 转 GIF / 截帧", "文档转换", "影",
                 _lazy("videotools", "VideoToolsPage"), "视频 音频 提取 mp3 m4a 压缩 gif 截帧 截图 转码", "#F97316")
    win.register("frogjump", "青蛙跳格", "QTE 卡点跳格休闲游戏：渡荷塘、卡绿区、冲连击", "休闲游戏", "🐸",
                 _lazy("frogjump", "FrogJumpPage"), "青蛙跳格 游戏 休闲 跳格 荷塘 QTE 卡点 放松 小游戏", "#10B981")
    win.register("idphoto", "证件照工具", "换底色（蓝/白/红）+ 标准尺寸 + 6寸排版打印", "文档转换", "照",
                 _lazy("idphoto", "IdPhotoPage"), "证件照 一寸 二寸 换底色 蓝底 白底 红底 排版 照片 打印", "#EC4899")
    win.register("wordfreq", "词频统计", "中英文词频、字数与占比分析", "效率工具", "频",
                 _lazy("wordfreq", "WordFreqPage"), "词频 统计 字数 分词 jieba 频率", "#6366F1")
    win.register("textorg", "文本整理", "去重排序提取格式化一键整理", "效率工具", "整",
                 _lazy("textorg", "TextOrgPage"), "文本 整理 去重 排序 提取 手机号 邮箱 url 格式化", "#14B8A6")
    win.register("pinyin", "汉字转拼音", "全拼/首字母/带声调，多音字处理", "效率工具", "拼",
                 _lazy("pinyin", "PinyinPage"), "拼音 转换 汉字 声调 首字母 pinyin", "#F59E0B")


def _files_host():
    """文件批量工具 = 批量重命名 + Word 批量替换 + 邮件合并 三个子页"""
    from PySide6.QtWidgets import QTabWidget

    from app.ui.widgets import PageTemplate

    class FilesHost(PageTemplate):
        def __init__(self):
            super().__init__("文件批量工具", "批量重命名、Word 替换、邮件合并，先预览再执行",
                             max_width=1400, no_scroll=True)
            tabs = QTabWidget()
            self.body.addWidget(tabs, 1)
            from app.ui.pages.files import BatchRenamePage, WordReplacePage
            from app.ui.pages.mailmerge import MailMergePage
            rename_page = BatchRenamePage()
            replace_page = WordReplacePage()
            merge_page = MailMergePage()
            for pg in (rename_page, replace_page, merge_page):
                pg.set_compact()
            tabs.addTab(rename_page, "批量重命名")
            tabs.addTab(replace_page, "Word 批量替换")
            tabs.addTab(merge_page, "邮件合并")

    return FilesHost()
