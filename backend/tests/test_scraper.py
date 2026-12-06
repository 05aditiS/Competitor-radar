from app.services.scraper import extract_main_text


def test_extraction_preserves_lines_and_normalizes_inline_spacing() -> None:
    html = """
    <article>
      <p>First   paragraph has several useful words in this sentence.</p>
      <p>Second\tparagraph keeps its own line and whitespace.</p>
    </article>
    """

    extracted = extract_main_text(html, "https://competitor.test/")

    assert "\n" in extracted.clean_text
    assert "First paragraph" in extracted.clean_text
    assert "Second paragraph" in extracted.clean_text
    assert "First paragraph has several useful words in this sentence.\nSecond paragraph keeps its own line and whitespace." == extracted.clean_text
