from __future__ import annotations

from PIL import Image, ImageDraw


def draw_icon(size: int = 256) -> Image.Image:
    """Draw the app icon: a white note on a purple square."""
    scale = 4  # draw large and shrink, for smooth edges
    s = size * scale
    image = Image.new("RGBA", (s, s))
    draw = ImageDraw.Draw(image)

    def box(left, top, right, bottom):
        return [round(value * s) for value in (left, top, right, bottom)]

    draw.rounded_rectangle(box(0.04, 0.04, 0.96, 0.96), round(0.22 * s), "#7a4df0")
    draw.ellipse(box(0.22, 0.60, 0.44, 0.78), "white")
    draw.ellipse(box(0.54, 0.54, 0.76, 0.72), "white")
    draw.rectangle(box(0.37, 0.28, 0.44, 0.69), "white")
    draw.rectangle(box(0.69, 0.22, 0.76, 0.63), "white")
    draw.polygon([(round(x * s), round(y * s)) for x, y in
                  ((0.37, 0.28), (0.76, 0.20), (0.76, 0.34), (0.37, 0.42))], "white")
    return image.resize((size, size), Image.LANCZOS)
