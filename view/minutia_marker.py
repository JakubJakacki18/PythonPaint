from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap, QPolygonF

from utils.enums.minutia_type import MinutiaType

MINUTIA_STYLES: dict[MinutiaType, tuple[str, QColor]] = {
    MinutiaType.ENDING: ("Zakończenie", QColor(230, 30, 30)),
    MinutiaType.BIFURCATION: ("Rozwidlenie", QColor(0, 120, 255)),
    MinutiaType.CROSSING: ("Skrzyżowanie", QColor(200, 0, 200)),
    MinutiaType.ISOLATED: ("Punkt izolowany", QColor(255, 140, 0)),
}


def draw_marker(
    painter: QPainter, minutia_type: MinutiaType, x: float, y: float, radius: float
):
    _, color = MINUTIA_STYLES[minutia_type]
    painter.setPen(QPen(color, max(1.5, radius / 3)))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    rect = QRectF(x - radius, y - radius, 2 * radius, 2 * radius)
    match minutia_type:
        case MinutiaType.ENDING:
            painter.drawEllipse(rect)
        case MinutiaType.BIFURCATION:
            painter.drawRect(rect)
        case MinutiaType.CROSSING:
            painter.drawPolygon(
                QPolygonF(
                    [
                        QPointF(x, y - radius * 1.3),
                        QPointF(x + radius * 1.3, y),
                        QPointF(x, y + radius * 1.3),
                        QPointF(x - radius * 1.3, y),
                    ]
                )
            )
        case MinutiaType.ISOLATED:
            painter.drawPolygon(
                QPolygonF(
                    [
                        QPointF(x, y - radius * 1.2),
                        QPointF(x + radius * 1.1, y + radius * 0.8),
                        QPointF(x - radius * 1.1, y + radius * 0.8),
                    ]
                )
            )
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(color)
    painter.drawEllipse(QPointF(x, y), radius / 4, radius / 4)


def marker_icon(minutia_type: MinutiaType, size: int = 16) -> QIcon:
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    draw_marker(painter, minutia_type, size / 2, size / 2, size / 3)
    painter.end()
    return QIcon(pixmap)
