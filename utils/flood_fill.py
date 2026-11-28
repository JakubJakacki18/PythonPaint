from collections import deque

from PyQt6.QtGui import QColor, QImage, QPainter

from utils.draw_map import DRAW_MAP


def _colors_match(a: QColor, b: QColor, tolerance: int) -> bool:
    return (
        abs(a.red() - b.red()) <= tolerance
        and abs(a.green() - b.green()) <= tolerance
        and abs(a.blue() - b.blue()) <= tolerance
    )


def build_composite(background: QImage, shapes) -> QImage:
    """Tło + kształty — to, co widać na canvasie."""
    composite = background.copy()
    painter = QPainter(composite)
    for shape in shapes:
        render_func = DRAW_MAP.get(type(shape))
        if render_func is None:
            continue
        render_func(painter, shape.pen, shape)
    painter.end()
    return composite


def fill_image(
    image: QImage,
    x: int,
    y: int,
    fill_color: tuple[int, int, int],
    *,
    visible: QImage | None = None,
    is_global: bool = False,
    tolerance: int = 0,
    max_pixels: int = 0,
) -> None:
    """
    Wypełnia piksele na `image` (in-place).

    Jeśli podano `visible` (złożenie tła + kształtów), kolor startowy i bariery
    biorą się z widoku, a zapis idzie tylko do `image` (tło).
    """
    if not (0 <= x < image.width() and 0 <= y < image.height()):
        return

    source = visible if visible is not None else image
    if source.width() != image.width() or source.height() != image.height():
        raise ValueError("visible i image muszą mieć ten sam rozmiar")

    target = QColor(*fill_color)
    seed = source.pixelColor(x, y)

    if _colors_match(seed, target, 0):
        return

    limit = max_pixels if max_pixels > 0 else None

    if is_global:
        for py in range(image.height()):
            for px in range(image.width()):
                if _colors_match(source.pixelColor(px, py), seed, tolerance):
                    image.setPixelColor(px, py, target)
        return

    painted = 0
    queue = deque([(x, y)])
    visited: set[tuple[int, int]] = set()

    while queue:
        px, py = queue.popleft()
        if (px, py) in visited:
            continue
        visited.add((px, py))

        if not (0 <= px < image.width() and 0 <= py < image.height()):
            continue
        if not _colors_match(source.pixelColor(px, py), seed, tolerance):
            continue

        image.setPixelColor(px, py, target)
        painted += 1
        if limit is not None and painted >= limit:
            return

        queue.append((px, py + 1))
        queue.append((px + 1, py))
        queue.append((px, py - 1))
        queue.append((px - 1, py))
