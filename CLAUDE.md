# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Commands

### Setup
Install dependencies:
```sh
pip install pyqt5 lxml
```

Compile Qt resources (required before running):
```sh
make qt5py3
# or directly:
pyrcc5 -o libs/resources.py resources.qrc
```

### Run
```sh
python labelImg.py
python labelImg.py [IMAGE_PATH] [PRE-DEFINED CLASS FILE] [SAVE DIR]
```

### Test
```sh
make test
# or:
python3 -m unittest discover tests

# Single test file:
python3 -m unittest tests.test_io
```

### Clean
```sh
make clean
```

## Architecture

**Entry point:** `labelImg.py` — contains `MainWindow` (a `QMainWindow` subclass) which orchestrates the entire application. The `main()` function at the bottom parses CLI args and launches the Qt app.

**Core components:**
- `libs/canvas.py` — `Canvas(QWidget)` handles all drawing, mouse interactions, shape creation/editing, and zoom. Emits signals (`newShape`, `selectionChanged`, `shapeMoved`) consumed by `MainWindow`.
- `libs/shape.py` — `Shape` represents a single bounding box annotation with label, color, and vertex points.
- `libs/labelFile.py` — `LabelFile` is the format-agnostic save/load facade; it delegates to the format-specific I/O modules. `LabelFileFormat` enum switches between formats.

**Annotation format I/O** (each has a `Writer` and `Reader` class):
- `libs/pascal_voc_io.py` — Pascal VOC XML format (`.xml`)
- `libs/yolo_io.py` — YOLO format (`.txt`, normalized coordinates)
- `libs/create_ml_io.py` — Apple CreateML format (`.json`, one JSON file per directory)

**Settings:** `libs/settings.py` persists user preferences (last directory, format, window state) to `~/.labelImgSettings.pkl`.

**Localization:** `libs/stringBundle.py` loads UI strings from `resources/strings/strings*.properties` files. The default locale is English; `zh-CN`, `zh-TW`, and `ja-JP` are also supported.

**Resources:** `resources.qrc` lists icons and string files bundled by `pyrcc5` into `libs/resources.py`. If you add new icons or strings, re-run `make qt5py3` to regenerate this file.

**Predefined classes:** `data/predefined_classes.txt` — one class name per line, loaded at startup as the default label list.
