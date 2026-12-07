# PDF Workbench

[日本語](README.md) | **English**

For an illustrated walkthrough and a two-page sample PDF, see the [Japanese quick start](docs/QUICK_START_JA.md). For project origins and design decisions, see the [development background (Japanese)](docs/DEVELOPMENT_BACKGROUND_JA.md).

A desktop GUI for preparing PDF pages for external OCR, then restoring a searchable OCR-result PDF to the source page layout. PDF Workbench handles the **split / restore** steps, not OCR itself.

## Changes in v0.2.0

Reversible per-piece OCR rotation, split-PDF identity metadata, and a separate image perspective-correction tool have been added. Manifest is v2; workspace remains v1. On December 7, 2026, a fresh public candidate installation on macOS launched successfully and passed all 138 automated tests after the version-display correction. See [Running the tests](#running-the-tests) for the verification scope.

## What the current GUI does

- Open a PDF, browse page thumbnails, and configure each page independently.
- With the central preview focused, press **⌘A** (Ctrl+A on Windows/Linux) to select all regions on the displayed page. Press Esc to collapse a multi-region selection; selecting alone does not change the layout.
- Start new pages with **Custom split / one region**. Split a selected region horizontally or vertically, drag a red divider, delete a divider or merge eligible rectangular selections, and adjust the OCR output order.
- Use **頁全体を4分割** and **分割なし（1領域）** as quick presets; continue editing the resulting Custom layout. The old standalone `No split`, `Horizontal 2 split`, and `4 split` editor modes are no longer shown.
- Set OCR-only rotation (0°, 90° clockwise, 180°, or 90° counterclockwise) on selected pieces. The rotation is recorded and reversed during restoration. Orange indicators and angle labels identify rotated pieces without changing the original PDF.
- Manually apply the current layout to specified pages, selected thumbnails, or all pages. A page lock excludes other pages from bulk replacement without preventing direct edits on the currently displayed page.
- Select multiple thumbnails with ⌘-click / Shift-click. After a manual edit is completed in the central preview, its resulting layout is copied to the selected, unlocked pages **when the displayed page is also selected**. Merely selecting thumbnails or navigating does not change layouts. A grouped manual change can be undone/redone together.
- Use the separate **自動分割** tab to look for whitespace divisions in the selected region, current page, specified page range, or selected pages. Automatic batch processing analyzes each target page separately rather than copying the preview layout. Sensitivity, maximum regions, and optional balancing are adjustable; manual inspection and correction remain important.
- Export an OCR Bundle, resume editing from an existing Bundle, or update that Bundle after further adjustments. Restore an externally OCRed, searchable PDF to the original page dimensions and region positions.

The original PDF is not modified by opening, editing, or exporting it.

## Requirements and setup (macOS and Windows)

Python 3.10 or later, Git, and compatible versions of PyMuPDF, Pillow, and PySide6 are required.

**Verified: v0.2.0 on macOS (Apple Silicon); previous v0.1.0 on macOS (Apple Silicon) and Windows 10 x64 (Boot Camp). The new features on Windows and Linux remain unverified.** On September 26, 2026, the Windows PowerShell setup below was exercised with Python 3.13.15, including installation, GUI launch, major split/Bundle operations, restoration, and the automated test suite. Windows 11, Windows ARM64, x64-on-ARM emulation, and Linux remain unverified. The application is distributed as Python source, not as a double-clickable installer.

For the first run, clone this repository, create a virtual environment, install the application and its dependencies, then open the GUI. Select the instructions for your OS.

### macOS (Terminal; verified)

```bash
git clone https://github.com/brontelandscape54-ops/pdf-workbench-public.git
cd pdf-workbench-public
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -e .
python3 -m pdf_workbench
```

The last command launches the GUI.

### Windows (PowerShell; verified on Windows 10 x64)

```powershell
git clone https://github.com/brontelandscape54-ops/pdf-workbench-public.git
cd pdf-workbench-public
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e .
.\.venv\Scripts\python.exe -m pdf_workbench
```

These instructions assume that `py -3` selects a supported Python version (3.10 or later). They invoke the virtual environment's Python directly, so PowerShell virtual-environment activation and changes to the script execution policy are not required. This exact setup path was verified on Windows 10 Home 64-bit under Boot Camp with Python 3.13.15.

### Launching the GUI subsequently

Return to the `pdf-workbench-public` directory in Terminal or PowerShell. You do not need to reinstall the package every time.

macOS:

```bash
./.venv/bin/python -m pdf_workbench
```

Windows (PowerShell):

```powershell
.\.venv\Scripts\python.exe -m pdf_workbench
```

Installing `requirements.txt` alone installs the listed dependencies (including pytest), not the application itself. The editable installation above (`python3 -m pip install -e .`, or the corresponding virtual-environment Python on Windows) installs the application.

## Running the tests

After the editable installation, install the test dependency with `python3 -m pip install 'pytest>=8,<9'`, then run `python3 -m pytest`. GUI verification requires a graphical desktop environment.

### v0.2.0 candidate validation (December 7, 2026)

A fresh clone of public candidate commit `4f3211811f27aa00924adb9d67793d74a04d6253` was installed in a separate virtual environment. Python 3.10 (ARM64; patch version not recorded), PyMuPDF 1.28.2, Pillow 12.3.0, PySide6 6.12.1 and pytest 8.4.2 produced **137 passed, 5 warnings in 6.77s** with `python -m pytest -q`. The warnings were SWIG-related deprecations. GUI launch, opening a PDF, four-region splitting, and the presence of the OCR rotation selector were observed. The fitz deprecation warning and a macOS input-method message did not prevent GUI display.

This record is based on the user's terminal output and screenshot. Initial interactive checks covered GUI launch, PDF opening and splitting, separately from the automated tests. The source-document screenshot is not distributed. After correcting the GUI title and package version constant and adding one regression test, the existing validation checkout was fast-forwarded to commit `672b8acf257bc180c15147ce3472bf8f4330d462` on the same day. The full suite reported **138 passed, 5 warnings in 2.07s**, and a subsequent screenshot confirmed the title `PDF Workbench v0.2.0`. No dependency reinstall was performed. This recheck did not add a manual external-OCR round trip or image-export verification.

Later that day, the user reported successful additional interactive testing of the public candidate, and v0.2.0 was approved for release. The requested checks covered per-piece rotation, OCR Bundle export/restore, and image perspective correction. Individual procedures, artifacts and measurements were not supplied; therefore no separate verification claim is made for a complete external-OCR workflow, exact text-layer retention, the bundle-update confirmation, individual PNG/JPEG exports, or native trackpad gestures. Windows validation of the new features remains pending.

### Previous v0.1.0 validation (September 2026)

On September 22, 2026, the public edition was installed in a fresh macOS (Apple Silicon) virtual environment using Python 3.10.4, PyMuPDF 1.28.2, PySide6 6.11.2, Pillow 12.3.0, and pytest 8.4.2. **All 99 automated tests passed (five deprecation warnings)**, and the GUI launched. The central preview's ⌘A region selection was checked interactively in the development edition. An external-OCR split/restore workflow was also exercised in the public edition.

**Windows field validation (September 26, 2026):** On Windows 10 Home 64-bit under Boot Camp, using Python 3.13.15 and Git 2.55.0.windows.3, a fresh virtual environment was created from the README PowerShell instructions and populated with PyMuPDF 1.28.2, PySide6 6.11.2, and Pillow 12.3.0. The GUI launched successfully. PDF opening, manual split, auto split, `Export for OCR…`, `Open OCR Bundle…`, and `Restore OCR Results…` were exercised interactively. **All 99 automated tests passed in 4.23 seconds.** This Windows check did not include a full Windows-side external-OCR round trip in which newly generated searchable text was then verified for search/copy retention after restoration.

**External-OCR field check (September 22, 2026; one document):** A four-page, vertically typeset, scanned 1983 periodical was split after adjusting region output order, processed with external OCR, and restored to four pages. The supplied restored PDF retains page images and extractable text. In particular, an article on page 3 now starts with its title and introduction instead of its later section as in an earlier run. The OCR engine and version were not recorded. This is **not** a byte-by-byte or text-position comparison of the original, split, OCR-output, and restored PDFs; boundary-character loss, exact search-hit placement, quantitative recognition accuracy, and interoperability across engines/documents remain unverified. The source publication and OCR text are not distributed with this repository. The external-OCR field check above was performed on macOS; the later Windows validation covered the application workflow and automated tests, but not a Windows-side external-OCR text-retention round trip.

## Working with pages

1. Choose **Open PDF…** and select the page to edit in the left thumbnail list. The manual controls are on the **手動・出力** tab.
2. Select a region in the central preview and use **上下に分割（横線）** or **左右に分割（縦線）**. Drag the red dividers to adjust their positions. The 4-region and 1-region presets provide convenient starting points.
3. Check the numbered OCR reading order. Select a contiguous sequence of numbered regions and use **選択領域の順番を振り直す** to click them in the desired order. Undo/Redo are available in the Edit menu and via ⌘Z / the platform redo shortcut.
4. For page-specific exceptions, adjust the individual page. To copy the same manually edited layout across pages, select their thumbnails and edit the displayed, selected page; alternatively use the explicit page-range/selection/all-page copy buttons. Fixed target pages are omitted from bulk application.
5. Optionally use the **自動分割** tab for content-based division, then inspect and correct page layouts in the manual tab.
6. Choose the overlap, export DPI, JPEG quality, color/grayscale, and whether to include the source PDF in the Bundle. New sessions default to **color**.
7. Choose **Export for OCR…**. The current GUI is OCR-Bundle-oriented: the older standalone **Export PDF…** button is hidden, although its implementation remains in the code.

The page-range field accepts individual pages and ranges, including periodic ranges such as `4,11-60/7`. A lock protects a page from bulk changes; it does not prohibit directly editing that page.

For exact multi-selection semantics, see [docs/multi-page-edit.md](docs/multi-page-edit.md).

## OCR Bundle and round trip

```text
source PDF
  ↓ PDF Workbench: Export for OCR…
<source>_ocr_bundle/
├── manifest.json
├── workspace.json
├── <source>_split_for_ocr.pdf
└── README.txt
  ↓ external OCR application (preserve page count and order)
searchable OCR-result PDF
  ↓ PDF Workbench: Restore OCR Results…
original-layout searchable PDF
```

The Bundle contains the split PDF for external OCR and the geometry/ordering metadata needed for reconstruction. `workspace.json` stores editing-session information, including a source-PDF path, current page, locked pages, and export/automatic-split settings. If requested, `source/original.pdf` is also included.

**To resume editing:** choose **Open OCR Bundle…** and select the Bundle directory. The application uses the original PDF (or its optional embedded copy) to display the pages and checks candidate source files against the recorded SHA-256. If the source was moved, it prompts for a file. A Bundle made before `workspace.json` was introduced can still supply layouts through its manifest, but does not restore the missing session details.

**To update a Bundle:** after editing, choose **Export for OCR…** and select the same parent folder. If the named Bundle already exists, confirm the update. Workbench-generated files are replaced with the current split PDF and metadata; additional files, such as independently saved OCR results or notes, are carried forward. **An OCR result produced from an earlier split PDF may no longer match the updated manifest.** If the split layout, rotation, or output page ordering changed, run OCR again on the newly exported split PDF before restoring. The update confirmation defaults to No. Preserve the previous split PDF and manifest separately before replacing them if older OCR jobs depend on that pair. No automatic version archive is created.

**To restore:** run any external OCR tool on the Bundle's `*_split_for_ocr.pdf`, save its result as a searchable PDF without inserting, deleting, or reordering pages, then select **Restore OCR Results…** and provide the Bundle and OCR-result PDF. The original source PDF is not required for this restoration step. PDF Workbench imports the OCR-result PDF page content without intentionally rasterizing it again; searchable text is retained where the external OCR output and clipped regions permit.

### v1 compatibility and limits

Whole-page uniform scaling, DPI changes, recompression, and grayscale conversion can work if each split page's normalized geometry is preserved. Rotation specified in Workbench is recorded and reversed. Restoration **does not support** additional unrecorded rotations by external OCR tools, cropping, unequal margins, arbitrary deskew/affine transformations, or changes to page count or order.

Overlap can reduce clipped characters during OCR, but restoration keeps only the non-overlapping ownership area of each region. OCR text spanning a boundary may therefore be cut; position split lines in whitespace where practical.

The `manifest.json` and `workspace.json` are **independently versioned**, with manifest at version 2 and workspace at version 1. Historic v1 manifests migrate in memory with zero rotation. The older public edition cannot read new v2 manifests. Historic fixed-mode layouts remain readable and are converted to editable Custom layouts in memory; simply opening an older Bundle does not rewrite its manifest. See [docs/bundle-schema-migrations.md](docs/bundle-schema-migrations.md).

### Long-term preservation

New exports record the split PDF basename, SHA-256, byte size, and page count in the optional `split_pdf` field. Older Bundles without this field remain readable. Keep the exact split PDF and manifest together; compare the hash with the OCR job's recorded input hash, not the derivative OCR-result PDF. This does not automatically validate OCR-result page order.

**Before sharing a Bundle**, review its contents: `workspace.json` contains an absolute local path to the original PDF, and an optional embedded `source/original.pdf` contains the source document itself. The manifest is designed not to record the original absolute path.

## Background

For a fuller account of the motivations and design choices, see [Development background and design principles (Japanese)](docs/DEVELOPMENT_BACKGROUND_JA.md).

PDF Workbench was developed from the concept of [ocr-pdf-cut-to-four](https://github.com/brontelandscape54-ops/ocr-pdf-cut-to-four), a separate command-line tool for splitting two-column PDFs into four OCR-friendly pages. PDF Workbench adds visual, per-page Custom splitting and reversible placement of the externally OCRed PDF. It is a separate project, not a Git-history continuation of the earlier CLI. No particular OCR engine is required.

## Image perspective correction

From the File menu, open the separate image perspective-correction dialog (画像の台形補正…). Choose four corners and inspect a magnified view or a separate result preview. Export PNG (lossless) or opt-in JPEG (lossy). This does not alter PDF pages or OCR Bundles. See [the Japanese guide](docs/perspective.md).

## Project structure

- `src/pdf_workbench/core/`: split tree, geometry, page-range parsing, auto-split analysis, Bundle/manifest/workspace handling, and OCR-result restoration. The Core is independent of the GUI.
- `src/pdf_workbench/gui/`: page preview, thumbnail navigation, manual and automatic editing controls, Bundle update/resume, locking, multi-page editing, and contextual help.
- `tests/`: automated tests for Core behavior and selected GUI workflows.

This is still a development workbench, not a general-purpose PDF editor. Features such as source-PDF page deletion, source-page rotation, arbitrary document merging, and embedded OCR execution are not part of the current workflow.

## License

The project's original code is intended to be distributed under **AGPL-3.0-or-later**; see `LICENSE` in the public distribution for the full license text. PyMuPDF, PySide6 and Pillow are third-party dependencies under their respective licenses. If redistributing or incorporating those libraries, review the applicable notice and distribution requirements for your chosen packaging method.
