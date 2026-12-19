"""Exercise Qt's actual tooltip layout without starting the device worker."""

import os
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from fixtures import CODES, LIB
from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QFontDatabase, QHelpEvent
from PySide6.QtWidgets import QApplication, QToolTip

import app


class TestCardHints(unittest.TestCase):
    def test_compact_tooltips(self):
        qt = QApplication.instance() or QApplication([])
        if qt.platformName() != "offscreen":
            self.skipTest("Show test tooltips only on an offscreen display")
        if not QFontDatabase.families() and "WINDIR" in os.environ:
            for filename in ("msyh.ttc", "segoeui.ttf"):
                font = Path(os.environ["WINDIR"]) / "Fonts" / filename
                if font.is_file():
                    QFontDatabase.addApplicationFont(str(font))
        qt.setStyle("Fusion")
        qt.setStyleSheet(app.STYLE)
        card = app.Card(1, "M5")
        self.addCleanup(card.close)
        self.addCleanup(QToolTip.hideText)
        card.resize(225, 291)
        card.show()
        for english in (False, True):
            with patch.object(app.lang, "English", english):
                card.paint_value(LIB[CODES[0]])
                qt.processEvents()
                self.assertEqual(card.image.font().pixelSize(), 30)
                self.assertIn("Ctrl", card.image.toolTip())
                self.assertEqual("Drag" in card.image.toolTip(), english)
                self.assertEqual("swap" in card.keybtn.toolTip(), english)
                for widget in (card.image, card.name, card.keybtn):
                    point = widget.rect().center()
                    event = QHelpEvent(QEvent.Type.ToolTip, point, widget.mapToGlobal(point))
                    qt.sendEvent(widget, event)
                    qt.processEvents()
                    tip = next(
                        w
                        for w in qt.topLevelWidgets()
                        if w.isVisible() and w.windowType() == Qt.WindowType.ToolTip
                    )
                    self.assertEqual(QToolTip.text(), widget.toolTip())
                    self.assertEqual(tip.font().pixelSize(), 12)
                    self.assertLessEqual(tip.height(), 36)
                    if widget is card.image:
                        self.assertLessEqual(tip.width(), card.width())
