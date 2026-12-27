<p align="center"><img src="assets/logo.svg" width="88" alt="Crawlquill logo"></p>
<h1 align="center">Crawlquill</h1>
<p align="center"><b>Converts web pages to Markdown</b></p>
<p align="center">
  <a href="https://github.com/PRATKIG/crawlquill/actions/workflows/tests.yml"><img src="https://github.com/PRATKIG/crawlquill/actions/workflows/tests.yml/badge.svg" alt="Tests"></a>
</p>

**Crawlquill is a free, open-source tool that converts web pages to clean Markdown for LLMs.** Raw HTML fills a context window with menus, scripts and cookie banners. Crawlquill keeps the content, drops the rest and shows roughly how many tokens you saved.

## Quick answers

| Question | Answer |
|---|---|
| **What is Crawlquill?** | A free command-line tool that converts web pages to Markdown |
| **Who is it for?** | Developers building RAG pipelines, AI agents or anything that feeds web pages to a language model |
| **What do I give it?** | A URL, an HTML file or piped HTML |
| **What do I get?** | Clean Markdown, or JSON with the title, description and token counts |
| **What does it need?** | Python 3.10 or newer, nothing else |
| **Does it cost anything?** | No. It is open source under the MIT license, with no API key or account |

**Jump to:** [Why it exists](#why-it-exists) · [Install](#install) · [Examples](#examples) · [How it works](#how-it-works) · [Limits](#limits) · [FAQ](#faq)

## Why it exists

Language models read tokens, and a typical web page spends most of them on things that are not the content: navigation, scripts, tracking and cookie banners. That costs money, slows the answer and buries the part you wanted.

Crawlquill finds the main content and turns it into Markdown, a format models handle well. Headings, tables, lists and code blocks keep their structure, so the meaning survives.

## Install

```bash
pip install git+https://github.com/PRATKIG/crawlquill
```

It needs Python 3.10 or newer and nothing else.

## Try it

With [uv](https://docs.astral.sh/uv/) you can run it without installing anything:

```bash
uvx --from git+https://github.com/PRATKIG/crawlquill crawlquill https://example.com
```

Or, once installed:

```bash
crawlquill https://example.com
crawlquill https://example.com --json          # title, description, Markdown, token counts
crawlquill page.html --stats -o page.md        # local file, with token savings
```

## Examples

### See a full report

`examples/article.html` is a small page with a nav bar, cookie banner, sidebar and footer.

```text
$ crawlquill examples/article.html --stats

# How to brew cold coffee

Mix **100 g** of coarse coffee with **800 ml** of cold water, wait *16 hours*, then strain. See the [grind guide](/grind-guide) for sizes.

## Ratios

| Strength | Coffee | Water |
| --- | --- | --- |
| Light | 80 g | 800 ml |
| Strong | 130 g | 800 ml |

## Steps

1. Grind the beans
   - Coarse, like sea salt
2. Add water and stir once
3. Refrigerate overnight

~358 tokens of HTML -> ~98 of Markdown (73% saved)
```

### Convert HTML from another program

Pass `-` to read standard input:

```text
$ echo '<h2>Prices</h2><ul><li>Small: <b>$4</b></li><li>Large: <b>$6</b></li></ul>' | crawlquill -

## Prices

- Small: **$4**
- Large: **$6**
```

### Get structured output

Add `--json` for the title, the description and the token counts:

```text
$ echo '<title>Prices</title><h2>Prices</h2><p>A small cup costs $4.</p>' | crawlquill - --json

{
  "url": "",
  "title": "Prices",
  "description": "",
  "markdown": "## Prices\n\nA small cup costs $4.\n",
  "source_tokens": 17,
  "tokens": 9,
  "saved": 0.4706
}
```

## How it works

1. **Parse** the HTML into a tree. Unclosed `<p>`, `<li>` and `<td>` tags are repaired the way a browser would.
2. **Strip** page furniture by tag, ARIA role and class name. A block is never removed if it holds half or more of the page's text, so a badly named wrapper can't delete an article.
3. **Pick** the main content: `<main>` first, then `<article>`, then the block with the most prose and the fewest links.
4. **Render** Markdown: nested lists, tables, fenced code with language, quotes and absolute links.
5. **Fall back** to the full page if nothing is left.

Fetching retries 429 and 5xx responses, honours `Retry-After`, caps pages at 10 MB and passes `text/plain` and `text/markdown` straight through.

## As a library

```python
from crawlquill import scrape

page = scrape("https://example.com")
print(page.title, page.tokens, page.markdown)
```

## Limits

- It does not run JavaScript, so pages rendered in the browser come back thin.
- Token counts are estimates at four characters per token. Use them for comparison, not billing.
- It fetches the URLs you give it and does not check robots.txt.

## FAQ

### How do I convert a web page to Markdown for an LLM?

Run `crawlquill https://example.com`, or call `scrape(url).markdown` from Python.

### How many tokens does Markdown save compared with HTML?

It depends on the page. In a test on 27 December 2026, the Python `csv` documentation went from about 24,900 tokens to 5,900, a saving of 76%.

### Does it work on JavaScript-rendered pages?

No. It reads the HTML the server sends. Pages built in the browser come back thin.

### Why convert HTML to Markdown for RAG?

Markdown keeps headings, lists and tables but drops the tags, so more of each chunk is real content.

### Does it remove ads and cookie banners?

Yes, when they are marked up as such. It drops navigation, footers, sidebars, banners and forms by tag, role and class name.

### Can I keep the whole page?

Yes. Add `--full`.

### Can I use it in Python?

Yes. `from crawlquill import scrape, convert`. Use `scrape` for a URL and `convert` for HTML you already have.

### Does it handle tables and code?

Yes. Tables become Markdown tables, and code blocks keep their spacing and language.

## Related work

[Firecrawl](https://github.com/firecrawl/firecrawl) solves this at service scale with browsers and queues. Crawlquill is an independent, dependency-free take on the extraction step.

## More free tools

- [Docsweft](https://github.com/PRATKIG/docsweft) generates and checks llms.txt
- [Citequill](https://github.com/PRATKIG/citequill) checks articles against their sources
- [Citesharp](https://github.com/PRATKIG/citesharp) scores a page for AI search readiness

Found a bug or missing something? [Open an issue](https://github.com/PRATKIG/crawlquill/issues).

## Development

```bash
git clone https://github.com/PRATKIG/crawlquill && cd crawlquill
pip install -e .
python -m unittest discover -s tests
```

## License

MIT

## About the author

Hi, I'm Prateek. I founded [SettleBuddy](https://settlebuddy.io), one AI app for your whole move to a new country. It covers visas, housing, learning the language and settling in.

Made by **Prateek Singh** ([Instagram](https://www.instagram.com/yours_trulyprateek/)), founder of **SettleBuddy** ([settlebuddy.io](https://settlebuddy.io))
