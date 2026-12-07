from PIL import Image
from pathlib import Path
import pytest

from pdf_workbench.core.perspective import correct_perspective, save_jpeg, save_png


def test_identity_preserves_pixels():
    image = Image.new("RGB", (15, 13))
    image.putpixel((5, 7), (30, 100, 250))
    corrected = correct_perspective(image, ((0, 0), (14, 0), (14, 12), (0, 12)))
    assert corrected.size == image.size
    assert corrected.tobytes() == image.tobytes()


def test_trapezoid_is_corrected_without_color_conversion():
    image = Image.new("RGBA", (40, 40), (100, 50, 20, 255))
    corrected = correct_perspective(image, ((10, 5), (25, 5), (35, 30), (3, 30)))
    assert corrected.mode == "RGBA"
    assert corrected.width > 10
    assert corrected.height > 10
    assert corrected.getpixel((10, 10)) == (100, 50, 20, 255)


def test_self_intersecting_corners_are_rejected():
    image = Image.new("RGB", (20, 20))
    with pytest.raises(ValueError, match="凸四角形"):
        correct_perspective(image, ((0, 0), (19, 19), (19, 0), (0, 19)))


def test_jpeg_export_is_opt_in_and_keeps_rgb_and_icc(tmp_path: Path):
    image = Image.new("RGB", (48, 32), (18, 99, 160))
    output = tmp_path / "corrected.jpg"
    icc = b"test_profile_payload"
    save_jpeg(image, output, icc)
    with Image.open(output) as saved:
        assert saved.format == "JPEG"
        assert saved.size == image.size
        assert saved.mode == "RGB"
        assert saved.info.get("icc_profile") == icc
        assert "exif" not in saved.info


def test_jpeg_rejects_alpha_instead_of_dropping_it(tmp_path: Path):
    output = tmp_path / "should_not_exist.jpg"
    with pytest.raises(ValueError, match="透明度"):
        save_jpeg(Image.new("RGBA", (10, 10)), output, None)
    assert not output.exists()


def test_png_still_keeps_exact_pixels(tmp_path: Path):
    image = Image.new("RGB", (32, 32), (10, 140, 190))
    output = tmp_path / "corrected.png"
    save_png(image, output, None)
    with Image.open(output) as saved:
        assert saved.tobytes() == image.tobytes()
