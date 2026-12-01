# -*- coding: utf-8 -*-
"""OCR 文字识别引擎（开源 RapidOCR + onnxruntime，模型随包内置，全离线）。
支持图片与扫描版 PDF（fitz 渲染 → 逐页识别），结果按阅读顺序分行。"""
import io
import os

from PIL import Image

try:
    import pymupdf as fitz
except ImportError:
    import fitz


class OcrError(Exception):
    """面向用户的 OCR 错误"""


_engine = None


def get_engine():
    """懒加载全局引擎（首次约 1~2 秒，之后复用）"""
    global _engine
    if _engine is None:
        try:
            from rapidocr_onnxruntime import RapidOCR
        except ImportError:
            raise OcrError("OCR 组件不可用（rapidocr_onnxruntime 未安装）")
        _engine = RapidOCR()
    return _engine


def _join_line(parts: list) -> str:
    """一行内多个文本框拼接：英文单词间补空格，中文直接连接"""
    out = ""
    for _x, t in parts:
        if out and out[-1].isascii() and out[-1].isalnum() and t and t[0].isascii() \
                and t[0].isalnum():
            out += " "
        out += t
    return out


def _group_lines(items) -> str:
    """把 OCR 检测框按行聚类（纵向重叠 ≥40% 视为同行），输出阅读顺序文本"""
    if not items:
        return ""
    rows = []
    for box, text, _score in items:
        ys = [float(p[1]) for p in box]
        xs = [float(p[0]) for p in box]
        rows.append({"y0": min(ys), "y1": max(ys), "x": min(xs), "text": str(text)})
    rows.sort(key=lambda r: (r["y0"], r["x"]))
    lines = []
    for r in rows:
        placed = False
        for line in lines:
            ov = min(r["y1"], line["y1"]) - max(r["y0"], line["y0"])
            h = min(r["y1"] - r["y0"], line["y1"] - line["y0"])
            if h > 0 and ov / h >= 0.4:
                line["parts"].append((r["x"], r["text"]))
                line["y0"] = min(line["y0"], r["y0"])
                line["y1"] = max(line["y1"], r["y1"])
                placed = True
                break
        if not placed:
            lines.append({"y0": r["y0"], "y1": r["y1"], "parts": [(r["x"], r["text"])]})
    lines.sort(key=lambda l: (l["y0"], l["y1"]))
    return "\n".join(_join_line(sorted(l["parts"])) for l in lines)


def ocr_pil(img: Image.Image) -> tuple[str, int]:
    """识别 PIL 图像，返回 (文本, 文本行数)"""
    import numpy as np
    if img.mode not in ("RGB", "L"):
        img = img.convert("RGB")
    result, _elapse = get_engine()(np.asarray(img))
    text = _group_lines(result or [])
    return text, len([l for l in text.splitlines() if l.strip()])


def ocr_image(path: str) -> tuple[str, int]:
    """识别图片文件"""
    path = os.path.normpath(path)
    if not os.path.exists(path):
        raise OcrError(f"文件不存在：{path}")
    try:
        img = Image.open(path)
    except Exception as e:
        raise OcrError(f"无法打开图片：{os.path.basename(path)}（{e}）")
    try:
        return ocr_pil(img)
    except OcrError:
        raise
    except Exception as e:
        raise OcrError(f"识别失败：{os.path.basename(path)}（{e}）")


def parse_page_spec(spec: str, total: int) -> list[int]:
    """页码范围语法：空=全部；"1-3,5" = 指定页（1 基）"""
    spec = (spec or "").strip()
    if not spec:
        return list(range(1, total + 1))
    pages = []
    for part in spec.replace("，", ",").split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            a, _sep, b = part.partition("-")
            try:
                a_i, b_i = int(a), int(b)
            except ValueError:
                raise OcrError(f"页码范围无法识别：{part}")
            pages.extend(range(max(1, a_i), min(total, b_i) + 1))
        else:
            try:
                i = int(part)
            except ValueError:
                raise OcrError(f"页码无法识别：{part}")
            if 1 <= i <= total:
                pages.append(i)
    return sorted(set(p for p in pages if 1 <= p <= total))


def ocr_pdf(path: str, page_spec: str = "", dpi: int = 200,
            page_marker: bool = True, progress=None) -> tuple[str, int]:
    """识别（扫描版）PDF：fitz 渲染为位图后逐页 OCR。返回 (文本, 实际识别页数)。
    progress(cur_page, total_pages) 用于 UI 页级进度。"""
    path = os.path.normpath(path)
    if not os.path.exists(path):
        raise OcrError(f"文件不存在：{path}")
    try:
        doc = fitz.open(path)
    except Exception as e:
        raise OcrError(f"无法打开 PDF：{os.path.basename(path)}（{e}）")
    try:
        total = len(doc)
        pages = parse_page_spec(page_spec, total)
        if not pages:
            raise OcrError("页码范围为空")
        zoom = dpi / 72.0
        out = []
        for _k, i in enumerate(pages, 1):
            if progress:
                try:
                    progress(_k, len(pages))
                except Exception:
                    pass
            page = doc[i - 1]
            pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), alpha=False)
            img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
            text, _n = ocr_pil(img)
            if page_marker and total > 1:
                out.append(f"【第 {i} 页】\n{text}" if text else f"【第 {i} 页】（未识别到文字）")
            else:
                out.append(text)
        return "\n\n".join(out), len(pages)
    except OcrError:
        raise
    except Exception as e:
        raise OcrError(f"PDF 识别失败：{os.path.basename(path)}（{e}）")
    finally:
        doc.close()


def ocr_any(path: str, page_spec: str = "", progress=None) -> tuple[str, int]:
    """按扩展名分发：图片 / PDF"""
    ext = os.path.splitext(path)[1].lower()
    if ext == ".pdf":
        return ocr_pdf(path, page_spec, progress=progress)
    return ocr_image(path)


# ---------------------------------------------------------------- PDF 可搜索化

def make_searchable_pdf(src: str, dst: str, dpi: int = 200,
                        progress=None) -> int:
    """给扫描版 PDF 添加不可见文字层（OCR），使其可搜索/可复制。
    原始页面图像保留不变，仅在底层叠加透明文字。返回处理页数。"""
    try:
        import pymupdf as fitz
    except ImportError:
        import fitz
    import numpy as np
    doc = fitz.open(src)
    try:
        total = len(doc)
        new_doc = fitz.open()
        for i in range(total):
            page = doc[i]
            pix = page.get_pixmap(matrix=fitz.Matrix(dpi / 72, dpi / 72), alpha=False)
            img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
            engine = get_engine()
            result, _ = engine(np.asarray(img))
            # 创建新页（与原始页面同尺寸）
            new_page = new_doc.new_page(width=page.rect.width, height=page.rect.height)
            # 插入原始页面图像作为背景
            img_bytes = io.BytesIO()
            img.save(img_bytes, format="PNG")
            new_page.insert_image(new_page.rect, stream=img_bytes.getvalue())
            # 叠加不可见文字（render_mode=3 = 不可见但可选中/搜索）
            if result:
                scale_x = page.rect.width / pix.width
                scale_y = page.rect.height / pix.height
                for box, text, _conf in result:
                    xs = [pt[0] for pt in box]
                    ys = [pt[1] for pt in box]
                    # OCR 坐标基于 dpi 渲染图 → 转换到 PDF pt
                    x0 = min(xs) / dpi * 72
                    y0 = min(ys) / dpi * 72
                    x1 = max(xs) / dpi * 72
                    y1 = max(ys) / dpi * 72
                    r = fitz.Rect(x0, y0, x1, y1)
                    new_page.insert_textbox(r, text, fontsize=max(6, (y1 - y0) * 0.8),
                                            fontname="china-s", render_mode=3)
            if progress:
                try:
                    progress(i + 1, total)
                except Exception:
                    pass
        new_doc.save(dst, garbage=3, deflate=True)
        new_doc.close()
        return total
    finally:
        doc.close()
