# A correct TIFF array can conceal collapsed pages

For grayscale image sequences (for example, offline microscopy measurements),
a multi-page TIFF and a one-page multi-sample TIFF are different contracts,
even when a convenient whole-array reader returns the same values.
Motivation: [imageio #1319](https://github.com/imageio/imageio/issues/1319).

The experiment varies 1/2/3/4/5/8 frames, uint8/uint16, explicit minisblack or
miniswhite, and contiguous or strided sources. Two imageio releases, with the
same tifffile 2026.12.12, NumPy 2.3.5 and Pillow 13.0.0, each produce 96 real
in-memory TIFF files. The expected per-page pixel digests are captured from
the source stack before encoding. tifffile reads actual page count, sample
count and page pixels; Pillow independently enumerates pages where readable.

| Producer | imageio 2.37.4 | imageio 2.39.0 |
| --- | ---: | ---: |
| Imageio v3 tifffile plugin | 32/48 exact, 16 collapsed | 32/48 exact, 16 collapsed |
| Direct tifffile writer | 48/48 exact | 48/48 exact |

Every whole-array read matched the input! All 32 collapsed cases occurred with
three or four frames. Per version, Pillow reported one page in ten collapsed
cases and could not open six (all uint8); correct page structures were readable.
This is bounded native evidence on generated regular grayscale files, not a
claim about arbitrary TIFF variants, metadata or every imageio release.

## Try actual TIFFs

Install tifffile and NumPy for the optional actual-file reader. The included
files contain the same synthetic uint16 source stack of three 11×13 frames.

```sh
python -B tiff_page_receipt.py examples/tiff-pages/approved.json examples/tiff-pages/tifffile.tiff --require-plan-sha256 4beaa3c66ef43edb319c202a9af69c7026511727fd081e8b128b0929b9e80cc5
python -B tiff_page_receipt.py examples/tiff-pages/approved.json examples/tiff-pages/imageio.tiff --require-plan-sha256 4beaa3c66ef43edb319c202a9af69c7026511727fd081e8b128b0929b9e80cc5
```

The second command deliberately rejects the one-page file (exit 1). Make your
own independently approved plan from source grayscale arrays, not from the
received TIFF: `height`, `width`, `dtype` (`uint8` or `uint16`), `photometric`
(`minisblack` or `miniswhite`) and `frames` (ordered SHA-256 hashes of C-order
pixel bytes in canonical little-endian representation). `frame_hash` is a
helper for generating the source plan; verify source dtype and shape first.

The receipt checks page count, one sample per pixel, consistent geometry,
dtype, photometric declaration and each page's independent decoded pixel hash.
It never writes the input. Exit 0 exact, 1 different, 2 unavailable. This
checks ordinary local grayscale pages only, not arbitrary malformed TIFFs,
OME metadata, color management, visual inversion or compression safety.
Bounds: 32 MiB input, 32 MiB planned raw pixels, 512 frames, dimensions ≤8192.

Use direct `tifffile.imwrite` with explicit grayscale photometric settings for
this scoped stack contract, then verify the actual resulting file; no content
or metadata reconstruction is claimed. Normal native experiment files were
generated in memory, not collected from third parties.

```sh
python -S -B -m unittest test_tiff_page_receipt
python -B -m unittest test_tiff_page_receipt
python -B tiff_page_native.py
```

Actual CLI controls check page collapse, wrong order, wrong photometric,
missing last page and source digest mismatch. Native CI replays the two versions.

## Produce a new verified TIFF directly from a source NPY stack

The companion export command accepts a normal NumPy NPY v1/v2 file whose
shape is explicitly `(frames, height, width)` and dtype is uint8 or uint16.
It verifies header geometry, exact payload length, each source frame digest
and the independently approved plan before writing. It detaches an ordinary
sequential source buffer, calls tifffile with the explicit grayscale
photometric policy, then applies the physical page receipt to the encoded
file bytes. Only accepted bytes can be staged and linked to a new output
name; existing files are never overwritten. Unsupported hard-link
filesystems fail rather than fall back to overwriting publication.

```sh
python -B tiff_page_export.py examples/tiff-pages/source.npy examples/tiff-pages/approved.json --require-plan-sha256 4beaa3c66ef43edb319c202a9af69c7026511727fd081e8b128b0929b9e80cc5 --out verified.tiff
python -B tiff_page_receipt.py examples/tiff-pages/approved.json verified.tiff --require-plan-sha256 4beaa3c66ef43edb319c202a9af69c7026511727fd081e8b128b0929b9e80cc5
```

The included unsigned integer NPY is the actual three-frame source for the
two TIFF examples. The export result contains three grayscale pages with
exact pixels. Actual tests cover 48 frame count/dtype/photometric/layout
combinations, including strided and Fortran array inputs; decoded native page
arrays are checked independently, as well as existing destination, wrong
pin, reordered source and source-path refusal. No concurrent snapshot,
source metadata preservation or arbitrary input validation is claimed.
The output receipt reports hashes and page count without exposing pixel
values. Exit 0 verified file created, 2 unavailable/no accepted publication.

```sh
python -B -m unittest test_tiff_page_export
```
