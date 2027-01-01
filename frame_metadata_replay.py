"""Local ordinary Pillow animation edit/metadata ordering study."""
import hashlib
import io
import json
from PIL import Image, ImageDraw, __version__
from frame_metadata_snapshot import snapshot_rgb


def digest(im):
    return hashlib.sha256(im.convert('RGB').tobytes()).hexdigest()


def source(fmt, count):
    frames = [Image.new('RGB', (13, 11), (20+i*30, 40+i*20, 60+i*15)) for i in range(count)]
    for i, im in enumerate(frames):
        ImageDraw.Draw(im).rectangle((i, 2, i+3, 5), fill=(235, 210, 180))
    buf = io.BytesIO()
    frames[0].save(buf, fmt, save_all=True, append_images=frames[1:])
    return buf.getvalue()


def recolor(im):
    # GIF first frame may be indexed; use an existing palette colour.
    fill = im.getpixel((0, 0))
    im.paste(fill, (0, 0, 13, 11))


def edit_owned(data, index, prop):
    snapshot = snapshot_rgb(data, index)
    owned = snapshot.image
    before = digest(owned)
    recolor(owned)
    edited = digest(owned)
    assert before != edited
    with Image.open(io.BytesIO(data)) as original:
        meta = getattr(original, prop)
        assert original.n_frames == snapshot.frame_count
        original.seek(index)
        assert digest(original) == before
    assert digest(owned) == edited
    # Independently reopen the real delivered PNG after the source closes.
    png = io.BytesIO()
    owned.save(png, 'PNG')
    with Image.open(io.BytesIO(png.getvalue())) as delivered:
        assert digest(delivered) == edited
    return meta, owned


def study():
    rows = []
    for fmt in ('TIFF', 'GIF', 'PNG'):
        for count in (2, 3, 5):
            data = source(fmt, count)
            for index in (0, count-1):
                for prop in ('n_frames', 'is_animated'):
                    with Image.open(io.BytesIO(data)) as im:
                        im.seek(index)
                        before = digest(im)
                        recolor(im)
                        edited = digest(im)
                        assert before != edited
                        meta = getattr(im, prop)
                        actual = digest(im)
                        assert meta == (count if prop == 'n_frames' else True)
                        assert im.tell() == index
                    control_meta, owned = edit_owned(data, index, prop)
                    assert control_meta == meta and digest(owned) == edited
                    rows.append(dict(format=fmt,count=count,index=index,property=prop,
                                     before=before,edited=edited,actual=actual,
                                     owned=digest(owned),lost=actual != edited))
    return dict(pillow=__version__, rows=rows, native_changed=sum(r['lost'] for r in rows))


if __name__ == '__main__':
    print(json.dumps(study(), separators=(",", ":"), sort_keys=True))
