# Explicit grayscale animation frames

A GIF reader can return grayscale arrays by index but RGB arrays during
iteration, even with the same grayscale argument. Motivated by
[ImageIO #1345](https://github.com/imageio/imageio/issues/1345).

We authored three opaque GIFs of 2, 3 and 4 distinct frames with red,
green, blue and white palette pixels. The expected 2-D uint8 frame
hashes are computed independently from the authored indices and
fixed grayscale values 76, 150, 29, 255. In actual ImageIO 2.37.4
and 2.39.0 (Pillow 13.0.0, NumPy 2.3.5), indexed legacy reads and
explicit v3 iteration with mode L deliver every expected frame.
Legacy pilmode=L iteration returns RGB for all nine frames per release.
That is 54 frame observations, 18 wrong-shaped legacy frames and
36 correct exact-pixel frames. These are isolated palette controls,
not a claim about transparent GIF, other formats or general color conversion.

The install-free receipt compares order, shape, dtype, exact pixel-byte
digest and source GIF identity against an independently approved plan.
For the actual source fixture:

```sh
python -S -B gif_gray_frame_receipt.py review examples/gif-gray-demo/approved.json examples/gif-gray-demo/v3.json --require-plan-sha256 97e3975e80c4a3cbd70a28dea4e4fc85778e463828edee56f499d756d9570b0a
python -S -B gif_gray_frame_receipt.py review examples/gif-gray-demo/approved.json examples/gif-gray-demo/legacy.json --require-plan-sha256 97e3975e80c4a3cbd70a28dea4e4fc85778e463828edee56f499d756d9570b0a
```

The second returns exit 1. Exit 2 denotes unavailable evidence. To generate actual evidence from a pinned GIF using explicit v3 iteration:

```sh
python -m pip install imageio==2.39.0 Pillow==13.0.0 numpy==2.3.5
python -B gif_gray_frame_receipt.py capture examples/gif-gray-demo/source.gif --require-source-sha256 21e237c8f6c5b72658ff885eb36c688d8d4ac5fbe9e1e67fa2bcaac118c99f8a
python -S -B -m unittest test_gif_gray_frame_receipt
```

Only the frame roster is captured, not the whole decoded stack. The source bytes are pinned; no input is modified. Bounded local GIFs only, no durations, alpha, disposal or playback guarantee. The approved plan must be generated independently of candidate output.

## Deliver the frames, not just a report

The companion exporter streams explicit L-mode GIF frames into a single
new ZIP of ordered, lossless 8-bit grayscale PNGs. It checks each source
frame against the independently approved geometry, type and digest before
encoding. ZIP payload membership, exact approved plan bytes and every
PNG pixel digest are checked again using a restricted independent
standard-library PNG decoder (IHDR, IDAT, IEND; CRC; filter 0;
bounded deflate). The included real archive is usable without extracting
untrusted files or installing an image library.

```sh
python -S -B gif_gray_png_zip.py examples/gif-gray-demo/approved.json --require-plan-sha256 97e3975e80c4a3cbd70a28dea4e4fc85778e463828edee56f499d756d9570b0a review examples/gif-gray-demo/grayscale-frames.zip
python -S -B gif_gray_png_zip.py examples/gif-gray-demo/approved.json --require-plan-sha256 97e3975e80c4a3cbd70a28dea4e4fc85778e463828edee56f499d756d9570b0a review examples/gif-gray-demo/swapped-frames.zip
```

The second archive has the same names, plan and frame files, but exchanges
the two PNG byte payloads. Both ordinals correctly fail. A source-pinned
export (requires ImageIO and Pillow as above):

```sh
python -B gif_gray_png_zip.py examples/gif-gray-demo/approved.json --require-plan-sha256 97e3975e80c4a3cbd70a28dea4e4fc85778e463828edee56f499d756d9570b0a export examples/gif-gray-demo/source.gif --out delivered.zip
```

Only a complete verified archive is staged and linked to a new name;
existing paths are not overwritten. Filesystems without hard links refuse.
The source is unchanged. Actual two native ImageIO releases delivered
all eighteen expected PNGs across six GIF controls; both the independent
stdlib decoder and Pillow pixel readback agreed. Output is an ordered
image sequence, not a new timed GIF or proof of frame delays, disposal,
alpha or playback. A review cannot prove provenance beyond the pinned
approved plan and verified pixels. The archive is bounded to 32 MiB,
1,000 frames and 16 million total approved pixels.
