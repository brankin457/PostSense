
from pathlib import Path
import math

import numpy as np
from PIL import Image, ImageFilter, ImageOps

from postsense.features.schemas import ImageFeatures


BLUR_SCORE_REFERENCE_VARIANCE = 0.001
MIN_BLUR_LAPLACIAN_VARIANCE = 1e-8


def _estimate_blur_score(gray: np.ndarray) -> float | None:
    """Return an inverse Laplacian-variance blur proxy in the range [0, 1].

    Grayscale values are normalized to [0, 1]. The four-neighbor Laplacian
    variance is mapped as 0.001 / (0.001 + variance), so higher values
    indicate more blur. The reference scale is heuristic, not calibrated
    across image types. Return None when dimensions or detail are insufficient.
    """

    if min(gray.shape) < 3:
        return None

    normalized = gray.astype(np.float64) / 255
    center = normalized[1:-1, 1:-1]
    laplacian = (
        normalized[:-2, 1:-1]
        + normalized[2:, 1:-1]
        + normalized[1:-1, :-2]
        + normalized[1:-1, 2:]
        - 4 * center
    )
    variance = float(np.var(laplacian))

    if (
        not math.isfinite(variance)
        or variance <= MIN_BLUR_LAPLACIAN_VARIANCE
    ):
        return None

    return float(
        BLUR_SCORE_REFERENCE_VARIANCE
        / (BLUR_SCORE_REFERENCE_VARIANCE + variance)
    )


def analyze_image(image_path: str | Path) -> ImageFeatures:
    """
    Extract deterministic image measurements.

    Sharpness is an edge-variation proxy, not a calibrated
    optical sharpness measurement. Blur score is an inverse
    Laplacian-variance proxy: higher values indicate more blur.
    It is texture-dependent, not a universal quality score, and
    is unknown when the image has too little measurable detail.
    """

    image_path = Path(image_path)

    with Image.open(image_path) as original:

        original = ImageOps.exif_transpose(original).convert("RGB")

        width, height = original.size

        image = original.copy()
        image.thumbnail((512, 512))

        rgb = np.asarray(image, dtype=np.float32)

        # -----------------------------------------
        # 1. Average RGB
        # -----------------------------------------

        average = rgb.reshape(-1, 3).mean(axis=0)

        average_rgb = tuple(
            int(round(value)) for value in average
        )

        red, green, blue = average_rgb

        # -----------------------------------------
        # 2. Brightness and contrast
        # -----------------------------------------

        gray = np.asarray(
            image.convert("L"),
            dtype=np.float32
        )

        brightness = float(gray.mean() / 255)

        contrast = float(
            min(gray.std() / 128, 1.0)
        )

        # -----------------------------------------
        # 3. Saturation and average hue
        # -----------------------------------------

        hsv = np.asarray(
            image.convert("HSV"),
            dtype=np.float32
        )

        saturation = float(
            hsv[:, :, 1].mean() / 255
        )

        hue_values = hsv[:, :, 0].reshape(-1)

        # Hue is circular, so calculate a circular mean.
        hue_radians = hue_values * (2 * math.pi / 256)

        sin_mean = np.sin(hue_radians).mean()
        cos_mean = np.cos(hue_radians).mean()

        average_hue_degrees = (
            math.degrees(math.atan2(sin_mean, cos_mean)) % 360
        )

        # Hue is not meaningful for nearly grayscale images.
        if saturation < 0.01:
            average_hue_degrees = None

        # -----------------------------------------
        # 4. Dominant colors and color diversity
        # -----------------------------------------

        quantized = image.quantize(
            colors=5,
            method=Image.Quantize.MEDIANCUT
        )

        palette = quantized.getpalette()

        color_counts = quantized.getcolors(
            maxcolors=512 * 512
        )

        dominant_colors = []
        color_diversity = None

        if color_counts and palette:

            color_counts.sort(
                key=lambda item: item[0],
                reverse=True
            )

            counts = np.array(
                [count for count, _ in color_counts],
                dtype=np.float64
            )

            probabilities = counts / counts.sum()

            entropy = -np.sum(
                probabilities * np.log(probabilities)
            )

            maximum_entropy = math.log(5)

            color_diversity = float(
                min(entropy / maximum_entropy, 1.0)
            )

            for count, color_index in color_counts[:5]:

                palette_index = color_index * 3

                r = palette[palette_index]
                g = palette[palette_index + 1]
                b = palette[palette_index + 2]

                dominant_colors.append(
                    f"#{r:02X}{g:02X}{b:02X}"
                )

        # -----------------------------------------
        # 5. Approximate color temperature
        # -----------------------------------------

        temperature_difference = red - blue

        if temperature_difference > 8:
            color_temperature = "warm"
        elif temperature_difference < -8:
            color_temperature = "cool"
        else:
            color_temperature = "neutral"

        # -----------------------------------------
        # 6. Highlights and shadows
        # -----------------------------------------

        highlight_percentage = float(
            np.mean(gray >= 230) * 100
        )

        shadow_percentage = float(
            np.mean(gray <= 25) * 100
        )

        # -----------------------------------------
        # 7. Edge and sharpness measurements
        # -----------------------------------------

        edges = image.convert("L").filter(
            ImageFilter.FIND_EDGES
        )

        edge_array = np.asarray(
            edges,
            dtype=np.float32
        )

        edge_density = float(
            np.mean(edge_array > 30)
        )

        # This is an edge-variation proxy, not a calibrated
        # sharpness score.
        sharpness = float(np.var(edge_array))

        blur_score = _estimate_blur_score(gray)

        # -----------------------------------------
        # 8. Dimensions and orientation
        # -----------------------------------------

        aspect_ratio = width / height

        if abs(aspect_ratio - 1) < 0.02:
            orientation = "square"
        elif aspect_ratio > 1:
            orientation = "landscape"
        else:
            orientation = "portrait"

        # -----------------------------------------
        # 9. Return validated measurements
        # -----------------------------------------

        return ImageFeatures(
            average_color_rgb=average_rgb,
            brightness=brightness,
            saturation=saturation,
            contrast=contrast,
            dominant_colors=dominant_colors,
            color_temperature=color_temperature,
            average_hue_degrees=average_hue_degrees,
            color_diversity=color_diversity,
            highlight_percentage=highlight_percentage,
            shadow_percentage=shadow_percentage,
            width=width,
            height=height,
            aspect_ratio=aspect_ratio,
            orientation=orientation,
            sharpness=sharpness,
            blur_score=blur_score,
            edge_density=edge_density
        )
