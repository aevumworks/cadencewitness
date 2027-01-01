"""Detach a normal opaque animation frame before applying edits."""
from dataclasses import dataclass
import io


@dataclass(frozen=True)
class FrameSnapshot:
    frame_count: int
    frame_index: int
    format: str
    image: object


def snapshot_rgb(data: bytes, index: int) -> FrameSnapshot:
    """Capture metadata and an independently owned RGB raster from local bytes.

    Only ordinary TIFF/GIF/APNG are accepted. RGB conversion is explicit;
    alpha, precision above 8 bits, timing and original metadata are not retained.
    """
    from PIL import Image
    if not isinstance(data, bytes) or not data or len(data) > 32 * 1024 * 1024:
        raise ValueError('expected ordinary local bytes (1..32 MiB)')
    if type(index) is not int or index < 0:
        raise ValueError('index must be a nonnegative integer')
    with Image.open(io.BytesIO(data)) as im:
        if im.format not in ('TIFF', 'GIF', 'PNG'):
            raise ValueError('expected TIFF, GIF or PNG')
        if not 0 < im.width * im.height <= 16_000_000:
            raise ValueError('frame exceeds pixel budget')
        count = im.n_frames  # metadata queries must precede edits
        if not 2 <= count <= 512 or index >= count:
            raise ValueError('expected an in-range animation frame')
        im.seek(index)
        if not 0 < im.width * im.height <= 16_000_000:
            raise ValueError('selected frame exceeds pixel budget')
        if im.mode not in ('1', 'L', 'P', 'RGB') or 'transparency' in im.info:
            raise ValueError('only opaque 8-bit frames are supported')
        return FrameSnapshot(count, index, im.format, im.convert('RGB').copy())
