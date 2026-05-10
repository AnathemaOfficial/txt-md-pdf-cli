import tempfile
import unittest
from pathlib import Path

import txtmdpdf


class TxtMdPdfTests(unittest.TestCase):
    def test_markdown_blocks_are_detected(self):
        blocks = txtmdpdf.parse_markdown("# Title\n\n- Item\n\n```py\nprint('ok')\n```")
        styles = [block.style for block in blocks if block.style != "blank"]

        self.assertEqual(styles, ["h1", "bullet", "code"])

    def test_text_lines_are_preserved(self):
        blocks = txtmdpdf.parse_text("one\ntwo\n\nthree")
        self.assertEqual([block.text for block in blocks], ["one", "two", "", "three"])

    def test_pdf_bytes_start_with_pdf_header(self):
        blocks = [txtmdpdf.Block("Bonjour", "paragraph")]
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "bonjour.pdf"
            txtmdpdf.render_pdf(blocks, target)

            self.assertTrue(target.read_bytes().startswith(b"%PDF-1.4"))

    def test_duplicate_outputs_are_disambiguated(self):
        used_outputs: set[Path] = set()
        base = Path("out") / "sample.pdf"

        first = txtmdpdf.unique_output_for(Path("sample.md"), base, used_outputs)
        second = txtmdpdf.unique_output_for(Path("sample.txt"), base, used_outputs)

        self.assertEqual(first.name, "sample.pdf")
        self.assertEqual(second.name, "sample-txt.pdf")


if __name__ == "__main__":
    unittest.main()
