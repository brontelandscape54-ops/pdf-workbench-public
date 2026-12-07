"""Four-corner perspective correction, with no enhancement or color conversion."""

from __future__ import annotations

from math import hypot
from pathlib import Path

from PIL import Image, ImageOps

Point = tuple[float, float]
Corners = tuple[Point, Point, Point, Point]  # TL, TR, BR, BL


def load_image(path: str | Path) -> Image.Image:
    """Apply EXIF display orientation once; reject modes we cannot preserve."""
    with Image.open(path) as opened:
        if opened.mode not in {"RGB", "RGBA", "L"}:
            raise ValueError(f"未対応の画像モード: {opened.mode}（RGB / RGBA / Lのみ対応）")
        image = ImageOps.exif_transpose(opened)
        image.load()
        return image


def _solve(rows: list[list[float]], values: list[float]) -> tuple[float, ...]:
    """Solve an 8x8 system with partial pivoting; no NumPy dependency."""
    a = [row[:] + [value] for row, value in zip(rows, values)]
    for col in range(8):
        pivot = max(range(col, 8), key=lambda row: abs(a[row][col]))
        if abs(a[pivot][col]) < 1e-10:
            raise ValueError("四隅から透視変換を計算できません")
        a[col], a[pivot] = a[pivot], a[col]
        factor = a[col][col]
        for j in range(col, 9):
            a[col][j] /= factor
        for row in range(8):
            if row == col:
                continue
            factor = a[row][col]
            for j in range(col, 9):
                a[row][j] -= factor * a[col][j]
    return tuple(a[row][8] for row in range(8))


def _is_convex(points: Corners) -> bool:
    crosses = []
    for i in range(4):
        ax, ay = points[i]
        bx, by = points[(i + 1) % 4]
        cx, cy = points[(i + 2) % 4]
        crosses.append((bx - ax) * (cy - by) - (by - ay) * (cx - bx))
    return all(c > 1e-5 for c in crosses) or all(c < -1e-5 for c in crosses)


def correct_perspective(image: Image.Image, corners: Corners) -> Image.Image:
    """Map the selected quadrilateral to a rectangle using bilinear pixel interpolation.

    No brightness, contrast, sharpening, grayscale conversion, or AI processing.
    Only the quadrilateral is kept. Image metadata is handled by the save step.
    """
    if image.mode not in {"RGB", "RGBA", "L"}:
        raise ValueError("未対応の画像モードです")
    if len(corners) != 4 or not _is_convex(corners):
        raise ValueError("四隅は交差しない凸四角形にしてください")
    if any(not (0 <= x <= image.width - 1 and 0 <= y <= image.height - 1) for x, y in corners):
        raise ValueError("四隅が画像の外にあります")
    tl, tr, br, bl = corners
    width = round((hypot(tr[0]-tl[0], tr[1]-tl[1]) + hypot(br[0]-bl[0], br[1]-bl[1])) / 2) + 1
    height = round((hypot(bl[0]-tl[0], bl[1]-tl[1]) + hypot(br[0]-tr[0], br[1]-tr[1])) / 2) + 1
    if width < 2 or height < 2 or width * height > 100_000_000:
        raise ValueError("出力画像の大きさが不適切です")
    destination = ((0., 0.), (float(width-1), 0.), (float(width-1), float(height-1)), (0., float(height-1)))
    rows: list[list[float]] = []
    values: list[float] = []
    for (u, v), (x, y) in zip(destination, corners):
        rows.append([u, v, 1., 0., 0., 0., -x*u, -x*v])
        values.append(x)
        rows.append([0., 0., 0., u, v, 1., -y*u, -y*v])
        values.append(y)
    coefficients = _solve(rows, values)
    return image.transform((width, height), Image.Transform.PERSPECTIVE, coefficients, resample=Image.Resampling.BILINEAR)


def save_png(image: Image.Image, output_path: str | Path, icc_profile: bytes | None) -> None:
    """Save losslessly, retaining ICC when present; intentionally omit stale EXIF."""
    kwargs = {"icc_profile": icc_profile} if icc_profile else {}
    image.save(output_path, format="PNG", **kwargs)


def save_jpeg(
    image: Image.Image, output_path: str | Path, icc_profile: bytes | None
) -> None:
    """Explicit *lossy* export: JPEG quality 95, 4:4:4, no EXIF.

    RGB and 8-bit grayscale only. Reject alpha rather than silently flatten it.
    JPEG encoding may change pixel values and color representation.
    """
    if image.mode not in {"RGB", "L"}:
        raise ValueError(
            "JPEGに透明度（アルファ）を保存できません。PNG形式を選択してください"
        )
    kwargs = {"quality": 95, "subsampling": 0, "optimize": True}
    if icc_profile:
        kwargs["icc_profile"] = icc_profile
    image.save(output_path, format="JPEG", **kwargs)
