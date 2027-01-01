import io

from PIL import Image, ImageOps, UnidentifiedImageError

FULL_MAX_PX = 1280
THUMB_MAX_PX = 256
JPEG_QUALITY = 80
THUMB_QUALITY = 75

# Allows 48 MP phone photos while still rejecting decompression bombs.
Image.MAX_IMAGE_PIXELS = 60_000_000
# Largest bitmap decoded at full size (~100 MB as RGBA). JPEGs are decoded at a reduced scale,
# so this only limits formats without reduced decoding (PNG, WebP) on small Render instances.
MAX_DECODE_PIXELS = 25_000_000


def _to_jpeg(image, quality):
    buffer = io.BytesIO()
    image.save(buffer, format='JPEG', quality=quality, optimize=True, progressive=True)
    return buffer.getvalue()


def normalize_photo(content):
    """Return (full_jpeg, thumb_jpeg) or None when the bytes cannot be decoded within the memory budget."""
    try:
        with Image.open(io.BytesIO(content)) as source:
            # JPEG decoders can scale by 1/2-1/8 while decoding, avoiding a full-resolution bitmap.
            source.draft('RGB', (FULL_MAX_PX, FULL_MAX_PX))
            width, height = source.size
            if width * height > MAX_DECODE_PIXELS:
                return None
            source.load()
            image = source
            if image.mode == 'P':
                image = source.convert('RGBA')
            elif image.mode not in ('RGB', 'RGBA', 'L', 'LA'):
                image = source.convert('RGB')
            # Shrink before any other copy so transposing and converting only touch the small image.
            image.thumbnail((FULL_MAX_PX, FULL_MAX_PX), Image.LANCZOS)
            image = ImageOps.exif_transpose(image)
            if image.mode in ('RGBA', 'LA'):
                rgba = image.convert('RGBA')
                image = Image.new('RGB', rgba.size, (255, 255, 255))
                image.paste(rgba, mask=rgba.getchannel('A'))
            elif image.mode != 'RGB':
                image = image.convert('RGB')
            full = _to_jpeg(image, JPEG_QUALITY)
            image.thumbnail((THUMB_MAX_PX, THUMB_MAX_PX), Image.LANCZOS)
            return full, _to_jpeg(image, THUMB_QUALITY)
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
        return None
