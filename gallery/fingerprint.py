"""Reduce an image to a short fingerprint, so that similar images can be found.

The image is shrunk to a small grey grid, and each bit says whether a square is
brighter than the one to its right. Resizing or recompressing an image changes
few bits. Decoding uses System.Drawing, which is part of Windows.
"""

SIZE = 16
BITS = SIZE * SIZE


def fingerprint(image: bytes) -> tuple[str, int, int]:
    """Return the fingerprint with the image's width and height."""
    import clr

    clr.AddReference("System.Drawing")
    from System import Array, Byte
    from System.Drawing import Bitmap, Graphics
    from System.Drawing.Drawing2D import InterpolationMode
    from System.IO import MemoryStream

    try:
        source = Bitmap(MemoryStream(Array[Byte](image)))
    except Exception as error:  # .NET raises its own exception types here
        raise ValueError("not a readable image") from error
    width, height = source.Width, source.Height
    small = Bitmap(SIZE + 1, SIZE)
    canvas = Graphics.FromImage(small)
    try:
        canvas.InterpolationMode = InterpolationMode.HighQualityBicubic
        canvas.DrawImage(source, 0, 0, SIZE + 1, SIZE)
        value = 0
        for y in range(SIZE):
            row = [small.GetPixel(x, y).GetBrightness() for x in range(SIZE + 1)]
            for left, right in zip(row, row[1:]):
                value = value << 1 | (left > right)
    finally:
        canvas.Dispose()
        small.Dispose()
        source.Dispose()
    return f"{value:0{BITS // 4}x}", width, height


def difference(a: str, b: str) -> float:
    """The share of bits that differ: 0 for the same image, about 0.5 for unrelated ones."""
    return (int(a, 16) ^ int(b, 16)).bit_count() / BITS
