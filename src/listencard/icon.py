from __future__ import annotations

from PIL import Image, ImageDraw


def draw_icon(size: int = 256) -> Image.Image:
    """Draw the app icon: white headphones on a purple square."""
    scale = 4  # draw large and shrink, for smooth edges
    s = size * scale
    image = Image.new("RGBA", (s, s))
    draw = ImageDraw.Draw(image)

    def box(left, top, right, bottom):
        return [round(value * s) for value in (left, top, right, bottom)]

    draw.rounded_rectangle(box(0.04, 0.04, 0.96, 0.96), round(0.22 * s), "#7a4df0")
    # The band: half a ring, with a straight end down to each ear.
    draw.arc(box(0.20, 0.20, 0.80, 0.80), 180, 360, "white", round(0.07 * s))
    draw.rectangle(box(0.20, 0.49, 0.27, 0.62), "white")
    draw.rectangle(box(0.73, 0.49, 0.80, 0.62), "white")
    draw.rounded_rectangle(box(0.20, 0.52, 0.37, 0.79), round(0.06 * s), "white")
    draw.rounded_rectangle(box(0.63, 0.52, 0.80, 0.79), round(0.06 * s), "white")
    return image.resize((size, size), Image.LANCZOS)
