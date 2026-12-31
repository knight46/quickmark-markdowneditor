import math
import re
from base64 import b64encode
from functools import cache, lru_cache
from html import escape
from struct import unpack


TOC = re.compile(r"\[toc\][ \t]*", re.IGNORECASE)
IMAGE_DATA = re.compile(r"data:image/(?:avif|bmp|gif|jpeg|png|svg\+xml|tiff|webp|x-icon);base64,", re.IGNORECASE)
MERMAID_FRONT_MATTER = re.compile(r"\A---[ \t]*\n.*?\n---[ \t]*(?:\n|$)", re.DOTALL)
CJK = re.compile(r"[\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]")


def filter_attribute(tag, attribute, value):
    if attribute in {"src", "href"}:
        scheme, separator, _ = value.partition(":")
        if separator and re.sub(r"[\x00-\x20]", "", scheme).lower() == "data":
            return value if tag == "img" and attribute == "src" and IMAGE_DATA.match(value) else None
    if attribute in {"id", "name"} and value.lower().startswith("quickmark:"):
        return None
    return value


def html_cleaner(attribute_filter=filter_attribute):
    import nh3

    return nh3.Cleaner(
        tags=nh3.ALLOWED_TAGS | {"caption", "del", "figure", "figcaption", "kbd", "mark", "s", "sub", "sup", "u"},
        clean_content_tags={"script", "style", "iframe", "object", "embed", "template"},
        attributes={
            **nh3.ALLOWED_ATTRIBUTES,
            "*": {"class", "id", "style", "title"},
            "a": {"href", "name", "title"},
            "img": {"src", "alt", "width", "height", "title"},
            "ol": {"start", "type"},
            "td": {"align", "colspan", "rowspan"},
            "th": {"align", "colspan", "rowspan"},
        },
        attribute_filter=attribute_filter,
        filter_style_properties={"background-color", "color", "font-size", "font-style", "font-weight", "text-align", "text-decoration"},
        url_schemes={"data", "http", "https", "mailto"},
        link_rel=None,
    )


@cache
def preview_cleaner():
    return html_cleaner()


@cache
def code_style():
    from pygments.formatters import HtmlFormatter

    return HtmlFormatter(noclasses=True, nowrap=True, style="tango")


def highlight_code(source, language, attributes):
    if not language:
        return ""
    from pygments import highlight
    from pygments.lexers import get_lexer_by_name
    from pygments.util import ClassNotFound

    try:
        return highlight(source, get_lexer_by_name(language, stripnl=False, ensurenl=False), code_style())
    except ClassNotFound:
        return ""


def toc_block(state, start, end, silent):
    offset = state.bMarks[start] + state.tShift[start]
    if state.sCount[start] - state.blkIndent >= 4 or not TOC.fullmatch(state.src[offset:state.eMarks[start]]):
        return False
    if not silent:
        token = state.push("quickmark_toc", "div", 0)
        token.map = [start, start + 1]
        state.line = start + 1
    return True


def toc_list(entries):
    if not entries:
        return ""
    items = "".join(f'<li><a href="#{escape(anchor)}">{escape(title)}</a>{toc_list(children)}</li>'
                    for title, anchor, children in entries)
    return f"<ul>{items}</ul>"


def render_toc(renderer, tokens, index, options, env):
    entries = []
    parents = [(0, entries)]
    for level, _, title, anchor in env.get("headings", []):
        while parents[-1][0] >= level:
            parents.pop()
        children = []
        parents[-1][1].append((title, anchor, children))
        parents.append((level, children))
    content = toc_list(entries) or "<p>暂无标题</p>"
    return f'<div class="quickmark-toc"><p><strong>目录</strong></p>{content}</div>\n'


def embedded_image(data, mime, width, height, alt, env):
    size = ""
    bounds = env.get("image_bounds")
    if bounds is not None and width > 0 and height > 0:
        scale = min(1, bounds.width() / width, bounds.height() / height)
        if scale < 1:
            size = f' width="{max(1, math.floor(width * scale))}" height="{max(1, math.floor(height * scale))}"'
    encoded = b64encode(data).decode("ascii")
    return f'<img src="data:{mime};base64,{encoded}" alt="{escape(alt)}"{size}>'


@lru_cache(maxsize=96)
def typeset_math(source, inline):
    from xml.etree.ElementTree import fromstring
    import ziamath

    ziamath.config.svg2 = False
    svg = ziamath.Latex(source, inline=inline, size=16 if inline else 21, color="#25302a").svg()
    root = fromstring(svg)
    return svg.encode("utf-8"), float(root.attrib["width"]), float(root.attrib["height"])


def render_math(renderer, tokens, index, options, env):
    token = tokens[index]
    inline = token.type == "math_inline"
    source = token.content.strip()
    try:
        svg, width, height = typeset_math(source, inline)
        result = embedded_image(svg, "image/svg+xml", width, height, source, env)
    except Exception:
        result = f'<code title="公式无法排版">{escape(source)}</code>'
    if inline:
        return f'<span class="math-inline">{result}</span>'
    return f'<p class="math-block">{result}</p>\n'


@lru_cache(maxsize=24)
def draw_mermaid(source):
    import mmdr

    if CJK.search(source):
        front_matter = MERMAID_FRONT_MATTER.match(source)
        start = front_matter.end() if front_matter else 0
        font = '%%{init: {"themeVariables":{"fontFamily":"Microsoft YaHei, PingFang SC, Noto Sans CJK SC, sans-serif"}}}%%\n'
        source = source[:start] + font + source[start:]
    png = mmdr.Diagram(source).png()
    width, height = unpack(">II", png[16:24])
    return png, width, height


def render_fence(renderer, tokens, index, options, env):
    from markdown_it.renderer import RendererHTML

    token = tokens[index]
    if token.info.strip().lower() == "mermaid":
        try:
            png, width, height = draw_mermaid(token.content)
            image = embedded_image(png, "image/png", width, height, "Mermaid 图表", env)
            return f'<p class="mermaid-diagram">{image}</p>\n'
        except (ValueError, RuntimeError):
            return '<p>无法渲染 Mermaid 图表，请检查图表语法。</p>\n' + RendererHTML.fence(renderer, tokens, index, options, env)
    return RendererHTML.fence(renderer, tokens, index, options, env)


def create_parser():
    from markdown_it import MarkdownIt
    from mdit_py_plugins.dollarmath import dollarmath_plugin

    parser = MarkdownIt("commonmark", {"highlight": highlight_code}).enable(["table", "strikethrough"])
    parser.use(dollarmath_plugin, allow_labels=False, allow_space=False, allow_digits=False)
    parser.block.ruler.before("paragraph", "quickmark_toc", toc_block, {"alt": ["paragraph", "blockquote"]})
    parser.add_render_rule("quickmark_toc", render_toc)
    parser.add_render_rule("math_inline", render_math)
    parser.add_render_rule("math_block", render_math)
    parser.add_render_rule("fence", render_fence)
    return parser
