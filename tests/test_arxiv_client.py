from __future__ import annotations

from src.mcp_local.arxiv_client import parse_arxiv_feed

SAMPLE_FEED = """<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <title>ArXiv Query</title>
  <entry>
    <id>http://arxiv.org/abs/2501.00001v1</id>
    <updated>2025-01-05T10:00:00Z</updated>
    <published>2025-01-02T09:00:00Z</published>
    <title>Reasoning with Tool-Using Language Models</title>
    <summary>We study multi-step reasoning with external tools.</summary>
    <author><name>Alice Smith</name></author>
    <author><name>Bob Jones</name></author>
    <link rel="alternate" type="text/html" href="http://arxiv.org/abs/2501.00001v1"/>
    <link title="pdf" rel="related" type="application/pdf" href="http://arxiv.org/pdf/2501.00001v1"/>
    <category term="cs.AI"/>
    <category term="cs.CL"/>
  </entry>
</feed>
"""


def test_parse_arxiv_feed() -> None:
    papers = parse_arxiv_feed(SAMPLE_FEED)
    assert len(papers) == 1
    paper = papers[0]
    assert paper.arxiv_id == "2501.00001v1"
    assert paper.title == "Reasoning with Tool-Using Language Models"
    assert paper.authors == ["Alice Smith", "Bob Jones"]
    assert paper.categories == ["cs.AI", "cs.CL"]
    assert paper.pdf_url == "http://arxiv.org/pdf/2501.00001v1"
    assert "multi-step reasoning" in paper.summary

