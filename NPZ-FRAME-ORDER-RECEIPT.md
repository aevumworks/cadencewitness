# NPZ frame sequence: count does not establish time order

[imageio #1315](https://github.com/imageio/imageio/issues/1315) reports
lexicographic ordering of numbered NPZ members. A contributor already
plans a fix; this separate receiver does not duplicate their patch.

The receiver accepts an independently approved frame roster of uint8
grayscale, RGB or RGBA arrays. Each frame declaration gives its shape and
SHA-256 of the original C-order pixel bytes. Derive these from the
producer's intended ordered frames, not from the delivered archive.
The receiver first checks the canonical `arr_0.npy` through `arr_N.npy`
member roster and reads those names in numeric order, then runs the actual
imageio NPZ reader on a private temporary snapshot of the same bytes.
It distinguishes corrupted source membership/identity from a reader that
returns the correct pixels in a wrong order. No original file is changed.

```json
{"frames":[{"shape":[8,9],"sha256":"REPLACE_WITH_SHA256_OF_APPROVED_PIXELS"}]}
```

```sh
python -m pip install numpy==2.3.5 imageio==2.39.0 Pillow==13.0.0
python npz_frame_order_receipt.py frames.npz plan.json --plan-sha256 APPROVED_SHA256
```

Exit 0 matches, 1 source or reader differs, 2 unsupported/unavailable.
The scope is ordinary local synthetic or trusted NPZ files with canonical
keys, no object arrays, no extraction, bounded archive and expanded size.
This is not a hostile-file security scanner. Frame timing metadata,
color-space interpretation and general NumPy container formats are not
covered.

Actual native 2.37.4 and 2.39.0 write and read seven frame counts
(1,9,10,11,12,20,100) and three channel modes each. All 42 archives
have exact named-frame identity and the correct count. Twelve of the
21 reader cases in each version return the wrong order.
For 12 frames the sequence starts 0,1,10,11,2; numeric named access
preserves the independent original order in every trial.

```sh
python -B npz_frame_order_replay.py
python -B -m unittest test_npz_frame_order_receipt
```

Captured native observations: [2.37.4](npz-frame-order-2374-observed.json),
[2.39.0](npz-frame-order-2390-observed.json).
No real media or remote services used.
