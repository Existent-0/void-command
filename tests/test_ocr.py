"""The OCR pieces that don't need the models, and one read with them when they're there
(python tools/fetch_models.py ocr)."""

from __future__ import annotations

import os

import numpy as np
import pytest

from dudecmd.ocr import engine
from dudecmd.ocr.engine import Line, best_match, boxes_from_map, components, ctc_decode


@pytest.fixture
def qapp():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])


def test_the_character_list_reads_quoted_yaml(tmp_path):
    yml = tmp_path / "inference.yml"
    yml.write_text(
        "PostProcess:\n  name: CTCLabelDecode\n  character_dict:\n"
        "  - '0'\n  - A\n  - ''''\n  - \\\n  - '#'\n  - \"\\u00e9\"\n  - ©\n"
        "Other: 1\n",
        encoding="utf-8",
    )
    # A blank first and a space last, as PaddleOCR's decoder adds them.
    assert engine.read_charset(yml) == ["", "0", "A", "'", "\\", "#", "é", "©", " "]


def test_decoding_merges_repeats_and_drops_blanks():
    charset = ["", "A", "B", "1", " "]
    steps = [1, 1, 0, 1, 2, 2, 0, 4, 3]  # A A _ A B B _ space 1
    probs = np.full((len(steps), len(charset)), 0.01, np.float32)
    for t, i in enumerate(steps):
        probs[t, i] = 0.9
    text, score = ctc_decode(probs, charset)
    assert text == "AAB 1" and score == pytest.approx(0.9)
    # Only digits allowed: the letters' steps fall to the next likeliest, here blank.
    keep = np.array([True, False, False, True, False])
    assert ctc_decode(probs, charset, keep)[0] == "1"


def test_patches_join_when_they_touch_even_corner_on():
    mask = np.zeros((10, 12), bool)
    mask[1:3, 1:5] = True  # one patch
    mask[3, 5] = True  # touches it corner-on: same patch
    mask[6:9, 7:11] = True  # another
    mask[0, 11] = True  # a lone pixel
    got = sorted(components(mask))
    assert got == [(0, 11, 1, 12), (1, 1, 4, 6), (6, 7, 9, 11)]


def test_a_u_shaped_patch_is_one_patch():
    mask = np.zeros((6, 7), bool)
    mask[0:5, 1] = mask[0:5, 5] = True
    mask[4, 1:6] = True
    assert components(mask) == [(0, 1, 5, 6)]


def test_boxes_grow_from_the_middle_of_the_line_and_scale_back():
    prob = np.zeros((64, 128), np.float32)  # the finder's map, at half size
    prob[20:28, 30:90] = 0.95  # the middle of a line of text
    prob[50:52, 5:7] = 0.95  # a speck too small to be text
    prob[40:46, 100:120] = 0.4  # sure enough to be a patch, not enough to keep
    boxes = boxes_from_map(prob, 256, 128)
    assert len(boxes) == 1
    x, y, w, h = boxes[0]
    assert x < 60 and y < 40 and x + w > 180 and y + h > 56  # covers the line, grown
    assert 0 <= x and 0 <= y and x + w <= 256 and y + h <= 128


def test_resize_keeps_flat_colors_and_sizes():
    img = np.full((40, 100, 3), (10, 120, 250), np.uint8)
    for w, h in ((50, 20), (300, 48), (7, 3)):
        out = engine.resize(img, w, h)
        assert out.shape == (h, w, 3)
        assert (out == img[0, 0]).all()


def test_matching_ignores_case_and_spacing_and_takes_part_of_a_line():
    lines = [
        Line("ACCEPT CONTRACT", 0.9, (10, 10, 100, 20)),
        Line("Request  Landing", 0.9, (10, 50, 120, 20)),
        Line("4,370", 0.99, (10, 90, 40, 20)),
    ]
    assert best_match(lines, "request landing").box[1] == 50
    assert best_match(lines, "accept").text == "ACCEPT CONTRACT"
    assert best_match(lines, "quantum travel") is None
    assert lines[1].center == (70, 60)


def test_pictures_go_through_qt_and_back(qapp, tmp_path):
    from dudecmd.ocr import capture

    img = np.zeros((5, 7, 3), np.uint8)
    img[1, 2] = (255, 10, 20)
    capture.save(img, tmp_path / "a.png")
    back = capture.load(tmp_path / "a.png")
    assert back.shape == (5, 7, 3) and (back == img).all()


def _render(text: str, px: int = 16):
    from pathlib import Path

    from PySide6.QtGui import QColor, QFont, QFontDatabase, QFontMetrics, QImage, QPainter

    from dudecmd.ocr.capture import from_qimage

    # The app's own font: the offscreen tests have no system fonts.
    fonts = Path(__file__).resolve().parents[1] / "themes" / "void" / "fonts"
    family = QFontDatabase.applicationFontFamilies(
        QFontDatabase.addApplicationFont(str(fonts / "Lato-Regular.ttf"))
    )[0]
    f = QFont(family)
    f.setPixelSize(px)
    m = QFontMetrics(f)
    img = QImage(m.horizontalAdvance(text) + 16, m.height() + 12, QImage.Format.Format_RGB888)
    img.fill(QColor("#101826"))
    p = QPainter(img)
    p.setFont(f)
    p.setPen(QColor("#E6F7FF"))
    p.drawText(8, 6 + m.ascent(), text)
    p.end()
    return from_qimage(img)


@pytest.mark.skipif(not engine.installed(), reason="OCR models not downloaded")
def test_the_models_read_and_find_text(qapp):
    ocr = engine.Ocr()
    assert ocr.read_line(_render("Request Landing")).text == "Request Landing"
    assert ocr.read_line(_render("4,370"), engine.NUMBERS).text == "4,370"
    # On a bigger picture the finder says where the line is.
    screen = np.full((240, 640, 3), 16, np.uint8)
    label = _render("QUANTUM TRAVEL", 20)
    h, w = label.shape[:2]
    screen[150 : 150 + h, 300 : 300 + w] = label
    hit = best_match(ocr.read(screen), "quantum travel")
    assert hit is not None
    cx, cy = hit.center
    assert 300 <= cx <= 300 + w and 150 <= cy <= 150 + h
