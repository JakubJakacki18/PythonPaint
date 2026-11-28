import os

import numpy as np
from PyQt6 import QtWidgets, QtGui, uic
from PyQt6.QtGui import QImage

from model.colorfill import ColorFill
from utils.enums.tools import Tools
from view.pyqt_generated.main_window_ui import Ui_MainWindow


class View(QtWidgets.QMainWindow, Ui_MainWindow):
    def __init__(self, presenter):
        super().__init__()
        self.setupUi(self)
        self.presenter = presenter
        self.canvasPlaceholder.presenter = presenter

        self.drawPanel = uic.loadUi("view/pyqt_views/draw_panel_main_window.ui")
        self.selectPanel = uic.loadUi("view/pyqt_views/select_panel_main_window.ui")
        self.currentPanel = None

        self.action_that_requires_image = (
            self.actionFilters,
            self.actionRgbTransformation,
            self.actionBinarization,
            self.actionHistogram,
            self.actionMorph,
            self.actionSkeletonization,
            self.actionColorArea,
        )

        self.toggle_photo_edit_options_enabled(False)
        self.toggle_secondary_bar_frame(self.drawPanel)
        self.navFrame.setFixedHeight(self.navFrame.sizeHint().height())
        self.toggle_secondary_bar_frame(None)

        self.drawButton.clicked.connect(
            lambda: self.toggle_secondary_bar_frame(self.drawPanel)
        )
        self.selectButton.clicked.connect(lambda: self.toggle_select_button())

        self.selectPanel.scaleButton.clicked.connect(
            lambda: presenter.set_tool(Tools.SCALE)
        )
        self.selectPanel.moveButton.clicked.connect(
            lambda: presenter.set_tool(Tools.MOVE)
        )
        self.textButton.clicked.connect(lambda: self.toggle_text_button())
        self.fillButton.clicked.connect(lambda: self.toggle_fill_button())

        self.drawPanel.freeDrawButton.clicked.connect(
            lambda: presenter.set_tool(Tools.FREE_DRAW)
        )
        self.drawPanel.lineDrawButton.clicked.connect(
            lambda: presenter.set_tool(Tools.LINE)
        )
        self.drawPanel.triangleDrawButton.clicked.connect(
            lambda: presenter.set_tool(Tools.TRIANGLE)
        )
        self.drawPanel.ellipseDrawButton.clicked.connect(
            lambda: presenter.set_tool(Tools.ELLIPSE)
        )
        self.drawPanel.rectangleDrawButton.clicked.connect(
            lambda: presenter.set_tool(Tools.RECTANGLE)
        )
        self.fillButton.clicked.connect(lambda: presenter.set_tool(Tools.FILL))

        # PLIK
        self.actionSave.triggered.connect(lambda: self.save_file())
        self.actionOpen.triggered.connect(lambda: self.open_file())
        self.actionClose.triggered.connect(lambda: presenter.close())
        self.actionExport.triggered.connect(lambda: self.export_file_as())
        self.actionImport.triggered.connect(lambda: self.import_file())

        # EDYTUJ
        self.actionFilters.triggered.connect(presenter.filter_image)
        self.actionRgbTransformation.triggered.connect(
            presenter.rgb_transformation_image
        )
        self.actionBinarization.triggered.connect(presenter.binarize_image)
        self.actionMorph.triggered.connect(presenter.morph_image)
        self.actionSkeletonization.triggered.connect(presenter.skeletonize_image)

        # ZAAWANSOWANE RYSOWANIE
        self.actionDrawBezierCurve.triggered.connect(presenter.draw_bezier_curve)
        self.actionDrawPolygon.triggered.connect(presenter.draw_polygon)

        self.colorButton.clicked.connect(presenter.set_color)
        self.set_color_button(0, 0, 0)

        # ANALIZUJ
        self.actionHistogram.triggered.connect(presenter.histogram_image)
        self.actionColorArea.triggered.connect(presenter.pixel_analysis_image)
        self.actionMinutiae.triggered.connect(presenter.minutiae_image)

    def refresh(self):
        self.canvasPlaceholder.update()

    def toggle_secondary_bar_frame(self, panel):
        layout = self.secondaryBarFrame.layout()
        if self.currentPanel is not None:
            layout.removeWidget(self.currentPanel)
            self.currentPanel.setParent(None)
        if panel:
            layout.addWidget(panel)
            self.currentPanel = panel

    def toggle_text_button(self):
        self.toggle_secondary_bar_frame(None)
        self.presenter.set_tool(Tools.TEXT)

    def toggle_select_button(self):
        self.toggle_secondary_bar_frame(self.selectPanel)
        self.presenter.set_tool(Tools.SELECT)

    def save_file(self):
        filename, selected_filter = QtWidgets.QFileDialog.getSaveFileName(
            self,
            "Zapisz rysunek jako obraz",
            "",
            "PNG (*.png);;JPEG (*.jpg);;BMP (*.bmp)",
        )
        if not filename:
            return
        base, ext = os.path.splitext(filename)
        if not ext:
            if "png" in selected_filter.lower():
                filename += ".png"
            elif "jpg" in selected_filter.lower():
                filename += ".jpg"
            elif "bmp" in selected_filter.lower():
                filename += ".bmp"
        self.presenter.save_canvas(filename)

    def save_pixmap(self, filename: str):
        pixmap = QtGui.QPixmap(self.canvasPlaceholder.size())
        self.canvasPlaceholder.render(pixmap)
        pixmap.save(filename)

    def get_extracted_data_from_pixmap(self):
        pixmap = QtGui.QPixmap(self.canvasPlaceholder.size())
        self.canvasPlaceholder.render(pixmap)
        image = pixmap.toImage().convertToFormat(QtGui.QImage.Format.Format_RGB888)

        width = image.width()
        height = image.height()
        bytes_per_line = image.bytesPerLine()

        ptr = image.bits()
        ptr.setsize(bytes_per_line * height)

        buffer = np.frombuffer(ptr, dtype=np.uint8).reshape((height, bytes_per_line))

        if image.format() in (
            QtGui.QImage.Format.Format_RGB888,
            QtGui.QImage.Format.Format_BGR888,
        ):
            channels = 3
            arr = (
                buffer[:, : width * channels].reshape((height, width, channels)).copy()
            )
        else:
            raise ValueError(f"Invalid pixmap format: {image.format()}")
        max_value = 255

        return arr, max_value

    def set_color_button(self, r: int, g: int, b: int):
        q_color = QtGui.QColor(r, g, b)
        self.colorButton.setStyleSheet(f"background-color: {q_color.name()};")

    def export_file_as(self):
        filename, selected_filter = QtWidgets.QFileDialog.getSaveFileName(
            self,
            "Eksportuj rysunek jako",
            "",
            "PPM text(*.ppm);;PBM text(*.pbm);;PGM text(*.pgm);;PPM binary(*.ppm);;PBM binary(*.pbm);;PGM binary(*.pgm)",
        )
        if not filename:
            return
        self.presenter.export_file(filename, selected_filter)

    def import_file(self):
        filename, _ = QtWidgets.QFileDialog.getOpenFileName(
            self, "Importuj rysunek jako", "", "PPM (*.ppm);;PBM (*.pbm);;PGM (*.pgm)"
        )
        self.presenter.import_file(filename)

    def open_file(self):
        filename, _ = QtWidgets.QFileDialog.getOpenFileName(self, "Otwórz obraz", "")
        self.presenter.open_file(filename)

    def draw_image(self, pixels, width, height, max_rgb_value):
        image = QImage(pixels, width, height, 3 * width, QImage.Format.Format_RGB888)
        self.presenter.add_image(image)
        # self.canvasPlaceholder.set_image(image)

    def toggle_photo_edit_options_enabled(self, is_enabled: bool):
        for action_button in self.action_that_requires_image:
            action_button.setEnabled(is_enabled)

    def toggle_fill_button(self):
        self.colorOptionsWidget.setEnabled(True)

    def get_color_fill_model(self) -> tuple[int, int, bool]:
        return (
            self.colorFillTolerationValueSpinBox.value(),
            self.colorFillPixelCountSpinBox.value(),
            self.colorFillGlobalCheckBox.isChecked(),
        )
