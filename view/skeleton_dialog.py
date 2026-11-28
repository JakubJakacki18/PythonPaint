from functools import partial

from PyQt6 import uic
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import QDialog, QDialogButtonBox

from utils.enums.skeleton_algorithm import SkeletonAlgorithm
from view.pyqt_generated.skeleton_dialog_ui import Ui_SkeletonDialog


class SkeletonDialog(QDialog, Ui_SkeletonDialog):
    def __init__(self, presenter, parent=None):
        super().__init__(parent)
        self.setupUi(self)
        self.presenter = presenter
        self.imagePreviewWidget = uic.loadUi("view/pyqt_views/image_preview_widget.ui")
        self.imageFrame.layout().addWidget(self.imagePreviewWidget)
        self.current_image = None
        self.current_algorithm = None
        self.radio_buttons = {
            self.kmmButton: SkeletonAlgorithm.KMM,
            self.k3mButton: SkeletonAlgorithm.K3M,
        }

        self.buttonBox.button(QDialogButtonBox.StandardButton.Apply).clicked.connect(
            self.update_original_image
        )
        for radio_button, algorithm in self.radio_buttons.items():
            radio_button.clicked.connect(
                partial(self.on_radio_button_clicked, algorithm)
            )
        self.thresholdSpinBox.valueChanged.connect(self.recalculate)
        self.lightObjectCheckBox.toggled.connect(self.recalculate)

    def set_images(self, image):
        self.current_image = image
        pixmap = QPixmap.fromImage(image)
        self.imagePreviewWidget.editedImage.setPixmap(pixmap)
        self.imagePreviewWidget.originalImage.setPixmap(pixmap)

    def on_radio_button_clicked(self, algorithm: SkeletonAlgorithm):
        self.current_algorithm = algorithm
        self.recalculate()

    def recalculate(self):
        if self.current_algorithm is None:
            return
        new_image, elapsed_ms = self.presenter.apply_skeletonization(
            self.current_algorithm,
            self.thresholdSpinBox.value(),
            self.lightObjectCheckBox.isChecked(),
        )
        self.timeLabel.setText(f"Czas: {elapsed_ms:.1f} ms")
        self.update_edited_image(new_image)

    def update_edited_image(self, new_image):
        self.current_image = new_image
        self.imagePreviewWidget.editedImage.setPixmap(QPixmap.fromImage(new_image))

    def update_original_image(self):
        self.presenter.update_original_image(self.current_image)
        pixmap = QPixmap.fromImage(self.current_image)
        self.imagePreviewWidget.originalImage.setPixmap(pixmap)
