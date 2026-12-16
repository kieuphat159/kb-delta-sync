"""Turn a Zendesk article into a clean, self-contained Markdown document."""

import re
from dataclasses import dataclass

from bs4 import BeautifulSoup, Comment, Tag
from markdownify import markdownify

HEADING = re.compile(r"^h[1-6]$")
INVISIBLE = re.compile("[\u200b\u200c\u2060\ufeff]")
CODE_FENCE = re.compile(r"(^[> \t]*```.*?^[> \t]*```)", re.DOTALL | re.MULTILINE)

# By default markdownify reduces images inside table cells and headings to their alt text.
IMAGE_PARENTS = "td th h2 h3 h4 h5 h6 p a span strong em u div figure li font".split()

# Promotional boilerplate that closes many articles and carries no support content.
PROMO = re.compile(
    r"OptiSigns is (?:the|a) leader in \[digital signage software\]\([^)]*\)\s*\.\s*"
)
SIGN_OFF = re.compile(
    r"^[#* ]*That[’']s (?:all|it)[!.]?(?: Congratulations?!?)?\**[ \t]*$", re.MULTILINE
)


@dataclass(frozen=True)
class Document:
    article_id: str
    title: str
    url: str
    slug: str
    content: str


def slugify(text: str) -> str:
    """GitHub-style slug, so in-page links resolve to the rendered headings."""
    return re.sub(r"\s", "-", re.sub(r"[^\w\s-]", "", text.strip().lower()))


def to_document(article: dict) -> Document:
    title = article["title"].strip()
    url = article["html_url"]
    body = html_to_markdown(article["body"] or "")
    return Document(
        article_id=str(article["id"]),
        title=title,
        url=url,
        slug=re.sub(r"-+", "-", slugify(title)).strip("-") or str(article["id"]),
        content=f"# {title}\n\nArticle URL: {url}\n\n{body}\n",
    )


def html_to_markdown(html: str) -> str:
    soup = BeautifulSoup(html, "html.parser")
    _drop_noise(soup)
    _link_embeds(soup)
    _retarget_anchors(soup)  # needs the empty <a name> tags, so before headings are tidied
    _tidy_headings(soup)
    _callouts_to_quotes(soup)
    markdown = markdownify(
        str(soup),
        heading_style="ATX",
        bullets="-",
        escape_underscores=False,
        table_infer_header=True,
        keep_inline_images_in=IMAGE_PARENTS,
        code_language_callback=_code_language,
    )
    return _tidy_text(markdown)


def _drop_noise(soup: BeautifulSoup) -> None:
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()
    for text in soup.find_all(string=True):
        if isinstance(text, Comment):
            text.extract()
        else:
            text.replace_with(INVISIBLE.sub("", text).replace("\xa0", " "))


def _link_embeds(soup: BeautifulSoup) -> None:
    """Markdown has no iframe/video, so keep each one as a link."""
    for tag in soup(["iframe", "video"]):
        src = tag.get("src", "")
        if not src:
            tag.decompose()
            continue
        src = re.sub(r"^//", "https://", src)
        src = re.sub(
            r"^https://www\.youtube(?:-nocookie)?\.com/embed/([\w-]+).*",
            r"https://www.youtube.com/watch?v=\1",
            src,
        )
        link = soup.new_tag("a", href=src)
        link.string = tag.get("title") or "Embedded content"
        paragraph = soup.new_tag("p")
        paragraph.append(link)
        tag.replace_with(paragraph)


def _retarget_anchors(soup: BeautifulSoup) -> None:
    """Point '#SomeId' links at heading slugs, since Markdown drops the HTML ids."""
    for link in soup.find_all("a", href=re.compile("^#.")):
        name = link["href"][1:]
        target = soup.find(id=name) or soup.find(attrs={"name": name})
        if target is None:
            continue
        if not HEADING.match(target.name):
            target = target.find_parent(HEADING) or target.find_next(HEADING)
        if target is not None and target.get_text(strip=True):
            link["href"] = "#" + slugify(target.get_text())


def _tidy_headings(soup: BeautifulSoup) -> None:
    for heading in soup.find_all(HEADING):
        if not heading.get_text(strip=True):
            heading.name = "p"  # used only for spacing or to hold an image
            continue
        for bold in heading(["strong", "b"]):
            bold.unwrap()
        if heading.name == "h1":
            heading.name = "h2"  # the article title is the only h1


def _callouts_to_quotes(soup: BeautifulSoup) -> None:
    """NOTE/TIP boxes are authored as one-column tables; they are not tabular data."""
    for table in reversed(soup.find_all("table")):
        rows = table.find_all("tr")
        if not rows or any(len(row.find_all(["td", "th"], recursive=False)) > 1 for row in rows):
            continue
        quote = soup.new_tag("blockquote")
        for cell in table.find_all(["td", "th"]):
            cell.name = "div"
            cell.attrs = {}
            quote.append(cell.extract())
        table.replace_with(quote)


def _code_language(pre: Tag) -> str:
    for tag in [pre, *pre.find_all("code")]:
        for name in tag.get("class", []):
            if name.startswith("language-") and name != "language-auto":
                return name.removeprefix("language-")
    return ""


def _tidy_text(markdown: str) -> str:
    parts = CODE_FENCE.split(markdown)
    for i in range(0, len(parts), 2):  # odd parts are code blocks: leave them untouched
        text = SIGN_OFF.sub("", PROMO.sub("", parts[i]))
        text = re.sub(r"[ \t]+$", "", text, flags=re.MULTILINE)
        parts[i] = re.sub(r"\n{3,}", "\n\n", text)
    return "".join(parts).strip()
