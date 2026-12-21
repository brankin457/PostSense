import json
import math
from pathlib import Path
import tempfile
import unittest

import numpy as np
from PIL import Image, ImageFilter, ImageOps

from postsense.features.image_features import analyze_image
from postsense.features.schemas import ImageFeatures


class ImageFeatureBlurTests(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)

        size = 128
        rows, columns = np.indices((size, size))
        checkerboard = (
            ((rows // 8 + columns // 8) % 2) * 255
        ).astype(np.uint8)
        sharp = Image.fromarray(checkerboard).convert("RGB")

        self.sharp_path = self.root / "sharp.png"
        sharp.save(self.sharp_path)

        self.blurred_path = self.root / "blurred.png"
        sharp.filter(ImageFilter.GaussianBlur(radius=4)).save(
            self.blurred_path
        )

        self.grayscale_path = self.root / "grayscale.png"
        Image.fromarray(checkerboard).save(self.grayscale_path)

        self.low_detail_path = self.root / "low_detail.png"
        Image.new("RGB", (64, 64), (127, 127, 127)).save(
            self.low_detail_path
        )

        self.small_path = self.root / "small.png"
        Image.fromarray(
            np.array([[0, 255], [255, 0]], dtype=np.uint8)
        ).convert("RGB").save(self.small_path)

        self.invalid_path = self.root / "invalid.png"
        self.invalid_path.write_bytes(b"not a valid image")

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_blurred_version_scores_higher_than_sharp_version(self):
        sharp = analyze_image(self.sharp_path)
        blurred = analyze_image(self.blurred_path)

        self.assertIsNotNone(sharp.blur_score)
        self.assertIsNotNone(blurred.blur_score)
        self.assertGreater(blurred.blur_score, sharp.blur_score)

    def test_grayscale_image_is_measured_and_serializable(self):
        features = analyze_image(self.grayscale_path)

        self.assertIsNotNone(features.blur_score)
        self.assertIsNone(features.average_hue_degrees)
        self.assertTrue(math.isfinite(features.blur_score))
        json.dumps(features.model_dump(), allow_nan=False)
        ImageFeatures.model_validate(features.model_dump())

    def test_low_detail_image_has_no_blur_score(self):
        features = analyze_image(self.low_detail_path)

        self.assertIsNone(features.blur_score)
        self.assertEqual(features.contrast, 0)
        ImageFeatures.model_validate(features.model_dump())

    def test_very_small_image_has_no_blur_score(self):
        features = analyze_image(self.small_path)

        self.assertIsNone(features.blur_score)
        self.assertEqual((features.width, features.height), (2, 2))
        ImageFeatures.model_validate(features.model_dump())

    def test_invalid_image_raises_for_storage_layer_to_record(self):
        with self.assertRaises(OSError):
            analyze_image(self.invalid_path)

    def test_existing_measurements_and_schema_remain_functional(self):
        features = analyze_image(self.sharp_path)

        with Image.open(self.sharp_path) as original:
            preprocessed = ImageOps.exif_transpose(original).convert("RGB")
            preprocessed.thumbnail((512, 512))
            expected_edges = preprocessed.convert("L").filter(
                ImageFilter.FIND_EDGES
            )
            expected_sharpness = float(
                np.var(np.asarray(expected_edges, dtype=np.float32))
            )

        self.assertEqual(features.average_color_rgb, (128, 128, 128))
        self.assertGreater(len(features.dominant_colors), 0)
        self.assertEqual((features.width, features.height), (128, 128))
        self.assertAlmostEqual(features.sharpness, expected_sharpness)
        self.assertIsNotNone(features.brightness)
        self.assertIsNotNone(features.saturation)
        self.assertIsNotNone(features.contrast)
        self.assertIsNotNone(features.edge_density)
        self.assertGreaterEqual(features.blur_score, 0)
        self.assertLessEqual(features.blur_score, 1)
        self.assertTrue(math.isfinite(features.blur_score))
        ImageFeatures.model_validate(features.model_dump())
        json.dumps(features.model_dump(), allow_nan=False)


if __name__ == "__main__":
    unittest.main()
