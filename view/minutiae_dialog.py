from PyQt6.QtCore import QEvent, Qt, QTimer
from PyQt6.QtGui import QImage, QPixmap
from PyQt6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QHeaderView,
    QMessageBox,
    QSizePolicy,
    QTableWidgetItem,
)

from utils.enums.binary_operation import BinaryOperation
from utils.enums.minutia_type import MinutiaType
from utils.fingerprint_service import ExtractionParameters
from view.minutia_marker import MINUTIA_STYLES, marker_icon
from view.pyqt_generated.minutiae_dialog_ui import Ui_MinutiaeDialog


class MinutiaeDialog(QDialog, Ui_MinutiaeDialog):
    BINARIZATION_METHODS = (BinaryOperation.OTSU, BinaryOperation.SAUVOLA)
    POLARITIES = (None, False, True)

    def __init__(self, presenter, parent=None):
        super().__init__(parent)
        self.setupUi(self)
        self.presenter = presenter
        self.image_labels = (self.firstImageLabel, self.secondImageLabel)
        self.name_labels = (self.firstNameLabel, self.secondNameLabel)
        self.pixmaps: list[QPixmap | None] = [None, None]

        for label in self.image_labels:
            label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
            label.setMinimumSize(200, 200)
            label.installEventFilter(self)

        self.buttonBox.button(QDialogButtonBox.StandardButton.Close).setText("Zamknij")
        self.firstLoadButton.clicked.connect(lambda: self.choose_image(0))
        self.secondLoadButton.clicked.connect(lambda: self.choose_image(1))

        self.binarizationComboBox.currentIndexChanged.connect(
            self.on_parameters_changed
        )
        self.polarityComboBox.currentIndexChanged.connect(self.on_parameters_changed)
        self.spurLengthSpinBox.valueChanged.connect(self.on_parameters_changed)
        self.minDistanceSpinBox.valueChanged.connect(self.on_parameters_changed)
        self.borderMarginSpinBox.valueChanged.connect(self.on_parameters_changed)
        self.showSkeletonCheckBox.toggled.connect(lambda: self.presenter.redraw())

        self._init_counts_table()

    def _init_counts_table(self):
        self.row_types: list[MinutiaType | None] = list(MINUTIA_STYLES) + [None]
        self.countsTable.setColumnCount(3)
        self.countsTable.setRowCount(len(self.row_types))
        self.countsTable.setHorizontalHeaderLabels(["Odcisk 1", "Odcisk 2", "Różnica"])
        for row, minutia_type in enumerate(self.row_types):
            if minutia_type is None:
                header = QTableWidgetItem("Suma")
            else:
                name, _ = MINUTIA_STYLES[minutia_type]
                header = QTableWidgetItem(marker_icon(minutia_type), name)
            self.countsTable.setVerticalHeaderItem(row, header)
        self.countsTable.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        self.countsTable.verticalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.ResizeToContents
        )
        self.set_counts([None, None])

    def showEvent(self, event):
        super().showEvent(event)
        QTimer.singleShot(0, self.presenter.init_images)

    def eventFilter(self, watched, event):
        if event.type() == QEvent.Type.Resize and watched in self.image_labels:
            self._show_pixmap(self.image_labels.index(watched))
        return super().eventFilter(watched, event)

    def choose_image(self, index: int):
        filename, _ = QFileDialog.getOpenFileName(
            self,
            f"Wczytaj odcisk {index + 1}",
            "",
            "Obrazy (*.png *.jpg *.jpeg *.bmp *.tif *.tiff *.pgm *.ppm *.pbm);;"
            "Wszystkie pliki (*)",
        )
        if filename:
            self.presenter.load_image(index, filename)

    def show_error(self, message: str):
        QMessageBox.warning(self, "Błąd", message)

    def on_parameters_changed(self):
        self.presenter.recalculate()

    def get_parameters(self) -> ExtractionParameters:
        return ExtractionParameters(
            binarization=self.BINARIZATION_METHODS[
                self.binarizationComboBox.currentIndex()
            ],
            light_ridges=self.POLARITIES[self.polarityComboBox.currentIndex()],
            spur_length=self.spurLengthSpinBox.value(),
            min_distance=self.minDistanceSpinBox.value(),
            border_margin=self.borderMarginSpinBox.value(),
        )

    def is_skeleton_shown(self) -> bool:
        return self.showSkeletonCheckBox.isChecked()

    def set_image_name(self, index: int, name: str):
        self.name_labels[index].setText(name)
        self.name_labels[index].setToolTip(name)

    def set_image(self, index: int, image: QImage):
        self.pixmaps[index] = QPixmap.fromImage(image)
        self._show_pixmap(index)

    def _show_pixmap(self, index: int):
        pixmap = self.pixmaps[index]
        if pixmap is None:
            return
        label = self.image_labels[index]
        label.setPixmap(
            pixmap.scaled(
                label.size(),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        )

    def set_counts(self, counts: list[dict[MinutiaType, int] | None]):
        for row, minutia_type in enumerate(self.row_types):
            values = [
                (
                    None
                    if image_counts is None
                    else (
                        sum(image_counts.values())
                        if minutia_type is None
                        else image_counts[minutia_type]
                    )
                )
                for image_counts in counts
            ]
            if None in values:
                difference = None
            else:
                difference = abs(values[0] - values[1])
            for column, value in enumerate(values + [difference]):
                item = QTableWidgetItem("—" if value is None else str(value))
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                if minutia_type is None:
                    font = item.font()
                    font.setBold(True)
                    item.setFont(font)
                self.countsTable.setItem(row, column, item)
