# /// script
# requires-python = ">=3.10"
# dependencies = [
#   "PySide6-Essentials>=6.10,<7", "markdown-it-py>=4,<5", "mdit-py-plugins>=0.8,<0.9",
#   "nh3>=0.3.8,<0.4", "pygments>=2.19,<3", "ziamath>=0.13,<0.14", "mmdr>=0.4.2,<0.5",
# ]
# ///

from __future__ import annotations

import argparse
import math
import re
import sys
from base64 import b64decode, b64encode
from bisect import bisect_left, bisect_right
from collections import Counter
from dataclasses import dataclass
from difflib import SequenceMatcher
from functools import cache, lru_cache
from html import escape
from pathlib import Path
from uuid import uuid4

from PySide6.QtCore import (
    QByteArray, QEvent, QMarginsF, QMimeDatabase, QObject, QSaveFile, QSignalBlocker, QSizeF,
    Qt, QTimer, QUrl, Signal,
)
from PySide6.QtGui import (
    QAction, QActionGroup, QColor, QDesktopServices, QFont, QFontDatabase, QFontMetrics, QImage, QImageReader,
    QKeySequence, QPageLayout, QPageSize, QPdfWriter, QPixmap, QShortcut, QSyntaxHighlighter, QTextCharFormat,
    QTextCursor, QTextDocument, QTextOption,
)
from PySide6.QtWidgets import (
    QApplication, QFileDialog, QFrame, QHBoxLayout, QLabel, QLineEdit, QListWidget,
    QListWidgetItem, QMainWindow, QMessageBox, QPlainTextEdit, QPushButton, QScrollArea, QSplitter, QStackedWidget,
    QTextBrowser, QToolButton, QVBoxLayout, QWidget,
)

if __package__:
    from . import markup
    from .recovery import RecoveryDraft, Snapshot, atomic_output, file_stamp, recovery_root, write_bytes
else:
    import markup
    from recovery import RecoveryDraft, Snapshot, atomic_output, file_stamp, recovery_root, write_bytes


FILE_FILTER = "Markdown (*.md *.markdown *.mdown *.mkd);;纯文本 (*.txt);;所有文件 (*)"
HEADING = re.compile(r"^ {0,3}#{1,6}(?:[ \t]+|$)")
FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
LIST_PREFIX = re.compile(r"^([ \t]*)([-+*]|\d{1,9}[.)])[ \t]+(\[[ xX]\][ \t]+)?")
TASK_PREFIX = re.compile(r"^\[([ xX])\][ \t]+")
WORD = re.compile(r"[\u3400-\u9fff]|[^\W\u3400-\u9fff]+(?:['’-][^\W\u3400-\u9fff]+)*")
IMAGE_EXTENSIONS = {".avif", ".bmp", ".gif", ".ico", ".jpeg", ".jpg", ".png", ".svg", ".tif", ".tiff", ".webp"}
ATTACHMENT_PATH = re.compile(r"assets/quickmark-[0-9a-f]{32}\.png")

WINDOW_STYLE = """
QMainWindow, QWidget#workspace { background: #f6f6f2; color: #222d28; }
QMenuBar { background: #f6f6f2; color: #34463d; padding: 3px 12px; }
QMenuBar::item { padding: 5px 10px; }
QMenuBar::item:selected, QMenu::item:selected { background: #e4ece6; color: #214c3a; }
QMenu { background: #ffffff; color: #34463d; border: 1px solid #dce1da; padding: 4px; }
QMenu::item { padding: 6px 28px 6px 18px; }
QFrame#toolbar, QFrame#section { border-bottom: 1px solid #e1e5df; }
QFrame#toolbar { background: #fdfdfa; }
QFrame#findBar { background: #f3f5f0; border-bottom: 1px solid #e1e5df; }
QLineEdit#findText { background: #ffffff; color: #25302a; border: 1px solid #a7bfb0; border-radius: 5px; padding: 5px 8px; }
QLabel#brand { color: #214c3a; font-family: 'Segoe UI'; font-size: 19px; font-weight: 700; }
QLabel#sectionLabel { color: #586962; font-size: 12px; font-weight: 600; }
QLabel#emptyOutline { color: #687970; padding: 12px 18px; }
QToolButton { color: #52635b; border: 1px solid transparent; border-radius: 6px; padding: 6px 12px; }
QToolButton:hover, QToolButton:focus { background: #edf1ec; }
QToolButton:checked { color: #194333; background: #e1ece4; border-color: #d4e4d8; }
QWidget#outline { background: #f3f5f0; }
QWidget#sourcePanel, QPlainTextEdit { background: #fbfcf9; color: #25302a; }
QPlainTextEdit { placeholder-text-color: #687970; }
QWidget#paper, QScrollArea#inlineEditor { background: #ffffff; border: 0; }
QPlainTextEdit#activeBlock { background: #f0f5f0; border-left: 2px solid #9cbbab; border-radius: 3px; }
QWidget#previewPanel, QTextBrowser { background: #ffffff; color: #25302a; }
QPlainTextEdit, QTextBrowser, QListWidget { border: 0; selection-background-color: #cde2d5; selection-color: #152b21; }
QListWidget { background: transparent; color: #34463d; padding: 5px 8px; outline: 0; }
QListWidget::item { padding: 6px 7px; border-radius: 5px; }
QListWidget::item:hover { background: #e9eee7; }
QListWidget::item:selected { color: #214c3a; background: #dceade; }
QSplitter::handle { background: #e1e5df; }
QSplitter::handle:hover { background: #a7bfb0; }
QStatusBar { background: #f6f6f2; color: #586962; border-top: 1px solid #e1e5df; }
QStatusBar QLabel { color: #586962; }
QStatusBar::item { border: 0; }
"""

PREVIEW_STYLE = """
body { color: #25302a; font-size: 12pt; }
h1, h2, h3, h4, h5, h6 { color: #214637; margin-top: 20px; margin-bottom: 8px; }
h1 { font-size: 26pt; } h2 { font-size: 19pt; } h3 { font-size: 15pt; }
p { margin-top: 6px; margin-bottom: 12px; }
a { color: #1c7052; }
code { color: #2c624c; background-color: #edf3ee; font-family: 'Cascadia Mono', Consolas, Menlo, monospace; }
pre { background-color: #edf3ee; margin: 12px 0; }
blockquote { color: #547063; margin-left: 22px; }
table { border-collapse: collapse; margin: 10px 0; }
th, td { border: 1px solid #dce5dd; padding: 6px 10px; }
th { color: #214637; background-color: #edf3ee; }
.math-block { text-align: center; }
.quickmark-toc p { color: #214637; }
"""

HTML_EXPORT_STYLE = PREVIEW_STYLE + """
body { font-family: system-ui, 'Microsoft YaHei UI', sans-serif; line-height: 1.55;
       max-width: 52rem; margin: 2rem auto; padding: 0 1.5rem; overflow-wrap: anywhere; }
img { max-width: 100%; height: auto; }
pre { white-space: pre-wrap; padding: 0.75rem 1rem; }
blockquote { border-left: 3px solid #dce5dd; margin-left: 0; padding-left: 1rem; }
@media print { body { max-width: none; margin: 0; padding: 0; } }
"""


@dataclass(frozen=True)
class MarkdownBlock:
    first_line: int
    last_line: int
    html: str = ""
    toc: bool = False


@dataclass(frozen=True)
class RenderedMarkdown:
    blocks: list[MarkdownBlock]
    headings: list[tuple[int, int, str, str]]

    @property
    def html(self):
        return "".join(block.html for block in self.blocks)


def image_url(text):
    text = text.strip()
    if not text.lower().startswith(("http://", "https://")) or "\n" in text or "\r" in text:
        return None
    url = QUrl(text)
    if url.isValid() and url.host() and Path(url.path()).suffix.lower() in IMAGE_EXTENSIONS:
        return url
    return None


def image_markdown(url):
    return f"![图片](<{url}>)"


def prepare_inline_tokens(state):
    tokens = state.tokens
    for index, token in enumerate(tokens):
        if token.type != "inline" or index == 0 or tokens[index - 1].type != "paragraph_open":
            continue
        task = TASK_PREFIX.match(token.content) if index >= 2 and tokens[index - 2].type == "list_item_open" else None
        if task:
            token.content = ("☑ " if task[1].strip() else "☐ ") + token.content[task.end():]
        elif url := image_url(token.content):
            token.content = image_markdown(bytes(url.toEncoded()).decode("ascii"))


@cache
def markdown_parser():
    parser = markup.create_parser()
    parser.core.ruler.before("inline", "quickmark_inline_content", prepare_inline_tokens)
    return parser


@lru_cache(maxsize=1024)
def clean_preview_fragment(html):
    return markup.preview_cleaner().clean(html)


def clean_preview_html(html):
    return clean_preview_fragment(html) if len(html) <= 16384 else markup.preview_cleaner().clean(html)


def render_markdown(source: str, prepare_image=None, image_bounds=None, clean_html=clean_preview_html) -> RenderedMarkdown:
    if not source:
        return RenderedMarkdown([MarkdownBlock(0, 0)], [])
    parser = markdown_parser()
    env = {"image_bounds": image_bounds}
    tokens = parser.parse(source, env)
    groups = []
    headings = []
    used_anchors: set[str] = set()
    for index, token in enumerate(tokens):
        if token.level == 0 and token.map is not None:
            groups.append((index, token))
        if prepare_image and token.children:
            for child in token.children:
                if child.type == "image":
                    prepare_image(child)
        if token.type == "heading_open":
            children = tokens[index + 1].children or []
            title = "".join(
                part.content for part in children if part.type in {"text", "code_inline", "image", "math_inline"}
            ).strip()
            slug = re.sub(r"[^\w-]+", "-", title.casefold()).strip("-") or "heading"
            anchor, suffix = slug, 1
            while anchor in used_anchors:
                anchor = f"{slug}-{suffix}"
                suffix += 1
            used_anchors.add(anchor)
            token.attrSet("id", anchor)
            headings.append((int(token.tag[1]), token.map[0], title or "（空标题）", anchor))
    env["headings"] = headings
    lines = source.split("\n")
    blocks = []
    next_line = 0
    for group_index, (start, token) in enumerate(groups):
        first, end = token.map
        if token.type in {"bullet_list_open", "ordered_list_open", "blockquote_open"}:
            while end > first + 1 and not lines[end - 1].strip():
                end -= 1
        if token.type == "fence" and end == len(lines) - 1 and not lines[-1]:
            marker = token.markup
            closing = lines[end - 1].strip()
            if end == first + 1 or not (closing.startswith(marker) and not closing.strip(marker[0])):
                end += 1
        blocks.extend(MarkdownBlock(line, line) for line in range(next_line, first))
        stop = groups[group_index + 1][0] if group_index + 1 < len(groups) else len(tokens)
        html = clean_html(parser.renderer.render(tokens[start:stop], parser.options, env))
        blocks.append(MarkdownBlock(first, end - 1, html, token.type == "quickmark_toc"))
        next_line = end
    blocks.extend(MarkdownBlock(line, line) for line in range(next_line, len(lines)))
    return RenderedMarkdown(blocks, headings)


def render_export(source, base_url, image_bounds=None, remote_asset=None):
    mime_database = QMimeDatabase()

    @cache
    def read_image(src):
        url = base_url.resolved(QUrl(src))
        if url.isLocalFile() and not url.authority():
            path = Path(url.toLocalFile())
            try:
                data = path.read_bytes()
            except OSError:
                return None
            size = QImageReader(str(path)).size() if image_bounds is not None else None
        else:
            asset = remote_asset(url) if remote_asset else None
            if asset is None:
                return None
            data, image = asset
            size = image.size() if image_bounds is not None else None
        mime = mime_database.mimeTypeForData(data).name()
        if not mime.startswith("image/"):
            return None
        return f"data:{mime};base64,{b64encode(data).decode('ascii')}", size

    def prepare_image(token):
        asset = read_image(token.attrGet("src"))
        if asset is None:
            return
        url, size = asset
        token.attrSet("src", url)
        if size is not None and size.width() > 0 and size.height() > 0:
            scale = min(1, image_bounds.width() / size.width(), image_bounds.height() / size.height())
            if scale < 1:
                token.attrSet("width", max(1, math.floor(size.width() * scale)))
                token.attrSet("height", max(1, math.floor(size.height() * scale)))

    def export_attribute(tag, attr, value):
        value = markup.filter_attribute(tag, attr, value)
        if tag == "img" and attr == "src" and value and not markup.IMAGE_DATA.match(value):
            asset = read_image(value)
            if asset is not None:
                return asset[0]
        return value

    clean_html = markup.html_cleaner(export_attribute).clean
    return render_markdown(source, prepare_image, image_bounds, clean_html).html


def export_html(file, source, base_url, title, remote_asset=None):
    content = render_export(source, base_url, remote_asset=remote_asset)
    page = f"""<!doctype html>
<html>
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)}</title>
<style>{HTML_EXPORT_STYLE}</style>
</head>
<body>
<main>
{content}</main>
</body>
</html>
"""
    write_bytes(file, page.encode("utf-8"))


def export_pdf(file, source, base_url, title, remote_asset=None):
    writer = QPdfWriter(file)
    writer.setTitle(title)
    writer.setCreator("Quickmark")
    writer.setResolution(96)
    writer.setPageLayout(QPageLayout(
        QPageSize(QPageSize.PageSizeId.A4), QPageLayout.Orientation.Portrait,
        QMarginsF(18, 18, 18, 18), QPageLayout.Unit.Millimeter,
    ))
    page = QSizeF(writer.pageLayout().paintRectPixels(writer.resolution()).size())

    document = QTextDocument()
    document.setDefaultFont(QApplication.font())
    document.setDefaultStyleSheet(PREVIEW_STYLE + "pre { white-space: pre-wrap; }")
    document.setDocumentMargin(0)
    options = document.defaultTextOption()
    options.setWrapMode(QTextOption.WrapMode.WrapAtWordBoundaryOrAnywhere)
    document.setDefaultTextOption(options)
    document.setPageSize(page)
    image_bounds = QSizeF(page.width() - 16, page.height() - 32)
    document.setHtml(render_export(source, base_url, image_bounds, remote_asset))
    document.print_(writer)
    del writer
    if file.error() != QSaveFile.FileError.NoError or file.size() == 0:
        raise OSError(file.errorString() if file.size() else "无法生成 PDF 内容")


def text_length(text: str) -> int:
    return len(text.encode("utf-16-le")) // 2


def read_markdown(path):
    raw = path.read_bytes()
    encoding = "utf-8-sig" if raw.startswith(b"\xef\xbb\xbf") else "utf-8"
    source = raw.decode(encoding)
    endings = Counter(re.findall(r"\r\n|\r|\n", source))
    line_ending = endings.most_common(1)[0][0] if endings else "\n"
    return source.replace("\r\n", "\n").replace("\r", "\n"), encoding, line_ending


class MarkdownHighlight(QSyntaxHighlighter):
    def __init__(self, document: QTextDocument):
        super().__init__(document)
        self.heading_style = self.style("#24573f", bold=True)
        self.code_style = self.style("#23604e")
        self.marker_style = self.style("#63796a")
        self.inline = [
            (re.compile(r"`+[^`]+`+"), self.code_style),
            (re.compile(r"\*\*[^*]+\*\*|__[^_]+__"), self.style("#275740", bold=True)),
            (re.compile(r"!?\[[^\]]*\]\([^\n)]+\)"), self.style("#316b87")),
        ]

    @staticmethod
    def style(color, bold=False):
        style = QTextCharFormat()
        style.setForeground(QColor(color))
        if bold:
            style.setFontWeight(QFont.Weight.Bold)
        return style

    def highlightBlock(self, text):
        self.setCurrentBlockState(0)
        previous = self.previousBlockState()
        fence = FENCE.match(text)
        if previous > 0:
            if (not fence or (fence[1][0] == "~") != bool(previous % 2)
                    or len(fence[1]) < previous // 2 or fence[2].strip()):
                self.setCurrentBlockState(previous)
            self.setFormat(0, text_length(text), self.code_style)
            return
        if fence and (fence[1][0] == "~" or "`" not in fence[2]):
            self.setCurrentBlockState(len(fence[1]) * 2 + int(fence[1][0] == "~"))
            self.setFormat(0, text_length(text), self.code_style)
            return
        if HEADING.match(text):
            self.setFormat(0, text_length(text), self.heading_style)
        marker = re.match(r"^\s*(?:>\s*|[-+*]\s+|\d+[.)]\s+)", text)
        if marker:
            self.setFormat(0, text_length(marker[0]), self.marker_style)
        for pattern, style in self.inline:
            for match in pattern.finditer(text):
                self.setFormat(text_length(text[:match.start()]), text_length(match[0]), style)


class MarkdownEditor(QPlainTextEdit):
    images_pasted = Signal()
    composition_finished = Signal()
    empty_hint = "开始输入 Markdown…"

    def __init__(self):
        super().__init__()
        font = QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)
        if sys.platform == "win32":
            font.setFamily("Cascadia Mono")
        font.setPointSize(11)
        font.setStyleHint(QFont.StyleHint.Monospace)
        self.setFont(font)
        self.setTabStopDistance(QFontMetrics(font).horizontalAdvance(" ") * 4)
        self.document().setDocumentMargin(18)
        self.setPlaceholderText(self.empty_hint)
        self.highlight = MarkdownHighlight(self.document())
        self.paste_images = None
        self.composing = False

    def markdown_text(self):
        return self.document().toRawText().replace("\u2029", "\n")

    def canInsertFromMimeData(self, source):
        return bool(self.paste_images and (source.hasImage() or source.hasUrls())) or super().canInsertFromMimeData(source)

    def insertFromMimeData(self, source):
        markup = self.paste_images(source) if self.paste_images else None
        if markup is None:
            super().insertFromMimeData(source)
        elif markup:
            cursor = self.textCursor()
            if not cursor.hasSelection() and not cursor.block().text().strip() and cursor.block().userState() <= 0:
                markup += "\n\n"
            cursor.insertText(markup)
            self.setTextCursor(cursor)
            self.images_pasted.emit()

    def inputMethodEvent(self, event):
        previous = self.composing
        self.composing = bool(event.preeditString())
        self.setPlaceholderText("" if self.composing else self.empty_hint)
        super().inputMethodEvent(event)
        if previous and not self.composing:
            self.composition_finished.emit()

    def focusOutEvent(self, event):
        super().focusOutEvent(event)
        self.setPlaceholderText(self.empty_hint)
        if self.composing:
            self.composing = False
            self.composition_finished.emit()

    def keyPressEvent(self, event):
        cursor = self.textCursor()
        if (event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter)
                and event.modifiers() in (Qt.KeyboardModifier.NoModifier, Qt.KeyboardModifier.KeypadModifier)
                and not cursor.hasSelection() and cursor.atBlockEnd()):
            line = cursor.block().text()
            item = LIST_PREFIX.match(line)
            if item and cursor.block().userState() == 0:
                if not line[item.end():].strip():
                    cursor.movePosition(QTextCursor.MoveOperation.StartOfBlock, QTextCursor.MoveMode.KeepAnchor)
                    cursor.insertText(item[1])
                else:
                    marker = item[2]
                    if marker[0].isdigit():
                        marker = str(int(marker[:-1]) + 1).zfill(len(marker) - 1) + marker[-1]
                    cursor.insertText(f"\n{item[1]}{marker} " + ("[ ] " if item[3] else ""))
                self.setTextCursor(cursor)
                self.ensureCursorVisible()
                return
        super().keyPressEvent(event)


class RemoteImages(QObject):
    ready = Signal(QUrl, QImage)
    max_bytes = 24 * 1024 * 1024

    def __init__(self, parent):
        super().__init__(parent)
        self.network = None
        self.assets = {}
        self.pending = set()

    @staticmethod
    def key(url):
        return bytes(url.toEncoded())

    def cached(self, url):
        return self.assets.get(self.key(url))

    def fetch(self, url):
        from PySide6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest

        key = self.key(url)
        if key in self.assets or key in self.pending:
            return
        if self.network is None:
            self.network = QNetworkAccessManager(self)
        self.pending.add(key)
        request = QNetworkRequest(url)
        request.setTransferTimeout(15000)
        reply = self.network.get(request)
        data = bytearray()

        def receive():
            data.extend(bytes(reply.readAll()))
            if len(data) > self.max_bytes:
                reply.abort()

        def finish():
            self.pending.discard(key)
            data.extend(bytes(reply.readAll()))
            self.assets[key] = None
            if reply.error() == QNetworkReply.NetworkError.NoError and len(data) <= self.max_bytes:
                raw = bytes(data)
                image = QImage.fromData(raw)
                if not image.isNull():
                    self.assets[key] = (raw, image)
                    self.ready.emit(url, image)
            reply.deleteLater()

        reply.readyRead.connect(receive)
        reply.finished.connect(finish)


class MarkdownPreview(QTextBrowser):
    image_loaded = Signal()

    def __init__(self, remote_images):
        super().__init__()
        self.remote_images = remote_images
        self.requested_images = set()
        self.loaded_images = {}
        self.image_resize = QTimer(self, interval=0, singleShot=True)
        self.image_resize.timeout.connect(self.resize_images)
        self.remote_images.ready.connect(self.show_image)
        self.setOpenLinks(False)
        self.setOpenExternalLinks(False)
        self.document().setDefaultStyleSheet(PREVIEW_STYLE)
        self.document().setDocumentMargin(24)

    def setHtml(self, html):
        self.requested_images.clear()
        self.loaded_images.clear()
        super().setHtml(html)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.loaded_images and event.size().width() != event.oldSize().width():
            self.image_resize.start()

    def fit_image(self, image):
        margin = math.ceil(self.document().documentMargin())
        width = max(120, self.viewport().width() - margin * 2 - 12)
        if isinstance(image, (QImage, QPixmap)) and image.width() > width:
            return image.scaledToWidth(width, Qt.TransformationMode.SmoothTransformation)
        return image

    def remember_image(self, url, image):
        if isinstance(image, (QImage, QPixmap)) and not image.isNull():
            self.loaded_images[self.remote_images.key(url)] = (url, image)
        return self.fit_image(image)

    def resize_images(self):
        if self.loaded_images:
            document = self.document()
            for url, image in self.loaded_images.values():
                document.addResource(QTextDocument.ResourceType.ImageResource, url, self.fit_image(image))
            document.markContentsDirty(0, document.characterCount())
            self.image_loaded.emit()

    def load_local_image(self, url):
        resource = super().loadResource(QTextDocument.ResourceType.ImageResource, url)
        if isinstance(resource, QByteArray):
            image = QImage.fromData(resource)
            if not image.isNull():
                return image
        return resource

    def load_embedded_image(self, url):
        source = url.toString()
        prefix = markup.IMAGE_DATA.match(source)
        if prefix:
            try:
                return QImage.fromData(b64decode(source[prefix.end():], validate=True))
            except ValueError:
                return None
        return None

    def loadResource(self, resource_type, name):
        url = self.document().baseUrl().resolved(name)
        if resource_type == QTextDocument.ResourceType.ImageResource:
            if url.isLocalFile() and not url.authority():
                return self.remember_image(url, self.load_local_image(url))
            if url.scheme() == "data":
                return self.remember_image(url, self.load_embedded_image(url))
            if url.scheme() in {"https", "http"} and url.host():
                asset = self.remote_images.cached(url)
                if asset is not None:
                    return self.remember_image(url, asset[1])
                self.requested_images.add(self.remote_images.key(url))
                self.remote_images.fetch(url)
        return None

    def show_image(self, url, image):
        if self.remote_images.key(url) in self.requested_images:
            self.requested_images.discard(self.remote_images.key(url))
            document = self.document()
            document.addResource(QTextDocument.ResourceType.ImageResource, url, self.remember_image(url, image))
            document.markContentsDirty(0, document.characterCount())
            self.image_loaded.emit()

    def image_at(self, point):
        cursor = self.cursorForPosition(point)
        document = self.document()
        for position in (cursor.position(), cursor.position() - 1):
            if position < 0 or document.characterAt(position) != "\ufffc":
                continue
            cursor.setPosition(position + 1)
            image_format = cursor.charFormat()
            if not image_format.isImageFormat():
                continue
            name = QUrl(image_format.toImageFormat().name())
            url = document.baseUrl().resolved(name)
            remote = self.remote_images.cached(url)
            if remote:
                image = remote[1]
            elif url.isLocalFile() and not url.authority():
                image = self.load_local_image(url)
            elif url.scheme() == "data":
                image = self.load_embedded_image(url)
            else:
                return None
            return image.toImage() if isinstance(image, QPixmap) else image
        return None

    def contextMenuEvent(self, event):
        menu = self.createStandardContextMenu(event.pos())
        image = self.image_at(event.pos())
        if isinstance(image, QImage) and not image.isNull():
            copy = QAction("复制图片", menu)
            copy.triggered.connect(lambda: QApplication.clipboard().setImage(image))
            actions = menu.actions()
            menu.insertAction(actions[0] if actions else None, copy)
        menu.exec(event.globalPos())
        menu.deleteLater()


class InlinePreview(MarkdownPreview):
    block_clicked = Signal(int, str, int)
    marker = "\u2060"
    marker_name = "quickmark:source-block"

    def __init__(self, remote_images):
        super().__init__(remote_images)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.document().setDocumentMargin(0)
        self.blocks = []
        self.markers = []
        self.markup = None

    def set_blocks(self, blocks):
        self.blocks = blocks
        self.setVisible(bool(blocks))
        markup = "".join(
            f'<p style="margin:0; font-size:{1 if block.html else 8}pt">'
            f'<a name="{self.marker_name}">{self.marker}</a></p>{block.html}'
            for block in blocks
        )
        if markup == self.markup:
            return
        self.markup = markup
        self.setHtml(markup)
        self.markers = []
        block = self.document().begin()
        while block.isValid():
            if block.text() == self.marker and self.marker_name in block.begin().fragment().charFormat().anchorNames():
                self.markers.append(block.position())
            block = block.next()

    def resize_to_document(self):
        if self.blocks:
            document = self.document()
            width = max(1, self.viewport().width())
            if document.textWidth() != width:
                document.setTextWidth(width)
            height = math.ceil(document.size().height()) + 2
            if self.height() != height:
                self.setFixedHeight(height)

    def mousePressEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton or not self.blocks:
            super().mousePressEvent(event)
            return
        point = event.position().toPoint()
        link = self.anchorAt(point)
        cursor = self.cursorForPosition(point)
        index = max(0, bisect_right(self.markers, cursor.position()) - 1)
        if link and (self.blocks[index].toc or event.modifiers() & Qt.KeyboardModifier.ControlModifier):
            self.anchorClicked.emit(QUrl(link))
        elif self.markers:
            start = self.markers[index] + 2
            end = self.markers[index + 1] - 1 if index + 1 < len(self.markers) else self.document().characterCount() - 1
            rendered, offset = "", 0
            if start <= end:
                content = QTextCursor(self.document())
                content.setPosition(start)
                content.setPosition(min(end, max(start, cursor.position())), QTextCursor.MoveMode.KeepAnchor)
                offset = len(content.selectedText())
                content.setPosition(end, QTextCursor.MoveMode.KeepAnchor)
                rendered = content.selectedText().replace("\u2029", "\n")
            self.block_clicked.emit(self.blocks[index].first_line, rendered, offset)
        event.accept()


class InlineInput(MarkdownEditor):
    def __init__(self, owner):
        super().__init__()
        self.owner = owner
        self.setObjectName("activeBlock")
        self.document().setDocumentMargin(9)
        self.document().setUndoRedoEnabled(False)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

    def resize_to_document(self):
        height = 0.0
        block = self.document().begin()
        while block.isValid():
            height += self.blockBoundingRect(block).height()
            block = block.next()
        self.setFixedHeight(math.ceil(height + self.document().documentMargin() * 2 + 2))

    @staticmethod
    def is_redo(event):
        return event.matches(QKeySequence.StandardKey.Redo) or (
            event.key() == Qt.Key.Key_Z
            and event.modifiers() == (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier)
        )

    def event(self, event):
        if (event.type() == QEvent.Type.ShortcutOverride
                and (event.matches(QKeySequence.StandardKey.Undo) or self.is_redo(event))):
            event.accept()
            return True
        return super().event(event)

    def keyPressEvent(self, event):
        if event.matches(QKeySequence.StandardKey.Undo):
            self.owner.source.undo()
            self.owner.reveal_requested.emit()
        elif self.is_redo(event):
            self.owner.source.redo()
            self.owner.reveal_requested.emit()
        elif event.matches(QKeySequence.StandardKey.SelectAll):
            self.owner.source.selectAll()
            self.owner.reveal_requested.emit()
        elif event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and self.owner.insert_paragraph(event):
            event.accept()
        elif not self.owner.handle_boundary(event):
            super().keyPressEvent(event)


class InlineEditor(QScrollArea):
    reveal_requested = Signal()

    def __init__(self, source, remote_images):
        super().__init__(objectName="inlineEditor")
        self.source = source
        self.blocks = []
        self.start = 0
        self.active_text = ""
        self.spans_multiple = False
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll_to_cursor = QTimer(self, interval=0, singleShot=True)
        self.scroll_to_cursor.timeout.connect(self.keep_cursor_visible)

        paper = QWidget(objectName="paper")
        paper_layout = QVBoxLayout(paper)
        paper_layout.setContentsMargins(22, 20, 22, 36)
        self.column = QWidget()
        paper_layout.addWidget(self.column, 0, Qt.AlignmentFlag.AlignHCenter)
        paper_layout.addStretch()
        self.setWidget(paper)
        layout = QVBoxLayout(self.column)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self.before = InlinePreview(remote_images)
        self.raw = InlineInput(self)
        self.after = InlinePreview(remote_images)
        for preview in (self.before, self.after):
            preview.block_clicked.connect(self.activate_block)
            preview.image_loaded.connect(self.resize_content)
        layout.addWidget(self.before)
        layout.addWidget(self.raw)
        layout.addWidget(self.after)

        self.raw.textChanged.connect(self.apply_edit)
        self.raw.cursorPositionChanged.connect(self.sync_cursor)
        self.raw.selectionChanged.connect(self.sync_cursor)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.column.setFixedWidth(max(1, min(860, self.viewport().width() - 44)))
        self.resize_content()

    def resize_content(self):
        self.column.layout().activate()
        self.before.resize_to_document()
        self.raw.resize_to_document()
        self.after.resize_to_document()
        self.column.layout().activate()

    def set_base_url(self, base):
        for preview in (self.before, self.after):
            preview.document().setBaseUrl(base)
            preview.markup = None

    def show_blocks(self, blocks):
        self.blocks = blocks
        source = self.source.textCursor()
        document = self.source.document()
        starts = [block.first_line for block in blocks]
        first_line = document.findBlock(source.selectionStart()).blockNumber()
        last_line = document.findBlock(source.selectionEnd()).blockNumber()
        first = bisect_right(starts, first_line) - 1
        last = bisect_right(starts, last_line) - 1
        first_block = document.findBlockByNumber(blocks[first].first_line)
        last_block = document.findBlockByNumber(blocks[last].last_line)
        self.start = first_block.position()
        self.spans_multiple = first != last
        content = QTextCursor(first_block)
        content.setPosition(last_block.position() + last_block.length() - 1, QTextCursor.MoveMode.KeepAnchor)
        self.active_text = content.selectedText().replace("\u2029", "\n")
        self.before.set_blocks(blocks[:first])
        self.after.set_blocks(blocks[last + 1:])
        with QSignalBlocker(self.raw):
            if self.active_text != self.raw.markdown_text():
                self.raw.setPlainText(self.active_text)
            cursor = self.raw.textCursor()
            if (cursor.anchor(), cursor.position()) != (source.anchor() - self.start, source.position() - self.start):
                cursor.setPosition(source.anchor() - self.start)
                cursor.setPosition(source.position() - self.start, QTextCursor.MoveMode.KeepAnchor)
                self.raw.setTextCursor(cursor)
        self.resize_content()
        if self.raw.hasFocus():
            self.scroll_to_cursor.start()

    def keep_cursor_visible(self):
        if self.raw.hasFocus():
            self.reveal_cursor()

    def reveal_cursor(self):
        point = self.raw.viewport().mapTo(self.widget(), self.raw.cursorRect().center())
        self.ensureVisible(point.x(), point.y(), 0, 25)

    def apply_edit(self):
        old, new = self.active_text, self.raw.markdown_text()
        if old == new:
            return
        first = 0
        while first < min(len(old), len(new)) and old[first] == new[first]:
            first += 1
        old_stop, new_stop = len(old), len(new)
        while old_stop > first and new_stop > first and old[old_stop - 1] == new[new_stop - 1]:
            old_stop -= 1
            new_stop -= 1
        cursor = self.source.textCursor()
        cursor.setPosition(self.start + text_length(old[:first]))
        cursor.setPosition(self.start + text_length(old[:old_stop]), QTextCursor.MoveMode.KeepAnchor)
        cursor.insertText(new[first:new_stop])
        self.active_text = new
        self.sync_cursor()
        self.raw.resize_to_document()

    def sync_cursor(self):
        local = self.raw.textCursor()
        cursor = self.source.textCursor()
        limit = self.source.document().characterCount() - 1
        cursor.setPosition(min(self.start + local.anchor(), limit))
        cursor.setPosition(min(self.start + local.position(), limit), QTextCursor.MoveMode.KeepAnchor)
        self.source.setTextCursor(cursor)
        if self.spans_multiple and not local.hasSelection():
            QTimer.singleShot(0, self.reveal_requested.emit)
        self.keep_cursor_visible()

    def activate_block(self, line, rendered, offset):
        QApplication.inputMethod().commit()
        document = self.source.document()
        target = next((block for block in self.blocks if block.first_line == line), None)
        if target is None:
            return
        cursor = QTextCursor(document.findBlockByNumber(line))
        end = document.findBlockByNumber(target.last_line)
        cursor.setPosition(end.position() + end.length() - 1, QTextCursor.MoveMode.KeepAnchor)
        raw = cursor.selectedText().replace("\u2029", "\n")
        # Carry the clicked text position across Markdown punctuation where possible.
        position = 0
        for match in SequenceMatcher(None, rendered, raw).get_matching_blocks():
            if offset <= match.a + match.size:
                position = match.b + max(0, offset - match.a)
                break
        cursor.setPosition(cursor.selectionStart() + text_length(raw[:position]))
        self.source.setTextCursor(cursor)
        self.reveal_requested.emit()
        self.raw.setFocus()
        self.scroll_to_cursor.start()

    def insert_paragraph(self, event):
        modifiers = event.modifiers() & ~Qt.KeyboardModifier.KeypadModifier
        tokens = markdown_parser().parse(self.active_text)
        if self.spans_multiple or not tokens or tokens[0].type not in {"paragraph_open", "heading_open"}:
            return False
        cursor = self.raw.textCursor()
        if modifiers == Qt.KeyboardModifier.NoModifier:
            cursor.insertText("\n\n")
        elif modifiers == Qt.KeyboardModifier.ShiftModifier:
            cursor.insertText("  \n")
        else:
            return False
        self.raw.setTextCursor(cursor)
        self.reveal_requested.emit()
        return True

    def handle_boundary(self, event):
        shift = Qt.KeyboardModifier.ShiftModifier
        ctrl = Qt.KeyboardModifier.ControlModifier
        key, modifiers = event.key(), event.modifiers()
        cursor = self.source.textCursor()
        mode = QTextCursor.MoveMode.KeepAnchor if modifiers & shift else QTextCursor.MoveMode.MoveAnchor
        if modifiers in {ctrl, ctrl | shift} and (
            key in {Qt.Key.Key_Home, Qt.Key.Key_End}
            or (sys.platform == "darwin" and key in {Qt.Key.Key_Up, Qt.Key.Key_Down})
        ):
            start = key in {Qt.Key.Key_Home, Qt.Key.Key_Up}
            operation = QTextCursor.MoveOperation.Start if start else QTextCursor.MoveOperation.End
            cursor.movePosition(operation, mode)
            self.source.setTextCursor(cursor)
            self.reveal_requested.emit()
            return True
        if modifiers not in {Qt.KeyboardModifier.NoModifier, shift}:
            return False
        local = self.raw.textCursor()
        if local.hasSelection() and modifiers != shift:
            return False
        if key == Qt.Key.Key_Backspace and local.atStart() and not local.hasSelection():
            cursor.deletePreviousChar()
        elif key == Qt.Key.Key_Delete and local.atEnd() and not local.hasSelection():
            cursor.deleteChar()
        else:
            operation = {
                Qt.Key.Key_Up: QTextCursor.MoveOperation.Up,
                Qt.Key.Key_Down: QTextCursor.MoveOperation.Down,
                Qt.Key.Key_Left: QTextCursor.MoveOperation.Left,
                Qt.Key.Key_Right: QTextCursor.MoveOperation.Right,
            }.get(key)
            if operation is None or local.movePosition(operation):
                return False
            if key in (Qt.Key.Key_Up, Qt.Key.Key_Down):
                block = cursor.block().previous() if key == Qt.Key.Key_Up else cursor.block().next()
                if not block.isValid():
                    return False
                column = len(self.raw.textCursor().block().text()[:cursor.positionInBlock()])
                cursor.setPosition(block.position() + text_length(block.text()[:column]), mode)
            elif not cursor.movePosition(operation, mode):
                return False
        self.source.setTextCursor(cursor)
        self.reveal_requested.emit()
        return True


class Quickmark(QMainWindow):
    def __init__(self, draft_root=None):
        super().__init__()
        self.path: Path | None = None
        self.draft_root = draft_root if draft_root is not None else recovery_root()
        self.draft = RecoveryDraft(self.draft_root)
        self.detached_base = None
        self.saved_stamp = None
        self.attachments = set()
        self.line_ending = "\n"
        self.encoding = "utf-8"
        self.mode = "inline"
        self.rendered_source = None
        self.outline_headings = None
        self.preview_dirty = True
        self.find_cache = (None, None, [])
        self.resize(1190, 770)
        self.setMinimumSize(680, 460)

        self.editor = MarkdownEditor()
        self.remote_images = RemoteImages(self)
        self.preview = MarkdownPreview(self.remote_images)
        self.preview.anchorClicked.connect(self.open_link)
        self.inline = InlineEditor(self.editor, self.remote_images)
        self.editor.paste_images = self.paste_images
        self.inline.raw.paste_images = self.paste_images
        self.inline.reveal_requested.connect(self.refresh)
        for preview in (self.inline.before, self.inline.after):
            preview.anchorClicked.connect(self.open_link)
        self.outline = QListWidget()
        self.outline.setTextElideMode(Qt.TextElideMode.ElideRight)
        self.outline.itemActivated.connect(self.jump_to_heading)
        self.outline.itemClicked.connect(self.jump_to_heading)
        self.empty_outline = QLabel("暂无标题")
        self.empty_outline.setObjectName("emptyOutline")

        self.refresh_timer = QTimer(self, interval=125, singleShot=True)
        self.refresh_timer.timeout.connect(self.refresh)
        self.recovery_timer = QTimer(self, interval=500, singleShot=True)
        self.recovery_timer.timeout.connect(self.flush_recovery)
        self.editor.textChanged.connect(self.queue_recovery)
        self.editor.textChanged.connect(self.queue_refresh)
        for editor in (self.editor, self.inline.raw):
            editor.images_pasted.connect(self.flush_recovery)
        self.inline.raw.composition_finished.connect(self.queue_refresh)
        QApplication.instance().applicationStateChanged.connect(self.checkpoint_when_inactive)
        self.editor.cursorPositionChanged.connect(self.update_position)
        self.editor.document().modificationChanged.connect(self.update_title)

        self.build_actions()
        self.build_workspace()
        self.replace_document("")

    def action(self, menu, title, callback, shortcut=None, checkable=False):
        action = QAction(title, self, checkable=checkable)
        if shortcut:
            action.setShortcut(QKeySequence(shortcut))
        action.triggered.connect(callback)
        menu.addAction(action)
        return action

    def build_actions(self):
        file = self.menuBar().addMenu("文件(&F)")
        self.action(file, "新建", self.new_file, "Ctrl+N")
        self.action(file, "打开…", self.choose_file, "Ctrl+O")
        self.action(file, "保存", self.save, "Ctrl+S")
        self.action(file, "另存为…", self.save_as, "Ctrl+Shift+S")
        self.action(file, "恢复草稿…", self.offer_recovery)
        export = file.addMenu("导出为")
        self.action(export, "PDF…", lambda: self.choose_export("pdf"))
        self.action(export, "HTML…", lambda: self.choose_export("html"))
        file.addSeparator()
        if sys.platform == "darwin":
            self.action(file, "关闭窗口", self.close, QKeySequence.StandardKey.Close)
        quit_action = self.action(file, "退出", self.close, "Ctrl+Q")
        quit_action.setMenuRole(QAction.MenuRole.QuitRole)

        edit = self.menuBar().addMenu("编辑(&E)")
        self.action(edit, "撤销", lambda: self.history_step(self.editor.undo), "Ctrl+Z")
        redo = self.action(edit, "重做", lambda: self.history_step(self.editor.redo), "Ctrl+Y")
        redo.setShortcuts([QKeySequence("Ctrl+Y"), QKeySequence("Ctrl+Shift+Z")])
        self.action(edit, "查找…", self.show_find, QKeySequence.StandardKey.Find)

        format_menu = self.menuBar().addMenu("格式(&M)")
        self.action(format_menu, "粗体", lambda: self.wrap("**", "**"), "Ctrl+B")
        self.action(format_menu, "斜体", lambda: self.wrap("*", "*"), "Ctrl+I")
        self.action(format_menu, "链接", lambda: self.wrap("[", "](https://)", link=True), "Ctrl+K")
        code_shortcut = "Ctrl+Shift+C" if sys.platform == "darwin" else "Ctrl+`"
        self.action(format_menu, "行内代码", lambda: self.wrap("`", "`"), code_shortcut)
        self.action(format_menu, "代码块", lambda: self.insert_code_block(), "Ctrl+Shift+K")
        format_menu.addSeparator()
        for level in range(1, 7):
            self.action(format_menu, f"{level} 级标题", lambda checked=False, n=level: self.set_heading(n), f"Ctrl+{level}")

        insert = self.menuBar().addMenu("插入(&I)")
        self.action(insert, "目录", self.insert_toc)
        self.action(insert, "行内公式", lambda: self.wrap("$", "$"))
        self.action(insert, "公式块", self.insert_math_block, "Ctrl+Shift+M")
        self.action(insert, "Mermaid 流程图", lambda: self.insert_code_block("mermaid", "flowchart TD\n  A[开始] --> B[结束]"))

        view = self.menuBar().addMenu("视图(&V)")
        self.view_group = QActionGroup(self)
        self.view_actions = {}
        views = (("inline", "即时编辑", 4), ("edit", "源码", 1), ("split", "分栏", 2), ("read", "阅读", 3))
        for mode, label, index in views:
            action = self.action(view, label, lambda checked=False, value=mode: self.set_mode(value),
                                 f"Ctrl+Alt+{index}", checkable=True)
            self.view_group.addAction(action)
            self.view_actions[mode] = action
        view.addSeparator()
        self.outline_action = self.action(view, "文档大纲", self.toggle_outline, "Ctrl+Shift+O", checkable=True)
        self.outline_action.setChecked(True)

    def build_workspace(self):
        workspace = QWidget(objectName="workspace")
        layout = QVBoxLayout(workspace)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self.setCentralWidget(workspace)

        toolbar = QFrame(objectName="toolbar")
        controls = QHBoxLayout(toolbar)
        controls.setContentsMargins(18, 9, 16, 9)
        controls.setSpacing(5)
        controls.addWidget(QLabel("Quickmark", objectName="brand"))
        controls.addStretch()
        for action in self.view_actions.values():
            button = QToolButton()
            button.setDefaultAction(action)
            controls.addWidget(button)
        layout.addWidget(toolbar)
        layout.addWidget(self.build_find_bar())

        self.outline_panel = self.panel("outline", "文档大纲", self.outline, self.empty_outline)
        self.outline_panel.setMinimumWidth(145)
        self.outline_panel.setMaximumWidth(360)
        self.source_panel = self.panel("sourcePanel", "Markdown", self.editor)
        self.preview_panel = self.panel("previewPanel", "预览", self.preview)
        self.panes = QSplitter(Qt.Orientation.Horizontal)
        self.panes.setChildrenCollapsible(False)
        self.panes.setHandleWidth(2)
        self.panes.addWidget(self.source_panel)
        self.panes.addWidget(self.preview_panel)
        self.panes.setSizes([480, 520])
        self.views = QStackedWidget()
        self.views.addWidget(self.inline)
        self.views.addWidget(self.panes)

        workspace_panes = QSplitter(Qt.Orientation.Horizontal)
        workspace_panes.setChildrenCollapsible(False)
        workspace_panes.setHandleWidth(2)
        workspace_panes.addWidget(self.outline_panel)
        workspace_panes.addWidget(self.views)
        workspace_panes.setStretchFactor(1, 1)
        workspace_panes.setSizes([207, 983])
        layout.addWidget(workspace_panes, 1)

        self.position = QLabel()
        self.count = QLabel()
        self.statusBar().addPermanentWidget(self.position)
        self.statusBar().addPermanentWidget(self.count)
        self.statusBar().addPermanentWidget(QLabel("UTF-8  "))
        self.set_mode(self.mode)

    def build_find_bar(self):
        self.find_bar = QFrame(objectName="findBar")
        controls = QHBoxLayout(self.find_bar)
        controls.setContentsMargins(16, 6, 16, 6)
        self.find_text = QLineEdit(objectName="findText")
        self.find_text.setPlaceholderText("在 Markdown 中查找")
        self.find_status = QLabel()
        controls.addWidget(self.find_text, 1)
        controls.addWidget(self.find_status)
        for label, callback in (("上一个", lambda: self.find(-1)), ("下一个", lambda: self.find()), ("关闭", self.close_find)):
            button = QPushButton(label)
            button.clicked.connect(callback)
            controls.addWidget(button)
        self.find_text.textChanged.connect(lambda: self.find(0))
        for key, callback in (("Return", self.find), ("Enter", self.find), ("Shift+Return", lambda: self.find(-1)),
                              ("Shift+Enter", lambda: self.find(-1)), ("Escape", self.close_find)):
            shortcut = QShortcut(QKeySequence(key), self.find_bar)
            shortcut.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
            shortcut.activated.connect(callback)
        self.find_bar.hide()
        return self.find_bar

    def show_find(self):
        QApplication.inputMethod().commit()
        self.find_bar.show()
        self.find_text.setFocus()
        selection = self.editor.textCursor().selectedText()
        if selection and "\u2029" not in selection:
            self.find_text.setText(selection)
        self.find_text.selectAll()

    def close_find(self):
        self.find_bar.hide()
        self.focus_document()

    def find(self, direction=1):
        query = self.find_text.text()
        if not query:
            self.find_status.clear()
            return
        document = self.editor.document()
        key = (query, document.revision())
        if key != self.find_cache[:2]:
            matches = []
            cursor = document.find(query, 0)
            while not cursor.isNull():
                matches.append((cursor.selectionStart(), cursor.selectionEnd()))
                cursor = document.find(query, cursor.selectionEnd())
            self.find_cache = (*key, matches)
        matches = self.find_cache[2]
        if not matches:
            self.find_status.setText("无匹配")
            return
        cursor = self.editor.textCursor()
        limit = cursor.selectionEnd() if direction > 0 else cursor.selectionStart()
        index = (bisect_left(matches, (limit,)) - (direction < 0)) % len(matches)
        start, end = matches[index]
        cursor.setPosition(start)
        cursor.setPosition(end, QTextCursor.MoveMode.KeepAnchor)
        self.editor.setTextCursor(cursor)
        self.find_status.setText(f"{index + 1} / {len(matches)}")
        if self.mode == "read":
            self.set_mode("inline")
            self.find_text.setFocus()
        if self.mode == "inline":
            self.refresh()
            QTimer.singleShot(0, self.inline.reveal_cursor)
        else:
            self.editor.centerCursor()

    @staticmethod
    def panel(name, heading, content, hint=None):
        panel = QWidget(objectName=name)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        header = QFrame(objectName="section")
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(17, 8, 12, 8)
        header_layout.addWidget(QLabel(heading, objectName="sectionLabel"))
        layout.addWidget(header)
        if hint is not None:
            layout.addWidget(hint)
        layout.addWidget(content, 1)
        return panel

    def set_mode(self, mode):
        if self.mode == "inline" and mode != "inline":
            QApplication.inputMethod().commit()
        self.mode = mode
        self.view_actions[mode].setChecked(True)
        self.views.setCurrentWidget(self.inline if mode == "inline" else self.panes)
        self.source_panel.setVisible(mode != "read")
        self.preview_panel.setVisible(mode != "edit")
        self.refresh()
        self.focus_document()

    def focus_document(self):
        widget = {"inline": self.inline.raw, "read": self.preview}.get(self.mode, self.editor)
        widget.setFocus()
        if self.mode == "inline":
            self.inline.scroll_to_cursor.start()

    def toggle_outline(self, visible):
        self.outline_panel.setVisible(visible)

    def queue_refresh(self):
        self.refresh_timer.start()

    def refresh(self):
        self.refresh_timer.stop()
        if self.mode == "inline" and self.inline.raw.composing:
            return
        source = self.editor.markdown_text()
        if source != self.rendered_source:
            self.rendered = render_markdown(source)
            self.rendered_source = source
            self.preview_dirty = True
            self.refresh_outline(source)
        if self.mode == "inline":
            self.inline.show_blocks(self.rendered.blocks)
        elif self.mode != "edit" and self.preview_dirty:
            scroll = self.preview.verticalScrollBar()
            previous_scroll = scroll.value()
            self.preview.setHtml(self.rendered.html)
            scroll.setValue(previous_scroll)
            self.preview_dirty = False

    def refresh_outline(self, source):
        self.count.setText(f"{sum(1 for _ in WORD.finditer(source)):,} 字词")
        if self.outline_headings == self.rendered.headings:
            return
        self.outline_headings = self.rendered.headings

        heading_scroll = self.outline.verticalScrollBar().value()
        with QSignalBlocker(self.outline):
            self.outline.clear()
            for level, line, title, anchor in self.rendered.headings:
                item = QListWidgetItem("\u2002" * (level - 1) + title)
                item.setData(Qt.ItemDataRole.UserRole, (line, anchor))
                item.setToolTip(title)
                self.outline.addItem(item)
        self.outline.verticalScrollBar().setValue(heading_scroll)
        self.empty_outline.setVisible(not self.rendered.headings)

    def jump_to_heading(self, item):
        line, anchor = item.data(Qt.ItemDataRole.UserRole)
        if self.refresh_timer.isActive():
            self.refresh_timer.stop()
            self.refresh()
            for index in range(self.outline.count()):
                current = self.outline.item(index)
                current_line, current_anchor = current.data(Qt.ItemDataRole.UserRole)
                if current_anchor == anchor:
                    line = current_line
                    self.outline.setCurrentItem(current)
                    break
            else:
                return
        block = self.editor.document().findBlockByNumber(line)
        if block.isValid():
            self.editor.setTextCursor(QTextCursor(block))
            if self.mode == "inline":
                self.focus_document()
                self.refresh()
            else:
                self.editor.centerCursor()
        self.preview.scrollToAnchor(anchor)

    def history_step(self, step):
        step()
        if self.mode == "inline":
            self.refresh()
            self.focus_document()

    def update_position(self):
        cursor = self.editor.textCursor()
        self.position.setText(f"行 {cursor.blockNumber() + 1}  ·  列 {cursor.positionInBlock() + 1}")

    def update_title(self, _modified=None):
        filename = self.path.name if self.path else "未命名"
        if sys.platform == "darwin":
            self.setWindowFilePath(str(self.path) if self.path else "")
        self.setWindowTitle(f"{filename}[*] — Quickmark")
        self.setWindowModified(self.editor.document().isModified())

    def amend(self, cursor, text, selection_start, selection_end):
        if self.mode == "read":
            self.set_mode("split")
        start = cursor.selectionStart()
        cursor.insertText(text)
        cursor.setPosition(start + text_length(text[:selection_start]))
        cursor.setPosition(start + text_length(text[:selection_end]), QTextCursor.MoveMode.KeepAnchor)
        self.editor.setTextCursor(cursor)
        if self.mode == "inline":
            self.refresh()
        self.focus_document()

    def wrap(self, prefix, suffix, link=False):
        cursor = self.editor.textCursor()
        selected = cursor.selectedText().replace("\u2029", "\n")
        text = prefix + selected + suffix
        if link and selected:
            self.amend(cursor, text, len(text) - len("https://)"), len(text) - 1)
        else:
            self.amend(cursor, text, len(prefix), len(prefix) + len(selected))

    def insert_standalone(self, cursor, block, start, end):
        line = self.editor.document().findBlock(cursor.selectionStart())
        prefix = "\n\n" if cursor.selectionStart() != line.position() else ""
        self.amend(cursor, prefix + block + "\n\n", len(prefix) + start, len(prefix) + end)

    def insert_toc(self):
        self.insert_standalone(self.editor.textCursor(), "[toc]", 7, 7)

    def insert_math_block(self):
        cursor = self.editor.textCursor()
        latex = cursor.selectedText().replace("\u2029", "\n").strip() or "E = mc^2"
        self.insert_standalone(cursor, f"$$\n{latex}\n$$", 3, 3 + len(latex))

    def insert_code_block(self, language="", example=""):
        cursor = self.editor.textCursor()
        selected = cursor.selectedText().replace("\u2029", "\n") or example
        document = self.editor.document()
        start_block = document.findBlock(cursor.selectionStart())
        end_block = document.findBlock(cursor.selectionEnd())
        fence = "`" * max(3, 1 + max((len(run) for run in re.findall(r"`+", selected)), default=0))
        prefix = ("\n" if cursor.selectionStart() != start_block.position() else "") + fence + language + "\n"
        ending = "" if selected.endswith("\n") else "\n"
        if cursor.selectionEnd() < end_block.position() + end_block.length() - 1:
            ending += fence + "\n"
        else:
            ending += fence
        self.amend(cursor, prefix + selected + ending, len(prefix), len(prefix) + len(selected))

    def set_heading(self, level):
        cursor = self.editor.textCursor()
        block = self.editor.document().findBlock(cursor.selectionStart())
        cursor = QTextCursor(block)
        cursor.movePosition(QTextCursor.MoveOperation.EndOfBlock, QTextCursor.MoveMode.KeepAnchor)
        line = block.text()
        heading = "#" * level + " " + HEADING.sub("", line, count=1)
        self.amend(cursor, heading, len(heading), len(heading))

    def replace_document(self, source, path=None, encoding="utf-8", line_ending="\n", *, draft=None, detached_base=None):
        self.reset_recovery(draft)
        self.path, self.encoding, self.line_ending = path, encoding, line_ending
        self.saved_stamp = file_stamp(path) if path else None
        self.detached_base = detached_base
        self.attachments.clear()
        with QSignalBlocker(self.editor):
            self.editor.setPlainText(source)
            self.editor.document().setModified(draft is not None)
        self.find_bar.hide()
        self.update_base_url()
        self.preview.clearHistory()
        self.preview.verticalScrollBar().setValue(0)
        self.inline.verticalScrollBar().setValue(0)
        self.statusBar().clearMessage()
        self.refresh()
        self.update_title()
        self.update_position()
        self.focus_document()

    def document_folder(self):
        return self.path.parent if self.path else self.detached_base or self.draft.folder

    def queue_recovery(self):
        if not self.recovery_timer.isActive():
            self.recovery_timer.start()

    def checkpoint_when_inactive(self, state):
        if state != Qt.ApplicationState.ApplicationActive and self.recovery_timer.isActive():
            self.flush_recovery()

    def flush_recovery(self):
        self.recovery_timer.stop()
        try:
            if self.editor.document().isModified():
                self.draft.store(Snapshot(
                    self.editor.markdown_text(), str(self.path) if self.path else None,
                    str(self.detached_base) if self.detached_base else None,
                    self.encoding, self.line_ending, self.saved_stamp,
                ))
            else:
                self.draft.clear_snapshot()
        except OSError as error:
            self.statusBar().showMessage(f"无法写入恢复草稿：{error}", 5000)

    def reset_recovery(self, draft=None):
        self.recovery_timer.stop()
        try:
            self.draft.discard()
        except OSError as error:
            self.statusBar().showMessage(f"无法清理恢复草稿：{error}", 5000)
        self.draft = draft if draft is not None else RecoveryDraft(self.draft_root)

    def offer_recovery(self, automatic=False):
        for draft, snapshot in RecoveryDraft.pending(self.draft_root):
            path = Path(snapshot.path) if snapshot.path else None
            base = Path(snapshot.base) if snapshot.base else None
            title = path.name if path else "未命名"
            message = f'找到了“{title}”的未保存草稿。'
            if path is not None and (snapshot.stamp is None or file_stamp(path) != snapshot.stamp):
                base = path.parent
                path = None
                message += "\n原文件已变化，恢复后请另存为。"
            prompt = QMessageBox(QMessageBox.Icon.Question, "恢复草稿", message, parent=self)
            restore = prompt.addButton("恢复", QMessageBox.ButtonRole.AcceptRole)
            discard = prompt.addButton("丢弃草稿", QMessageBox.ButtonRole.DestructiveRole)
            later = prompt.addButton("稍后", QMessageBox.ButtonRole.RejectRole)
            prompt.setDefaultButton(restore)
            prompt.setEscapeButton(later)
            prompt.exec()
            if prompt.clickedButton() == discard:
                try:
                    draft.discard()
                except OSError as error:
                    self.statusBar().showMessage(f"无法清理恢复草稿：{error}", 5000)
                continue
            if prompt.clickedButton() == restore and self.confirm_discard():
                self.replace_document(snapshot.text, path, snapshot.encoding, snapshot.line_ending,
                                      draft=draft, detached_base=base)
                self.statusBar().showMessage("已恢复草稿", 4000)
            else:
                draft.lock.unlock()
            return
        if not automatic:
            self.statusBar().showMessage("没有可恢复的草稿", 3000)

    def update_base_url(self):
        base = QUrl.fromLocalFile(str(self.document_folder()) + "/")
        self.preview.document().setBaseUrl(base)
        self.inline.set_base_url(base)
        self.rendered_source = None

    def paste_images(self, mime):
        images = []
        if mime.hasImage():
            image = mime.imageData()
            if isinstance(image, QPixmap):
                image = image.toImage()
            if isinstance(image, QImage) and not image.isNull():
                images.append(image)
        if not images and mime.hasUrls() and all(url.isLocalFile() and not url.authority() for url in mime.urls()):
            readers = [QImageReader(url.toLocalFile()) for url in mime.urls()]
            if readers and all(reader.canRead() for reader in readers):
                images = [reader.read() for reader in readers]
                if any(image.isNull() for image in images):
                    QMessageBox.warning(self, "无法粘贴图片", "剪贴板里的图片无法读取。")
                    return ""
        if not images:
            if url := image_url(mime.text()):
                return image_markdown(bytes(url.toEncoded()).decode("ascii"))
            return None

        markup = []
        folder = self.document_folder()
        try:
            if folder == self.draft.folder:
                self.draft.ensure_folder()
            (folder / "assets").mkdir(exist_ok=True)
            for image in images:
                relative = f"assets/quickmark-{uuid4().hex}.png"
                with atomic_output(folder / relative) as file:
                    if not image.save(file, "PNG"):
                        raise OSError("无法写入 PNG 图片。")
                self.attachments.add(relative)
                markup.append(image_markdown(relative))
        except OSError as error:
            QMessageBox.warning(self, "无法粘贴图片", str(error))
        return "\n\n".join(markup)

    def copy_attachments(self, source, destination):
        folder = self.document_folder()
        if folder.resolve() == destination.resolve():
            return
        attachments = set(self.attachments)
        for token in markdown_parser().parse(source):
            for child in token.children or ():
                if child.type == "image" and ATTACHMENT_PATH.fullmatch(child.attrGet("src")):
                    attachments.add(child.attrGet("src"))
        for relative in attachments:
            original, target = folder / relative, destination / relative
            if not original.is_file():
                continue
            data = original.read_bytes()
            if target.exists():
                if target.read_bytes() != data:
                    raise OSError(f"目标目录中已有同名图片：{target}")
                continue
            target.parent.mkdir(exist_ok=True)
            with atomic_output(target) as file:
                write_bytes(file, data)

    def new_file(self):
        if self.confirm_discard():
            self.replace_document("")

    def choose_file(self):
        directory = self.path.parent if self.path else Path.home()
        filename, _ = QFileDialog.getOpenFileName(self, "打开 Markdown", str(directory), FILE_FILTER)
        if filename:
            self.open_file(Path(filename))

    def open_file(self, path):
        if not self.confirm_discard():
            return
        try:
            source, encoding, line_ending = read_markdown(path)
        except (OSError, UnicodeError) as error:
            QMessageBox.warning(self, "无法打开文件", f"{path}\n\n{error}")
            return
        self.replace_document(source, path, encoding, line_ending)
        return True

    def save(self):
        return self.write_file(self.path) if self.path else self.save_as()

    def save_as(self):
        initial = self.path or Path.home() / "未命名.md"
        path = self.choose_destination("保存 Markdown", initial, FILE_FILTER, "md")
        return self.write_file(path) if path else False

    def choose_destination(self, title, initial, file_filter, extension):
        dialog = QFileDialog(self, title, str(initial), file_filter)
        dialog.setAcceptMode(QFileDialog.AcceptMode.AcceptSave)
        dialog.setDefaultSuffix(extension)
        return Path(dialog.selectedFiles()[0]) if dialog.exec() else None

    def choose_export(self, extension):
        QApplication.inputMethod().commit()
        initial = (self.path or Path.home() / "未命名.md").with_suffix(f".{extension}")
        if self.path and initial == self.path:
            initial = initial.with_stem(initial.stem + "-导出")
        file_filter = "PDF 文档 (*.pdf)" if extension == "pdf" else "HTML 网页 (*.html *.htm)"
        label = extension.upper()
        path = self.choose_destination(f"导出为 {label}", initial, file_filter, extension)
        if path is None:
            return False
        return self.export_file(path, extension)

    def export_file(self, path, extension):
        label = extension.upper()
        try:
            suffixes = {".pdf"} if extension == "pdf" else {".html", ".htm"}
            if path.suffix.lower() not in suffixes:
                raise OSError(f"请使用 {label} 文件扩展名。")
            if self.path and path.resolve() == self.path.resolve():
                raise OSError("请选择与当前文档不同的文件名。")
            title = (self.path or path).stem
            base_url = self.preview.document().baseUrl()
            export = export_pdf if extension == "pdf" else export_html
            with atomic_output(path) as file:
                export(file, self.editor.markdown_text(), base_url, title, self.remote_images.cached)
        except OSError as error:
            QMessageBox.warning(self, f"无法导出 {label}", f"{path}\n\n{error}")
            return False
        self.statusBar().showMessage(f"已导出 {label}", 2400)
        return True

    def write_file(self, path):
        source = self.editor.markdown_text()
        data = source.replace("\n", self.line_ending).encode(self.encoding)
        try:
            with atomic_output(path) as file:
                write_bytes(file, data)
                self.copy_attachments(source, path.parent)
        except OSError as error:
            QMessageBox.warning(self, "无法保存文件", f"{path}\n\n{error}")
            return False
        self.saved_stamp = file_stamp(path)
        self.reset_recovery()
        if self.path != path:
            self.path = path
            self.detached_base = None
            self.update_base_url()
            self.refresh()
        self.editor.document().setModified(False)
        self.update_title()
        self.statusBar().showMessage("已保存", 2400)
        return True

    def open_link(self, url):
        if url.scheme() in {"https", "http", "mailto"}:
            QDesktopServices.openUrl(url)
        elif (url.isRelative() or url.isLocalFile()) and not url.authority():
            base = self.preview.document().baseUrl()
            local_url = base.resolved(url)
            path = Path(local_url.toLocalFile()) if local_url.isLocalFile() else None
            if url.hasFragment():
                local_url.setFragment(None)
                if not url.path() or local_url == base or (path is not None and path == self.path):
                    self.follow_anchor(url.fragment())
                    return
            if self.path and path and path.suffix.lower() in {".md", ".markdown", ".mdown", ".mkd", ".txt"}:
                if self.open_file(path) and url.hasFragment():
                    self.follow_anchor(url.fragment())

    def follow_anchor(self, anchor):
        if self.mode == "inline":
            for index in range(self.outline.count()):
                item = self.outline.item(index)
                if item.data(Qt.ItemDataRole.UserRole)[1] == anchor:
                    self.outline.setCurrentItem(item)
                    self.jump_to_heading(item)
                    return
        else:
            self.preview.scrollToAnchor(anchor)

    def confirm_discard(self):
        QApplication.inputMethod().commit()
        if not self.editor.document().isModified():
            return True
        filename = self.path.name if self.path else "未命名"
        prompt = QMessageBox(QMessageBox.Icon.Question, "保存更改", f'要保存“{filename}”的更改吗？', parent=self)
        save = prompt.addButton("保存", QMessageBox.ButtonRole.AcceptRole)
        discard = prompt.addButton("不保存", QMessageBox.ButtonRole.DestructiveRole)
        cancel = prompt.addButton("取消", QMessageBox.ButtonRole.RejectRole)
        prompt.setDefaultButton(save)
        prompt.setEscapeButton(cancel)
        prompt.exec()
        if prompt.clickedButton() == save:
            return self.save()
        return prompt.clickedButton() == discard

    def closeEvent(self, event):
        if self.confirm_discard():
            self.reset_recovery()
            event.accept()
        else:
            event.ignore()


class QuickmarkApplication(QApplication):
    """Finder can deliver open events before the main window exists."""

    def __init__(self, argv):
        self.window = None
        self.pending_files = []
        self.opening = False
        super().__init__(argv)

    def event(self, event):
        if event.type() == QEvent.Type.FileOpen:
            url = event.url()
            if not url.isLocalFile() or url.authority() or not url.toLocalFile():
                return False
            self.pending_files.append(Path(url.toLocalFile()))
            if self.window is not None and not self.opening:
                QTimer.singleShot(0, self.open_pending)
            return True
        return super().event(event)

    def open_pending(self):
        if self.opening or not self.pending_files:
            return
        if self.activeModalWidget() is not None:
            QTimer.singleShot(150, self.open_pending)
            return
        self.opening = True
        try:
            while self.pending_files:
                path = self.pending_files.pop(0)
                if self.window.path != path and not self.window.open_file(path):
                    self.pending_files.clear()
                    break
            if self.window.isMinimized():
                self.window.showNormal()
            self.window.raise_()
            self.window.activateWindow()
        finally:
            self.opening = False

    def start_editor(self, window, path=None):
        self.window = window
        if path is not None:
            self.pending_files.insert(0, path)
        window.show()
        QTimer.singleShot(0, self.finish_startup)

    def finish_startup(self):
        if self.pending_files:
            self.open_pending()
        elif self.window.path is None:
            self.window.offer_recovery(automatic=True)


def main():
    parser = argparse.ArgumentParser(prog="quickmark", description="Quickmark 桌面 Markdown 编辑器")
    parser.add_argument("file", nargs="?", type=Path, help="启动时打开的 Markdown 文件")
    parser.add_argument("--export-pdf", metavar="OUTPUT", type=Path, help="直接把 Markdown 文件导出为 PDF")
    args = parser.parse_args()
    if args.export_pdf and not args.file:
        parser.error("--export-pdf 需要指定 Markdown 文件")

    app = QuickmarkApplication([sys.argv[0]])
    app.setApplicationName("Quickmark")
    if sys.platform == "win32":
        app.setFont(QFont("Microsoft YaHei UI", 10))
    elif sys.platform == "darwin":
        app.styleHints().setColorScheme(Qt.ColorScheme.Light)
    app.setStyleSheet(WINDOW_STYLE)
    if args.export_pdf:
        path = args.file.expanduser().absolute()
        output = args.export_pdf.expanduser().absolute()
        try:
            if output.suffix.lower() != ".pdf" or output.resolve() == path.resolve():
                raise OSError("请选择与 Markdown 源文件不同的 PDF 输出路径。")
            source, _, _ = read_markdown(path)
            with atomic_output(output) as file:
                export_pdf(file, source, QUrl.fromLocalFile(str(path.parent) + "/"), path.stem)
        except (OSError, UnicodeError) as error:
            if sys.stderr is not None:
                print(error, file=sys.stderr)
            return 1
        return 0

    app.start_editor(Quickmark(), args.file.expanduser().absolute() if args.file else None)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
