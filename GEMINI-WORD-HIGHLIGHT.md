# From saved word annotations to a timed highlight track

The [word annotation ledger](GEMINI-WORD-ANNOTATION-LEDGER.md) preserves
metadata from a saved raw interaction. This adapter uses that same approved
raw response and exact UTF-8 byte ranges to make one ASS caption line with the
currently spoken word highlighted. It is an offline transformation, not a
transcription service.

![Actual rendered example at four times](examples/gemini-word-highlight.png)

The preview is rendered from an invented two-word English caption on black,
with no audio or speech. It shows the line absent before the first word,
first word highlighted, plain text during a gap, and second word highlighted.

```sh
python -S -B gemini_word_ass.py saved-raw-response.json \
  --require-source-sha256 APPROVED_SHA256 --step 0 --content 0 > highlight.ass
```

Select the actual model-output text block with zero-based step and content
indices. Read the raw-response extractor's limits: all word_info records must
have supported exact seconds offsets. The selected block additionally needs
ordered, nonempty exact UTF-8 byte spans, ordinary single-line text (no literal
ASS braces, backslashes or control characters), and nonoverlapping intervals.
The line is taken from the actual source block, not reconstructed from words.
Word highlighting is quantized from each **absolute** boundary to the nearest
centisecond, ties upward; a collapsing or overlapping interval is unavailable
instead of stretching it. Real source gaps become plain-text intervals.
Do not assume this is appropriate for overlapping speakers, multi-line
captions, arbitrary ASS syntax, complex font shaping or words without spans.
Choose an installed font via the bounded plain name (default DejaVu Sans);
the chosen language's glyph coverage must be checked separately. This emits
ASS to stdout and does not modify the input or upload it. Saving the output
requires you to choose a new file.

## Real render verification

```sh
python -S -B -m unittest test_gemini_word_ass
python -S -B gemini_word_ass_native_replay.py
```

Requires FFmpeg with libass and DejaVu Sans. The native replay renders
12 actual sampled frames at 100 fps on a synthetic 320×180 black canvas.
It verifies yellow-highlight and white glyph presence, and verifies the
highlight centroid is on the left/right word as appropriate. Exact word
intervals are 100–340 ms and 420–760 ms; the unhighlighted gap is 340–420 ms.
The boundary frames 90/100, 330/340, 410/420 and 750/760 ms distinguish
each state. [Recorded native checks](gemini-word-ass-observed.json).
The preview PNG is a locally rendered contact sheet (optional
`python -B gemini_word_ass_native_replay.py --preview new-preview.png`
requires Pillow and refuses an existing preview). No claim about physical
display timing, other playback engines, font coverage or actual speech.

[FFmpeg filter documentation](https://ffmpeg.org/ffmpeg-filters.html#ass)
and [libass](https://github.com/libass/libass) describe the native ASS renderer.
