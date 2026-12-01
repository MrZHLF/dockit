# -*- coding: utf-8 -*-
"""文档转换引擎（facade）。

原为单文件 converters.py，现按引擎域拆分为子模块，本文件全量再导出，
保持 `from app.core.converters import X` 与 `from app.core import converters`
两种既有用法完全兼容（包括打包配置 app.spec 的依赖分析）。

拆分结构：
  common       异常定义 + 基础工具（冲突处理/页码范围/路径规范化）
  wordengines  Word→PDF 降级链（Word COM → LibreOffice → 内置引擎）、PDF→Word、Office→PDF
  pdftools     PDF 工具箱（合并/拆分/转图/删页/旋转/加密/解密/压缩）
  imgtools     图片互转压缩 · 多图合成 PDF
  texttools    文本类转换（TXT/Markdown/HTML→PDF、PDF/Word→TXT）
  exceltools   Excel↔CSV · 多表合并
  filetools    批量重命名 · Word 批量替换文字
"""
from .common import (  # noqa: F401
    ComStartError,
    SkipFile,
    UserError,
    _norm,
    fitz,
    human_size,
    parse_ranges,
    resolve_conflict,
)
from .wordengines import (  # noqa: F401
    _docx_to_pdf_builtin,
    _word_com_open_pdf,
    detect_word_engine,
    find_soffice,
    office_to_pdf,
    pdf_to_word,
    word_com_available,
    word_to_pdf,
)
from .pdftools import (  # noqa: F401
    _open_pdf,
    pdf_compress,
    pdf_decrypt,
    pdf_delete_pages,
    pdf_encrypt,
    pdf_merge,
    pdf_nup,
    pdf_page_numbers,
    pdf_rotate,
    pdf_split,
    pdf_to_images,
    pdf_watermark,
)
from .imgtools import PIL_FORMATS, convert_image, images_to_pdf  # noqa: F401
from .texttools import (  # noqa: F401
    _escape_html,
    _story_to_pdf,
    docx_to_text,
    html_to_pdf,
    markdown_to_pdf,
    pdf_to_text,
    txt_to_pdf,
)
from .exceltools import (  # noqa: F401
    _EXCEL_TYPES,
    _load_workbook_data,
    _sniff_csv,
    csv_to_excel,
    excel_merge,
    excel_to_csv,
)
from .filetools import apply_rename, batch_rename, docx_replace_text  # noqa: F401
from .mailmerge import mail_merge  # noqa: F401
from .idphoto import make_id_photo, replace_background, layout_sheet  # noqa: F401
from app.core.imagefx import read_exif, strip_exif  # noqa: F401
