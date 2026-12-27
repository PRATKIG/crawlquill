import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from crawlquill import FetchError, convert, fetch, scrape

EXAMPLE = Path(__file__).parent.parent / "examples" / "article.html"


def md(html, **kwargs):
    return convert(f"<body>{html}</body>", **kwargs).markdown.strip()


class Markdown(unittest.TestCase):
    def test_inline_marks_keep_outer_spaces(self):
        self.assertEqual(md("<p>a<b> bold </b>c <i>it</i></p>"), "a **bold** c *it*")

    def test_links_resolve_against_the_page(self):
        self.assertEqual(md('<p><a href="../b">B</a></p>', url="https://x.io/a/c"), "[B](https://x.io/b)")

    def test_nested_lists(self):
        self.assertEqual(md("<ol><li>One<ul><li>In</li></ul></li><li>Two</li></ol>"), "1. One\n   - In\n2. Two")

    def test_unclosed_list_items(self):
        self.assertEqual(md("<ul><li>One<li>Two</ul>"), "- One\n- Two")

    def test_unclosed_paragraphs(self):
        self.assertEqual(md("<p>One<p>Two"), "One\n\nTwo")

    def test_table_escapes_pipes_and_pads_short_rows(self):
        table = "<table><tr><th>A</th><th>B</th></tr><tr><td>x|y</td></tr></table>"
        self.assertEqual(md(table), "| A | B |\n| --- | --- |\n| x\\|y |  |")

    def test_code_block_keeps_whitespace_and_language(self):
        html = '<pre><code class="language-py">if x:\n    y()</code></pre>'
        self.assertEqual(md(html), "```py\nif x:\n    y()\n```")

    def test_code_containing_a_fence_gets_a_longer_one(self):
        self.assertTrue(md("<pre>```\nhi\n```</pre>").startswith("````\n"))

    def test_title_without_a_head_stays_out_of_the_text(self):
        document = convert("<title>Prices</title><p>From $4.</p>")
        self.assertEqual((document.title, document.markdown), ("Prices", "From $4.\n"))

    def test_line_breaks_and_quotes(self):
        self.assertEqual(md("<blockquote>a<br>b</blockquote>"), "> a\n> b")


class Extraction(unittest.TestCase):
    def test_example_drops_page_furniture(self):
        document = convert(EXAMPLE.read_text())
        self.assertEqual(document.title, "How to brew cold coffee")
        self.assertIn("| Strong | 130 g | 800 ml |", document.markdown)
        for noise in ("cookies", "Copyright", "Espresso at home", "analytics", "Recipes"):
            self.assertNotIn(noise, document.markdown)
        self.assertGreater(document.saved, 0.5)

    def test_full_keeps_furniture(self):
        self.assertIn("Copyright", convert(EXAMPLE.read_text(), full=True).markdown)

    def test_heading_permalinks_are_dropped(self):
        self.assertEqual(md('<main><h2>Usage<a class="headerlink" href="#u">\u00b6</a></h2><p>Run it.</p></main>'),
                         "## Usage\n\nRun it.")

    def test_noise_name_holding_the_whole_page_is_kept(self):
        body = "Real words live here. " * 30
        self.assertIn("Real words", md(f'<div class="modal"><p>{body}</p></div>'))

    def test_page_without_landmarks_uses_densest_block(self):
        links = "".join(f'<a href="/{i}">Link number {i}</a>' for i in range(20))
        prose = f"<p>{'A long useful sentence. ' * 30}</p>"
        result = md(f'<div id="l">{links}</div><div id="r">{prose}</div>')
        self.assertIn("useful sentence", result)
        self.assertNotIn("Link number", result)


class Handler(BaseHTTPRequestHandler):
    hits = 0

    def do_GET(self):
        if self.path == "/flaky":
            Handler.hits += 1
            self.reply(503 if Handler.hits == 1 else 200, "text/html", b"<p>ok</p>")
        elif self.path == "/latin":
            self.reply(200, "text/html; charset=iso-8859-1", "<p>caf\u00e9</p>".encode("latin-1"))
        elif self.path == "/llms.txt":
            self.reply(200, "text/plain", b"# A_b")
        elif self.path == "/image":
            self.reply(200, "image/png", b"\x89PNG")
        else:
            self.reply(404, "text/html", b"gone")

    def reply(self, status, kind, body):
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


class Fetching(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = HTTPServer(("127.0.0.1", 0), Handler)
        cls.base = f"http://127.0.0.1:{cls.server.server_port}"
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def test_retries_a_temporary_error(self):
        self.assertEqual(fetch(self.base + "/flaky", backoff=0.01).status, 200)

    def test_charset_from_header(self):
        self.assertEqual(scrape(self.base + "/latin").markdown.strip(), "caf\u00e9")

    def test_plain_text_passes_through(self):
        self.assertEqual(scrape(self.base + "/llms.txt").markdown, "# A_b")

    def test_errors_are_reported(self):
        for path in ("/missing", "/image"):
            with self.assertRaises(FetchError):
                scrape(self.base + path)
        with self.assertRaises(FetchError):
            fetch("file:///etc/hosts")


if __name__ == "__main__":
    unittest.main()
