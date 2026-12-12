"""Preprocess image pixels for downstream visual recognition.

Responsibility: Convert images to grayscale, enhance contrast, and binarize pixels.
Version: v1.00
Python: 3.13.17+
"""

import logging
from pathlib import Path

from PIL import Image, ImageEnhance


logger = logging.getLogger(__name__)


class ImagePreprocessor:
    """Apply non-destructive image preprocessing operations."""

    def _copy_image(self, image: Image.Image | Path) -> Image.Image:
        """Return an independent image copy from an image object or file path."""
        if isinstance(image, Image.Image):
            return image.copy()
        if isinstance(image, Path):
            try:
                with Image.open(image) as opened_image:
                    return opened_image.copy()
            except OSError:
                logger.exception("Unable to read image: %s", image)
                raise
        raise TypeError("image must be a PIL Image or pathlib.Path")

    def to_grayscale(self, image: Image.Image | Path) -> Image.Image:
        """Return a grayscale copy of the supplied image."""
        return self._copy_image(image).convert("L")

    def enhance_contrast(self, image: Image.Image | Path) -> Image.Image:
        """Return a copy with contrast increased by a factor of two."""
        copied_image = self._copy_image(image)
        return ImageEnhance.Contrast(copied_image).enhance(2.0)

    def binarize(
        self,
        image: Image.Image | Path,
        threshold: int = 128,
    ) -> Image.Image:
        """Return a grayscale copy thresholded to black and white pixels."""
        if isinstance(threshold, bool) or not isinstance(threshold, int):
            raise TypeError("threshold must be an integer")
        if not 0 <= threshold <= 255:
            raise ValueError("threshold must be between 0 and 255")

        grayscale = self.to_grayscale(image)
        return grayscale.point(
            lambda pixel: 255 if pixel >= threshold else 0,
            mode="L",
        )
