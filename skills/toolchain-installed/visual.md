# Visual QA: extract, then reason

Model vision downscales: exact text, color and small layout defects get lost. Run a tool, then reason on its output.

## After a render-code edit

Edited `.astro`, `.tsx`, `.jsx`, `.html`, `.css`, `.scss`, `.vue`, `.svelte` or `.mdx`? Run the gate on the live page, read the `verdict:` line, fix every defect it names, run again until exit 0:

```bash
ocr-render-check http://localhost:4321/pricing
```

The gate needs a live URL: the dev server you already run, or `file:///abs/path/page.html`.

## Pick tool

| Question | Run |
|---|---|
| Layout broken after edit? | `ocr-render-check <url>` |
| Text in an image or screenshot? | `ocr shot.png` (`--json`: text, score, box) |
| Detail of a big image? | `img-tile shot.png`, then Read a tile or `ocr` it |
| Exact color, WCAG contrast? | `vips` / `magick` pixel sample + `culori` ([media.md](media.md)) |
| Matches the design? | `magick compare` ([media.md](media.md)) |
| Text in a PDF? | `pdftoppm -png in.pdf p`, then `for f in p-*.png; do ocr "$f"; done` |

## ocr-render-check

- Default: 375×812 and 1440×900, light, device scale 1 (one image pixel = one CSS pixel). Flags: `ocr-render-check --help`.
- Two signals, one verdict: DOM geometry (`page-bleed`; `elem-bleed` and `elem-clip` name the element's selector) and `ocr` on the page raster (`ocr-bleed`: text painted past the right edge, also canvas, SVG and image text).
- Exit 0 = clean, 1 = defects, 2 = could not check (bad flag, HTTP ≥ 400, unreachable URL, a step over its time budget; reason on stderr). Exit 2 carries no verdict: fix the cause, run again.
- Fails closed on OCR: `ocr` missing, failing or over 120 s → exit 2 `OCR unavailable (<reason>)`. `--geometry-only` is the explicit opt-out: no screenshot, no `ocr`, verdict line says OCR was skipped, JSON `"ocr": false`. Use it only once you know why OCR fails.
- Reveal animation: `--settle 2000`. Dark theme: `--dark`. One size: `--viewport mobile`.
- First `ocr` call after boot takes ~35 s (Vision model load); later calls take about a second.
- WebKit stays manual: `playwright-cli open <url> --browser=webkit` (skill **playwright-cli**).

## ocr

- Apple Vision, pt-BR + en-US, accents kept. Offline.
- `ocr shot.png`: one text line per output line. `--json`: `[{text, score, box}]`, box = four `[x, y]` points in image pixels, origin top left. stderr: `ocr: N line(s)`.
- Exit 0 also on zero lines. Exit 2 on a bad flag or a missing or unreadable image.
- Scores take three values only: 0.3, 0.5, 1.0. `--min-score` therefore has three steps: up to 0.3 keeps every line (`ocr` default 0); above 0.3 up to 0.5 drops the 0.3 lines (gate default 0.5); above 0.5 keeps only the 1.0 lines.
- Known limit: tall images are read in 1000 px tiles with 120 px overlap, so a text line taller than 120 px that sits on a tile seam can be missed. The gate's `ocr-bleed` shares the limit. Suspect a miss: `ocr` a crop that holds the line whole, `magick shot.png -crop 1440x400+0+800 +repage crop.png`.

## img-tile

`img-tile shot.png` cuts tiles of at most 1024 px with 64 px overlap (`--max`, `--overlap`, `--out DIR`) into `shot_tiles/tile_r<r>_c<c>.png`. Each stdout line is `<path>\t<x>,<y> <w>x<h>`: the tile's offset and size in the source. Add `x,y` to a tile's `ocr` box to get source pixels.
