"""New tests for per-region OCR rotation (stage 1)."""
from __future__ import annotations

import json
from pathlib import Path

import fitz
import pytest

from pdf_workbench.core.models import (
    CustomSplitDirection,
    CustomSplitNode,
    PageSplitSettings,
    SplitMode,
    custom_node_at_path,
    merge_custom_leaves,
    split_custom_leaf,
)
from pdf_workbench.core.ocr_bundle import export_ocr_bundle
from pdf_workbench.core.ocr_manifest import FORMAT_VERSION, load_manifest, validate_manifest
from pdf_workbench.core.ocr_restore import restore_ocr_pdf, rotated_ownership_fractions
from pdf_workbench.core.workspace import settings_from_manifest


def settings_with_rotations(right: int, left: int, overlap: int = 0) -> PageSplitSettings:
    return PageSplitSettings(
        mode=SplitMode.CUSTOM,
        overlap_px=overlap,
        custom_root=CustomSplitNode(
            direction=CustomSplitDirection.VERTICAL,
            ratio=0.5,
            first=CustomSplitNode(rotation_degrees=right),
            second=CustomSplitNode(rotation_degrees=left),
        ),
        custom_order=[(0,), (1,)],
    )


def sample_pdf(path: Path) -> None:
    doc = fitz.open()
    page = doc.new_page(width=360, height=240)
    # Asymmetric pixels reveal accidentally flipped or transposed regions.
    page.draw_rect(fitz.Rect(10, 10, 70, 60), color=None, fill=(1, 0, 0))
    page.draw_rect(fitz.Rect(100, 140, 170, 220), color=None, fill=(0, 1, 0))
    page.draw_rect(fitz.Rect(220, 20, 290, 90), color=None, fill=(0, 0, 1))
    page.draw_rect(fitz.Rect(300, 150, 350, 230), color=None, fill=(1, 0.5, 0))
    doc.save(path)
    doc.close()


def test_model_rotation_clone_split_merge_and_validation() -> None:
    settings = settings_with_rotations(90, 0)
    copy = settings.clone().normalized()
    assert custom_node_at_path(copy.custom_root, (0,)).rotation_degrees == 90
    assert copy.custom_root.to_dict()["first"]["rotation_degrees"] == 90
    split_custom_leaf(copy.custom_root, (0,), CustomSplitDirection.HORIZONTAL)
    assert custom_node_at_path(copy.custom_root, (0, 0)).rotation_degrees == 90
    assert custom_node_at_path(copy.custom_root, (0, 1)).rotation_degrees == 90
    merge_custom_leaves(copy.custom_root, {(0, 0), (0, 1)})
    assert any(
        custom_node_at_path(copy.custom_root, path).rotation_degrees == 90
        for path in ((0,), (1,))
    )
    with pytest.raises(ValueError, match="rotation"):
        CustomSplitNode(rotation_degrees=45).normalized()
    with pytest.raises(ValueError, match="rotation"):
        CustomSplitNode(rotation_degrees=True).normalized()


@pytest.mark.parametrize("angle", [0, 90, 180, 270])
def test_rotated_ownership_coordinates_are_inside_unit_square(angle: int) -> None:
    a, b, c, d = rotated_ownership_fractions(
        (10, 20, 220, 300), (30, 60, 180, 290), angle
    )
    assert 0 <= a < c <= 1
    assert 0 <= b < d <= 1


@pytest.mark.parametrize("angle", [0, 90, 180, 270])
def test_export_restore_with_rotations_and_overlap(tmp_path: Path, angle: int) -> None:
    source = tmp_path / "source.pdf"
    sample_pdf(source)
    result = export_ocr_bundle(
        source,
        tmp_path / "bundle",
        [settings_with_rotations(angle, 270, overlap=12)],
        dpi=72,
        quality=95,
    )
    _path, manifest = load_manifest(result.bundle_dir)
    assert manifest["version"] == FORMAT_VERSION == 2
    assert [p["rotation_degrees"] for p in manifest["pieces"]] == [angle, 270]
    loaded_settings = settings_from_manifest(manifest)
    assert custom_node_at_path(loaded_settings[0].custom_root, (0,)).rotation_degrees == angle

    ocr_doc = fitz.open(result.split_pdf)
    try:
        for index, page in enumerate(ocr_doc):
            if angle in (90, 270) and index == 0:
                assert page.rect.width > page.rect.height
            page.insert_text((18, 27), f"OCRPIECE{index}", fontsize=9)
        ocr_result = tmp_path / "ocr_result.pdf"
        ocr_doc.save(ocr_result)
    finally:
        ocr_doc.close()

    restored = tmp_path / "restored.pdf"
    assert restore_ocr_pdf(result.bundle_dir, ocr_result, restored) == (1, 2)
    output = fitz.open(restored)
    original = fitz.open(source)
    try:
        page = output[0]
        assert page.rect == original[0].rect
        output_text = page.get_text("text")
        assert "OCRPIECE0" in output_text and "OCRPIECE1" in output_text
        p0 = original[0].get_pixmap(alpha=False)
        p1 = page.get_pixmap(alpha=False)
        # Avoid the two intentionally added searchable-text locations; compare
        # interiors of large original flat-color blocks. JPEG is lossy.
        for x, y in ((45, 40), (130, 180), (255, 55), (328, 192)):
            index = (y * p0.width + x) * 3
            before = p0.samples[index:index + 3]
            after = p1.samples[index:index + 3]
            assert max(abs(a - b) for a, b in zip(before, after)) <= 20
    finally:
        output.close()
        original.close()


def test_old_v1_manifest_migrates_only_in_memory(tmp_path: Path) -> None:
    source = tmp_path / "source.pdf"
    sample_pdf(source)
    result = export_ocr_bundle(
        source, tmp_path / "bundle", [settings_with_rotations(0, 0)], dpi=72
    )
    raw = json.loads(result.manifest_path.read_text(encoding="utf-8"))
    raw["version"] = 1
    for piece in raw["pieces"]:
        piece.pop("rotation_degrees")
    for leaf in (raw["source_pages"][0]["custom_layout"]["first"],
                 raw["source_pages"][0]["custom_layout"]["second"]):
        leaf.pop("rotation_degrees")
    legacy = json.dumps(raw, ensure_ascii=False, indent=2).encode("utf-8")
    result.manifest_path.write_bytes(legacy)
    _path, upgraded = load_manifest(result.bundle_dir)
    assert upgraded["version"] == 2
    assert all(p["rotation_degrees"] == 0 for p in upgraded["pieces"])
    assert result.manifest_path.read_bytes() == legacy


def test_manifest_rejects_invalid_angle(tmp_path: Path) -> None:
    source = tmp_path / "source.pdf"
    sample_pdf(source)
    result = export_ocr_bundle(source, tmp_path / "bundle", [settings_with_rotations(90, 0)], dpi=72)
    _path, manifest = load_manifest(result.bundle_dir)
    manifest["pieces"][0]["rotation_degrees"] = 45
    with pytest.raises(ValueError, match="rotation"):
        validate_manifest(manifest)
