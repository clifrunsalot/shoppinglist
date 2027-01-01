import io

from PIL import Image, ImageOps, UnidentifiedImageError

FULL_MAX_PX = 1280
THUMB_MAX_PX = 256
JPEG_QUALITY = 80
THUMB_QUALITY = 75

# Allows 48 MP phone photos while still rejecting decompression bombs.
Image.MAX_IMAGE_PIXELS = 60_000_000


def _to_jpeg(image, max_px, quality):
    copy = image.copy()
    copy.thumbnail((max_px, max_px), Image.LANCZOS)
    buffer = io.BytesIO()
    copy.save(buffer, format='JPEG', quality=quality, optimize=True, progressive=True)
    return buffer.getvalue()


def normalize_photo(content):
    """Return (full_jpeg, thumb_jpeg) or None when the bytes are not a decodable image."""
    try:
        with Image.open(io.BytesIO(content)) as source:
            source.load()
            image = ImageOps.exif_transpose(source)
            if image.mode in ('RGBA', 'LA', 'P'):
                rgba = image.convert('RGBA')
                image = Image.new('RGB', rgba.size, (255, 255, 255))
                image.paste(rgba, mask=rgba.getchannel('A'))
            elif image.mode != 'RGB':
                image = image.convert('RGB')
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
        return None
    return _to_jpeg(image, FULL_MAX_PX, JPEG_QUALITY), _to_jpeg(image, THUMB_MAX_PX, THUMB_QUALITY)
