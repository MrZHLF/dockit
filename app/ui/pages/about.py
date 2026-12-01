# -*- coding: utf-8 -*-
"""关于页：版本信息、功能清单、隐私声明、更新日志"""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QLabel, QMessageBox, QVBoxLayout

from app.ui.appicon import brand_pixmap
from app.ui.theme import ThemeManager
from app.ui.widgets import Card, PageTemplate, ghost_btn
from app.version import APP_NAME, APP_VERSION, BUILD_DATE


class AboutPage(PageTemplate):
    def __init__(self):
        super().__init__("关于", "版本信息与使用说明", max_width=1400)

        c0 = Card()
        l0 = c0.layout()
        head = QHBoxLayout()
        icon = QLabel()
        icon.setPixmap(brand_pixmap(72))
        icon.setFixedSize(76, 76)
        icon.setScaledContents(True)
        head.addWidget(icon)
        info = QVBoxLayout()
        name = QLabel(f"{APP_NAME} v{APP_VERSION}")
        name.setObjectName("PageTitle")
        sub = QLabel(f"本地文档转换与效率工具箱 · 构建日期 {BUILD_DATE}")
        sub.setObjectName("PageSub")
        info.addWidget(name)
        info.addWidget(sub)
        import subprocess as _sp
        self.update_btn = ghost_btn("检查更新", "refresh")
        self.update_btn.setToolTip("联网检查是否有新版本（可 在设置 → 更新源 配置地址）")
        self.update_btn.clicked.connect(self._check_update)
        head.addStretch(1)
        head.addWidget(self.update_btn)
        l0.addLayout(head)
        _desc = QLabel("一次安装，覆盖办公与开发日常 25+ 个高频场景；文件处理全部在本地完成，"
                       "不上传任何数据，仅「接口调试 / 网络工具」由你主动发起网络请求。")
        _desc.setWordWrap(True)   # 不换行的长描述会把整卡最小宽顶到 1200+
        info.addWidget(_desc)
        head.addLayout(info, 1)
        l0.addLayout(head)
        self.body.addWidget(c0)

        # ---- 授权状态 ----
        from app.core import license as lic
        c_lic = Card()
        l_lic = c_lic.layout()
        row_lic = QHBoxLayout()
        t_lic = QLabel("授权")
        t_lic.setObjectName("CardTitle")
        row_lic.addWidget(t_lic)
        row_lic.addStretch(1)
        self._lic_status = QLabel()
        row_lic.addWidget(self._lic_status)
        self._lic_btn = ghost_btn("更换激活码")
        self._lic_btn.clicked.connect(self._change_license)
        row_lic.addWidget(self._lic_btn)
        l_lic.addLayout(row_lic)
        lic_hint = QLabel(f"激活方式：关注公众号「{lic.OA_NAME}」→ 发送关键词「{lic.KEYWORD}」→ 复制收到的激活码。"
                          "激活免费、只需一次、全程离线。")
        lic_hint.setObjectName("HintLabel")
        lic_hint.setWordWrap(True)
        l_lic.addWidget(lic_hint)
        self.body.addWidget(c_lic)

        c1 = Card()
        l1 = c1.layout()
        t1 = QLabel("功能清单")
        t1.setObjectName("CardTitle")
        l1.addWidget(t1)
        feats = [
            ("文档转换", "Word→PDF · PDF→Word · Excel/PPT→PDF · PDF 合并/拆分/加密/压缩 · 图片转换压缩 · 图片与 PDF 互转 · TXT/MD/HTML 转换"),
            ("办公增强", "批量重命名 · Word 批量替换 · Excel↔CSV · 多表合并"),
            ("日期时间", "时间戳互转 · 世界时钟/时区 · 14 种格式速查 · 日期间隔/推算"),
            ("效率工具", "截图（Ctrl+Alt+A）· JSON · 编解码/哈希/清洗 · 正则 · UUID/进制 · 单位换算 · 密码 · 二维码"),
            ("开发工具", "HTTP 接口调试（cURL 导出）· 文本对比 · 网络 Ping/端口检查 · 颜色转换与屏幕取色"),
        ]
        for name, desc in feats:
            row = QHBoxLayout()
            dot = QLabel("●")
            dot.setStyleSheet(f"color:{ThemeManager.instance().pal['accent']};font-size:11px;")
            row.addWidget(dot)
            tt = QLabel(f"{name}：{desc}")
            tt.setWordWrap(True)
            row.addWidget(tt, 1)
            l1.addLayout(row)
        self.body.addWidget(c1)

        c2 = Card()
        l2 = c2.layout()
        t2 = QLabel("常见问题")
        t2.setObjectName("CardTitle")
        l2.addWidget(t2)
        faqs = [
            ("Word 转 PDF 效果如何？",
             "优先调用本机 Microsoft Word 引擎，与 Office 手动另存为 PDF 完全一致；未安装 Office 时自动改用 LibreOffice 或内置引擎（基础样式）。"),
            ("PDF 转 Word 可以还原排版吗？",
             "基于版面分析还原文字、表格与段落，对文字型 PDF 效果良好；纯扫描件（图片型）无法提取文字。"),
            ("杀毒软件提示未知发布者？",
             "程序未购买代码签名证书，属正常现象。可放心在本机使用，或由公司 IT 统一分发。"),
        ]
        for q, a in faqs:
            q_lab = QLabel(f"Q：{q}")
            q_lab.setStyleSheet("font-weight:600;")
            q_lab.setWordWrap(True)
            l2.addWidget(q_lab)
            a_lab = QLabel(f"A：{a}")
            a_lab.setObjectName("HintLabel")
            a_lab.setWordWrap(True)
            l2.addWidget(a_lab)
        self.body.addWidget(c2)

        c3 = Card()
        l3 = c3.layout()
        t3 = QLabel("更新日志")
        t3.setObjectName("CardTitle")
        l3.addWidget(t3)
        log = QLabel(
"v1.71.3（2026-12-01）\n"
            "  · 修复：诗词启蒙分享图右下角二维码上移左移——不再压住装裱线框，四周留出米色净空\n"
"v1.71.2（2026-12-01）\n"
            "  · 修复：标题栏双击最大化后无法再双击还原——改用几何区域判断，点在标题文字上也生效，窗口按钮区不误触\n"
            "  · 优化：切换主题色/深浅色卡顿——去掉多余的控件全量重抛光，逛完全部页面后切换从 1.3 秒降到 0.9 秒，日常使用约 0.12 秒\n"
"v1.71.1（2026-12-01）\n"
            "  · 修复：词频统计点「开始统计」没反应——结果写进了隐藏控件，现正常显示统计表格与摘要\n"
            "  · 修复：文本清洗加「试一试」示例与点击反馈，空输入会提示，不再看起来没反应\n"
"v1.71.0（2026-11-29）\n"
            "  · 发布：统一版本至 1.71.0，补齐 1.41~1.71 更新日志，重打安装包与便携包\n"
            "  · 修复：决策转盘重构——指针扇区与结果严格一致（50 组像素采样验证），文字水平不随盘旋转\n"
            "  · 收尾：v1.68~v1.70 为页面懒加载与交互打磨（v1.70 起页面模块全面懒加载，欢迎页 0.4 秒即可点）\n"
            "v1.67.0（2026-11-21）\n"
            "  · 打磨：青蛙美术重制——头身联合轮廓描边、琥珀大眼+眼神光、微笑嘴线、前后脚趾、鸣叫鼓喉、落水 X 眼\n"
            "  · 打磨：水面质感重制——三层渐变、大涌浪软带、双层视差波纹、日光碎光随机闪烁、雨天水面涟漪圈\n"
            "v1.66.0（2026-11-21）\n"
            "  · 修复：青蛙跳格按空格无反应——点过难度下拉框后焦点被抢占，控件全部改为仅点击聚焦、画布直接接管按键、切页自动聚焦\n"
            "  · 修复：难度切换无响应——开始页立即生效，任何时候切换都有吐司确认\n"
            "  · 修复：画布任意位置点击=卡点（对齐原作 pointerdown 行为，不只是点 GO 圆钮）\n"
            "  · 打磨：场景整体重绘——平滑树线剪影、水面渐变+日光水路、荷叶径向渐变+叶脉+倒影、青蛙渐变+眼神光、玻璃 QTE 面板+刻度、面板水平居中\n"
            "  · 交互：面板按钮不再抢占键盘焦点（空格始终可控）\n"
            "v1.65.0（2026-11-21）\n"
            "  · 新增：「休闲游戏」场景组 + 青蛙跳格——QTE 卡点跳格（复刻 frog-jump）：光标扫到绿区按空格，卡进金色正中=完美连击\n"
            "  · 特色：四季晨昏 8 塘风景剧本（晴/雨/雪/雷暴闪电）、漂移荷叶、沉降荷叶限时起跳、渡塘庆祝彩带\n"
            "  · 增强：难度三档（轻松/标准/硬核）、生涯统计（累计跳格/局数/最长连击）、程序化音效（连击音阶随连击升调）\n"
            "  · 自检：377 → 389 项（游戏端到端：起跳/连击/落水/结算/暂停/重开全链路）\n"
            "v1.64.0（2026-11-21）\n"
            "  · 新增：错题本「错题统计」——科目分布条形图 + 近 7/30 天新增摘要，点击条形只看该科\n"
            "  · 修复：截图「📌 贴图」按钮从未可用（缺失布局组件导入，点击静默失败）\n"
            "  · 新增：贴图支持拖动移动 + 右键菜单（复制/保存/关闭），滚轮缩放不变\n"
            "  · 新增：诗词分享卡右下角嵌入公众号二维码位（推广闭环）\n"
            "  · 自检：371 → 377 项\n"
            "v1.63.0（2026-11-20）\n"
            "  · 新增：诗词「生成分享图」——米色宣纸卡片 + 楷体排版，长诗自动换行居中，一键存 PNG 发朋友圈\n"
            "  · 新增：决策转盘「投影全屏」——黑底大转盘投到课堂大屏/电视，空格或点 GO 开始，Esc 退出\n"
            "  · 新增：口算练习卷「竖式计算」——小学竖式排版（上数/符号下数/横线/答题留白），勾选自动锁定加减\n"
            "  · 自检：361 → 371 项（三项新功能全部纳入自动化断言）\n"
            "v1.62.0（2026-11-20）\n"
            "  · 新增：「试一试」示例按钮铺开到 10 个工具——单位换算/文本编解码/计算器/时间戳/颜色/二维码/网络/UUID/密码/接口调试，一键填入示例立即出结果\n"
            "  · 体检：浅色主题全量 53 页整窗截图重拍存档\n"
            "v1.61.0（2026-11-20）\n"
            "  · 修复：运行中点击明暗切换后，部分页面大标题仍是深色（暗底暗字看不清）——主题应用后强制全量刷新样式\n"
            "  · 修复：PDF 页码样式下拉框的内部命名遮蔽了控件基类方法（深色体检暴露的隐患）\n"
            "  · 优化：画板颜色色块描边在深色模式下可见（之前墨黑色块与背景融为一体）\n"
            "  · 体检：深色模式全量 53 页逐页目检通过（修复截图工具对透明背景渲染失真的问题）\n"
            "v1.60.0（2026-11-20）\n"
            "  · 修复：画板「重做」按钮失效（撤销后重做无反应——撤销栈守卫写错）\n"
            "  · 新增：画板空态引导——首次打开不再是一片空白，提示可直接拖动绘制\n"
            "  · 优化：6 个页面在常用窗口宽度下不再横向溢出（文本打乱/文本百宝箱/接口调试/富文本/视频导出栏/关于页）\n"
            "  · 优化：视频剪辑导出栏文案精简（高画质/合并导出/1x/替换原声），不再被挤压截断\n"
            "  · 体检：全量 54 页横向溢出扫描清零（1360 宽度）\n"
            "v1.59.0（2026-11-20）\n"
            "  · 修复：点击导航/收起展开分组时的画面闪烁——页面切换与分组动画全程阻断中间绘制，切换一次只上屏一帧\n"
            "  · 修复：「收起/展开全部分组」配置写反导致按钮永远无法反向、重启后折叠状态与所见不符\n"
            "  · 新增：导航分组折叠/展开 150ms 平滑动画；搜索清空后自动恢复你的折叠状态\n"
            "  · 优化：涂鸦页布局重排——底部打印/导出栏跨整页、模板库可一键收起（画布最大 72%）、缩放按钮显示正常、1024 窄窗口不横向溢出\n"
            "  · 打磨：全局 UI 细节（输入框悬停/占位符颜色、菜单分隔线、标签页分隔线、复选框悬停、深色模式一致性），清理 60+ 行失效样式\n"
            "  · 体检：53 页 × 双主题截图逐张目检；画板/竖排文本图标按钮补全提示\n"
            "v1.58.0（2026-11-19）\n"
            "  · 线稿库突破 120 张！（新增恐龙/小马/松鼠/鲸鱼/瓢虫/河马/挖掘机/消防车/帆船/向日葵/海浪/甜甜圈/汉堡/铅笔/书包/月饼/铃铛/糖葫芦/樱花/雪橇）\n"
            "v1.57.0（2026-11-18）\n"
            "  · 体验：字帖输入框加高 + 「试一试」示例按钮；文本清洗勾选后立即生效（不用再点一键清洗）\n"
            "  · 体验：Ctrl+Enter 快捷键覆盖默写卷/字帖/练习卷/诗词；OCR 显示预计剩余时间\n"
            "  · 安全：错题本删除、历史清空等危险操作增加二次确认\n"
            "  · 优化：「文本对比」从开发调试移到文本处理菜单\n"
            "  · 修复：决策转盘标签方向与扇区一致（之前标签画在隔壁扇区上）；抽签高亮停格与结果一致\n"
            "  · 性能：配置写入防抖落盘（菜单点击提速 15 倍）；涂鸦画布增量重绘（工具不卡）\n"
            "v1.56.0（2026-11-18）\n"
            "  · 性能：涂鸦模板缩略图渲染提速 100 倍（943ms → 9ms），分类切换/搜索即时响应\n"
            "  · 体检：启动 3.0s、全页导航 19ms/次、内存 550MB 无泄漏（全部健康）\n"
            "v1.55.0（2026-11-17）\n"
            "  · 线稿库突破 100 张！（新增海豚/骆驼/猴子/狐狸/绵羊/海星/蜘蛛/出租车/轮船/拖拉机/柳树/稻草人/雪山/冰箱/洗衣机/沙发/礼物盒）\n"
            "  · 新增：涂鸦模板搜索框（百张线稿按名称秒查）\n"
            "v1.54.0（2026-11-17）\n"
            "  · 体验细节全面打磨：Ctrl+Enter 一键生成覆盖全部创作工具（默写卷/字帖/练习卷/诗词）；OCR 识别进度显示预计剩余时间；OCR 初始化提示改为真实耗时\n"
            "  · 安全：错题本删除、历史清空等危险操作增加二次确认\n"
            "v1.53.0（2026-11-17）\n"
            "  · 性能：菜单点击提速 15 倍（配置写入改防抖落盘，消除每次点击 ~250ms 磁盘同步卡顿）\n"
            "  · 优化：激活状态等关键数据仍立即落盘；退出时自动保存未刷新的设置\n"
            "v1.52.0（2026-11-17）\n"
            "  · 新增：涂鸦作品「分享导出/导入」——作品夹一键打包 zip 发给老师，导入自动合并不覆盖\n"
            "v1.51.0（2026-11-17）\n"
            "  · 涂鸦线稿库再次扩充：55 → 80 张（新增海龟/小鹿/大象/章鱼/蜜蜂/刺猬/小鼠/热气球/潜水艇/摩托车/货车/椰子树/荷花/竹子/仙人掌/电视/台灯/荷包蛋/帽子/红包/汤圆/粽子/燕子/汽水/麦穗）\n"
            "  · 新增：模板搜索框（80 张线稿按名称秒查）；首页足迹行点击直达工具\n"
            "v1.50.0（2026-11-16）\n"
            "  · 新增：涂鸦模板搜索框（55 张线稿按名称秒查）\n"
            "  · 新增：首页「使用足迹」行点击直达工具\n"
            "  · 修复：涂鸦画布在 1360 宽度下模板卡被挤出窗口（布局适配重写）\n"
            "v1.49.0（2026-11-15）\n"
            "  · 涂鸦线稿库大扩充：28 → 55 张（新增小熊/小猪/青蛙/企鹅/蜗牛/狮子/猫头鹰/火车/公交车/自行车/直升机/云朵/山峰/郁金香/松树/机器人/闹钟/气球/茶杯/书本/圣诞袜/烟花/月亮/冰棍/枫叶/手套等）\n"
            "v1.48.0（2026-11-15）\n"
            "  · 新增：涂鸦「拼版打印」——空白线稿可选 1/2/4 张拼一页 A4，省纸省墨\n"
            "  · 新增：画布缩放控制（➖/➕/适应，最高 250%）——放大画细节\n"
            "  · 新增：涂鸦快捷键 Ctrl+Z 撤销 / Ctrl+Y 重做 / Ctrl+S 保存作品\n"
            "v1.47.0（2026-11-15）\n"
            "  · 新增：首页「使用足迹」看板——高频工具 Top5 横条统计（按使用次数排序）\n"
            "  · 新增：涂鸦画布空态引导（选模板→选颜色→涂色三步上手，不挡绘画）\n"
            "v1.46.0（2026-11-15）\n"
            "  · 新增：四种笔头——蜡笔颗粒 / 水彩晕染 / 马克笔高亮 / 画笔实心，全部不出线框\n"
            "  · 新增：作品夹——涂鸦可保存、管理、随时载回继续涂（双层保存可续涂）\n"
            "  · 新增：填色/贴纸/保存提示音（可关）；模板 28 张并新增「四季」分类\n"
            "  · 优化：涂鸦画布滚动定位修复，模板加载自动回到画纸顶部\n"
            "v1.45.0（2026-11-14）\n"
            "  · 重磅：涂鸦涂色本全面升级——「线内涂色」画笔/橡皮/贴纸/喷枪自动不出线框\n"
            "  · 模板 12 → 24 张（新增小兔/小鸡/小狗/熊猫/小船/飞机/蘑菇/彩虹/冰淇淋/雨伞/圣诞树/灯笼，5 大分类）\n"
            "  · 画布升级 1080×1528（打印更清晰）；新增导入图片自动转线稿（照片/卡通图都可涂）\n"
            "  · 新增工具：直线/矩形/椭圆、贴纸印章、喷枪、最近使用色\n"
            "v1.44.0（2026-11-13）\n"
            "  · 新增：涂鸦涂色本——内置 4 类 12 张线稿模板（动物/交通/自然/生活），画笔涂色、油漆桶填色、橡皮、撤销重做\n"
            "  · 新增：涂鸦可「打印作品」或「打印空白线稿」（家长可批量打印涂色页），支持导出 PNG\n"
            "  · 优化：首页工具数 50 → 51（新增涂鸦入口）\n"
            "v1.43.0（2026-11-13）\n"
            "  · 新增：转换工具「最近输出」快捷入口——上次输出的文件名直接显示在页面上，点击直达（重启不丢）\n"
            "  · 新增：空态引导——输出历史 / OCR / 词频统计 / 文本对比的空白状态改为图标+步骤提示\n"
            "  · 优化：输出历史支持「没有匹配记录」与「还没有记录」两种空态区分\n"
            "v1.42.1（2026-11-13）\n"
            "  · 优化：深色模式全面体检（53 页逐一截图核对）——修复输出历史页表格白底刺眼，树/表格控件全部主题化\n"
            "v1.42.0（2026-11-12）\n"
            "  · 重要修复：设置数据此前误存注册表 → 自动迁移到 %APPDATA%\\DocKit\\DocKit.ini（激活状态/主题/偏好全部保留）\n"
            "  · 新增：设置 → 数据与隐私「备份全部数据 / 从备份恢复」，换电脑迁移一键完成\n"
            "  · 新增：8 个文字工具「试一试」示例按钮（默写卷/文本整理/文本百宝箱/词频/对比/正则/JSON/拼音）\n"
            "  · 修正：首页与搜索里单词默写卷的介绍文案（已无答案页）\n"
            "v1.41.3（2026-11-11）\n"
            "  · 优化：快速点菜单不再卡顿（页面启动后后台预构建，首次进入 <150ms）\n"
            "  · 优化：Word→PDF 引擎探测转后台（原首次打开该页卡 ~1 秒）\n"
            "  · 优化：诗词库简体数据落盘缓存（加载 270ms → 13ms），简繁切换不再卡\n"
            "v1.41.2（2026-11-11）\n"
            "  · 单词默写卷：移除答案页，试卷排版全面优化（标题区/分隔线/书写线）\n"
            "v1.41.1（2026-11-11）\n"
            "  · 修复：窗口无法拖拽边缘调整大小（拖拽热区覆盖透明阴影边）\n"
            "  · 修复：字帖生成器预览空白（预览容器不随内容生长）\n"
            "  · 修复：单词默写卷导出 PDF 字小看不清、答案印在卷面上，重排试卷版式\n"
            "  · 修复：文字识别 OCR 完成后清空文件列表 → 保留文件并新增「预览原图」对照检查\n"
            "  · 修复：文本整理去重对带空格行/单行清单不生效；提取邮箱/URL/手机号兼容中文混排\n"
            "  · 修复：错题本新增使用说明（三步上手）\n"
            "  · 优化：应用图标全面重制（4 倍超采样 + 7 档尺寸，桌面高清不模糊）\n"
            "  · 修复：窗口只能上下拖、左右/四角拖不动（改手动缩放并放开欢迎页最小宽限制）\n"
            "v1.0.0（2026-10-31）\n"
            "  · 首个正式版本：8 大文档转换功能 + 9 个日常效率工具\n"
            "  · 浅色/深色主题 + 4 套主题色，跟随系统自动切换\n"
            "  · 批量拖拽转换、输出目录自选、同名文件策略、转换后自动打开文件夹")
        log.setObjectName("HintLabel")
        log.setWordWrap(True)
        l3.addWidget(log)
        self.body.addWidget(c3)
        self.body.addStretch(1)

        # ---------- 使用手册 ----------
        manual = Card()
        ml = manual.layout()
        mt = QLabel("使用手册")
        mt.setObjectName("CardTitle")
        ml.addWidget(mt)
        manual_text = QLabel(
            "<b>快速上手</b><br>"
            "① <b>Ctrl+K</b> 快速搜索任意工具（支持拼音首字母）<br>"
            "② 从左侧导航按场景分组找工具，或从首页场景卡进入<br>"
            "③ 处理完成后点「打开输出文件夹」或到「输出历史」查看<br>"
            "<br><b>常用快捷键</b><br>"
            "Ctrl+K 快速启动 · Ctrl+Enter 当前页执行 · Ctrl+Alt+A 全局截图 · Ctrl+V 错题本粘贴<br>"
            "<br><b>文件保存</b><br>"
            "默认保存到源文件所在目录（可在 设置 → 默认位置 修改）<br>"
            "所有输出文件在「输出历史」可查<br>"
            "<br><b>数据安全</b><br>"
            "所有文件处理功能完全离线运行，不上传任何文件<br>"
            "错题本数据在 设置 → 数据与隐私 查看路径并可备份<br>"
            "<br><b>常见问题</b><br>"
            "Q：杀毒软件报毒？→ 未购买代码签名的正常现象，选择「仍要运行」<br>"
            "Q：扫描版 PDF 不能转 Word？→ 请先用「OCR 可搜索化」处理<br>"
            "Q：深色模式某些文字看不清？→ 已在持续优化，切换主题试试<br>"
            "Q：如何卸载？→ 直接删除文件夹即可（数据在 AppData 可手动备份）")
        manual_text.setObjectName("HintLabel")
        manual_text.setWordWrap(True)
        manual_text.setTextInteractionFlags(Qt.TextSelectableByMouse)
        ml.addWidget(manual_text)
        self.body.addWidget(manual)

        self.body.addStretch(1)
        self._refresh_license()

    # ---------------- 检查更新 ----------------
    def _check_update(self):
        """联网检查新版本：支持 GitHub Release 与自定义 JSON 清单（异步不阻塞）"""
        from app.core.config import Config
        from app.core.updater import UpdateError, fetch_update_info, is_newer
        from app.ui.worker import FnWorker
        url = str(Config.get("app/update_url", "") or "").strip()
        if not url:
            self.toast("未配置更新源：请在 设置 → 更新源 填写地址", "warn")
            return
        self.update_btn.setEnabled(False)
        self.update_btn.setText("检查中…")

        def job():
            return fetch_update_info(url)

        def done(result):
            self.update_btn.setEnabled(True)
            self.update_btn.setText("检查更新")
            if isinstance(result, Exception):
                msg = str(result) if isinstance(result, UpdateError) else f"{type(result).__name__}: {result}"
                self.toast(f"检查失败：{msg}", "error")
                return
            try:
                if is_newer(result.version, APP_VERSION):
                    self._show_update_available(result)
                else:
                    self.toast(f"已是最新版本（v{APP_VERSION}）", "success")
            except Exception as e:
                self.toast(f"检查失败：{e}", "error")

        self._update_worker = FnWorker(job)
        self._update_worker.done.connect(done)
        self._update_worker.start()

    def _show_update_available(self, info):
        """发现新版本：toast 提示 + 弹出下载确认（有下载地址时）"""
        remote_ver = info.version
        download_url = info.download_url
        self.toast(f"发现新版本 v{remote_ver}！", "warn")
        if not download_url:
            if info.release_page:
                from PySide6.QtCore import QUrl
                from PySide6.QtGui import QDesktopServices
                r = QMessageBox.question(
                    self.window(), "发现新版本",
                    f"发现新版本 v{remote_ver}（当前 v{APP_VERSION}）\n\n"
                    f"未找到可自动下载的安装包。\n是否打开发布页手动下载？",
                    QMessageBox.Yes | QMessageBox.No)
                if r == QMessageBox.Yes:
                    QDesktopServices.openUrl(QUrl(info.release_page))
            else:
                self.toast("请在发布页手动下载新版本", "info")
            return
        r = QMessageBox.question(
            self.window(), "发现新版本",
            f"发现新版本 v{remote_ver}（当前 v{APP_VERSION}）\n\n"
            f"是否立即下载并安装？\n（安装为覆盖升级，个人数据不会丢失）",
            QMessageBox.Yes | QMessageBox.No)
        if r != QMessageBox.Yes:
            return
        self._download_update(download_url, remote_ver)

    def _download_update(self, url: str, remote_ver: str = ""):
        """下载新版安装包到临时目录（后台线程 + 进度对话框），完成后提示运行覆盖安装"""
        import os as _os
        from PySide6.QtWidgets import QProgressDialog
        from app.ui.worker import FnWorker
        ver = remote_ver or APP_VERSION
        dst = _os.path.join(_os.environ.get("TEMP", _os.getcwd()),
                            f"DocKit-Setup-{ver}_update.exe")
        self.update_btn.setEnabled(False)
        self.update_btn.setText("下载中…")

        dlg = QProgressDialog("正在下载新版本…", "取消", 0, 100, self.window())
        dlg.setWindowTitle("下载更新")
        dlg.setWindowModality(Qt.WindowModal)
        dlg.setMinimumDuration(0)
        dlg.setAutoClose(False)
        dlg.setAutoReset(False)
        dlg.setValue(0)

        def job():
            import requests
            r = requests.get(url, stream=True, timeout=30,
                             headers={"User-Agent": f"DocKit/{APP_VERSION}"})
            r.raise_for_status()
            total = int(r.headers.get("content-length", 0) or 0)
            got = 0
            with open(dst, "wb") as f:
                for chunk in r.iter_content(chunk_size=256 * 1024):
                    if dlg.wasCanceled():
                        raise RuntimeError("已取消下载")
                    f.write(chunk)
                    got += len(chunk)
                    if total:
                        dlg.setValue(min(100, int(got / total * 100)))
            return dst

        def done(result):
            dlg.close()
            self.update_btn.setEnabled(True)
            self.update_btn.setText("检查更新")
            if isinstance(result, Exception):
                self.toast(f"下载失败：{result}", "error")
                return
            dlg.setValue(100)
            self.toast("下载完成，正在启动安装程序（覆盖升级，个人数据不会丢失）…", "success")
            import subprocess as _sp
            try:
                _sp.Popen([result, "/VERYSILENT", "/SUPPRESSMSGBOXES",
                           "/CLOSEAPPLICATIONS", "/RESTARTAPPLICATIONS"])
            except Exception as e:
                self.toast(f"自动启动安装失败：{e}\n请手动运行下载的文件：{result}", "warn")

        self._dl_worker = FnWorker(job)
        self._dl_worker.done.connect(done)
        self._dl_worker.start()
        dlg.show()

    # ---------------- 授权状态 ----------------
    def _refresh_license(self):
        from app.core import license as lic
        accent = ThemeManager.instance().pal["accent"]
        if lic.is_activated():
            self._lic_status.setText(f"已激活 · 感谢关注「{lic.OA_NAME}」")
            self._lic_status.setStyleSheet(f"color:{accent};font-weight:700;")
        else:
            self._lic_status.setText("未激活")
            self._lic_status.setStyleSheet("color:#D64545;font-weight:700;")

    def _change_license(self):
        from app.ui.activate import ActivateDialog
        if ActivateDialog(self.window()).exec():
            self._refresh_license()

    def showEvent(self, e):
        super().showEvent(e)
        self._refresh_license()
