import time

import numpy as np
from PyQt6.QtGui import QImage

from model.image import Image
from utils.enums.skeleton_algorithm import SkeletonAlgorithm
from utils.image_service import ImageService
from utils.skeletonization import Skeletonization
from view.skeleton_dialog import SkeletonDialog


class SkeletonDialogPresenter:
    def __init__(self, model: Image, view: SkeletonDialog):
        self.model = model
        self.view = view

    def init_images(self):
        self.view.set_images(self.model.image)

    def update_original_image(self, current_image):
        self.model.image = current_image

    def apply_skeletonization(
        self, algorithm: SkeletonAlgorithm, threshold: int, light_object: bool
    ) -> tuple[QImage, float]:
        arr, width, height = ImageService.load_image_to_arr(self.model.image)

        algorithm_dict = {
            SkeletonAlgorithm.KMM: Skeletonization.kmm,
            SkeletonAlgorithm.K3M: Skeletonization.k3m,
        }

        start = time.perf_counter()
        gray = ImageService.grayscale_of_image(arr)
        binary = gray > threshold if light_object else gray <= threshold
        skeleton = algorithm_dict[algorithm](binary).astype(bool)
        elapsed_ms = (time.perf_counter() - start) * 1000

        object_value, background_value = (255, 0) if light_object else (0, 255)
        channel = np.where(skeleton, object_value, background_value).astype(np.uint8)
        new_arr = np.ascontiguousarray(ImageService.convert_to_3d_array(channel))
        new_image = QImage(
            new_arr.data, width, height, 3 * width, QImage.Format.Format_RGB888
        )
        return new_image.copy(), elapsed_ms
