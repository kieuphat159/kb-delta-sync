from kbsync.markdown import html_to_markdown, to_document


def test_document_carries_title_and_citable_url():
    doc = to_document(
        {
            "id": 7,
            "title": 'Why "Offline"?',
            "html_url": "https://support.example/articles/7-Why",
            "body": "<p>Because.</p>",
        }
    )
    assert doc.slug == "why-offline"
    assert doc.content == (
        '# Why "Offline"?\n\nArticle URL: https://support.example/articles/7-Why\n\nBecause.\n'
    )


def test_keeps_relative_links_and_headings():
    md = html_to_markdown('<h2><strong>Setup</strong></h2><p><a href="/hc/x">guide</a></p>')
    assert md == "## Setup\n\n[guide](/hc/x)"


def test_code_block_is_preserved_with_language():
    md = html_to_markdown(
        '<pre><code class="language-json">{\n\n\n  "a_b": 1\n}</code></pre>'
    )
    assert md == '```json\n{\n\n\n  "a_b": 1\n}\n```'


def test_toc_links_point_at_rendered_headings():
    md = html_to_markdown(
        '<p><a href="#WhatYoullNeed">Need</a></p>'
        '<p><a name="WhatYoullNeed"></a></p><h2>What You\'ll Need</h2>'
    )
    assert "[Need](#what-youll-need)" in md


def test_one_column_table_becomes_a_quote():
    md = html_to_markdown(
        "<table><tr><td><p><strong>NOTE</strong></p></td></tr><tr><td>Pro only.</td></tr></table>"
    )
    assert md == "> **NOTE**\n>\n> Pro only."


def test_data_table_keeps_first_row_as_header_and_images():
    md = html_to_markdown(
        '<table><tr><td>A</td><td>B</td></tr><tr><td>1</td><td><img src="x.png" alt="i"></td></tr></table>'
    )
    assert md == "| A | B |\n| --- | --- |\n| 1 | ![i](x.png) |"


def test_embedded_video_becomes_a_link():
    md = html_to_markdown('<iframe src="//www.youtube-nocookie.com/embed/5W__BqfYp7o"></iframe>')
    assert md == "[Embedded content](https://www.youtube.com/watch?v=5W__BqfYp7o)"


def test_drops_scripts_invisible_characters_and_empty_headings():
    md = html_to_markdown("<script>x()</script><h2>&nbsp;</h2><p>a&nbsp;b\u200b</p><!-- c -->")
    assert md == "a b"


def test_drops_promo_but_keeps_real_content_next_to_it():
    md = html_to_markdown(
        "<h3>That’s all!</h3><p>OptiSigns is the leader in "
        '<a href="https://www.optisigns.com/">digital signage software</a>. Email us.</p>'
        "<p>That's it! Your slides are playing.</p>"
    )
    assert md == "Email us.\n\nThat's it! Your slides are playing."
