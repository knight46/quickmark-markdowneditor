from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
import unittest

from PySide6.QtCore import QMimeData, QTimer, Qt, QUrl
from PySide6.QtGui import QColor, QFileOpenEvent, QImage, QInputMethodEvent, QTextCursor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMessageBox

from quickmark_editor.quickmark import Quickmark, QuickmarkApplication, render_markdown
from quickmark_editor.recovery import RecoveryDraft


APP = QuickmarkApplication([])


def check_startup(root):
    window = Quickmark(root)
    window.show()
    APP.processEvents()
    assert "markdown_it" not in sys.modules
    window.replace_document("# Quickmark\n\nHello **world**")
    assert "<strong>world</strong>" in window.rendered.html
    assert window.remote_images.network is None
    for module in ("ziamath", "mmdr", "pygments"):
        assert module not in sys.modules, module
    assert "data:image/svg+xml;base64," in render_markdown("$x^2$").html
    assert "data:image/png;base64," in render_markdown("```mermaid\ngraph LR\nA-->B\n```").html
    assert "<span" in render_markdown("```python\nreturn 1\n```").html
    window.close()


def edit_until_killed(root):
    window = Quickmark(root)
    window.show()
    QTest.keyClicks(window.inline.raw, "Unsaved recovery test")
    QTest.keyClick(window.inline.raw, Qt.Key.Key_Return)
    image = QImage(18, 12, QImage.Format.Format_RGB32)
    image.fill(QColor("#28795f"))
    mime = QMimeData()
    mime.setImageData(image)
    APP.clipboard().setMimeData(mime)
    QTest.keyClick(window.inline.raw, Qt.Key.Key_V, Qt.KeyboardModifier.ControlModifier)
    assert window.draft.snapshot.is_file()
    (root / "child-ready").touch()
    return APP.exec()


class EditorTests(unittest.TestCase):
    def test_startup_loads_renderers_only_on_demand(self):
        subprocess.run([sys.executable, str(Path(__file__).resolve()), "startup", str(self.root)],
                       check=True, timeout=60)

    def setUp(self):
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name) / "recovery"
        self.window = Quickmark(self.root)
        self.window.show()
        self.window.activateWindow()
        QTest.qWait(30)
        self.addCleanup(self.close_window)

    def close_window(self):
        self.window.editor.document().setModified(False)
        self.window.close()

    def test_finder_open_at_startup_and_while_running(self):
        first = self.root.parent / "会议 notes.md"
        second = self.root.parent / "another.markdown"
        first.write_text("# Test", encoding="utf-8")
        second.write_text("日本語", encoding="utf-8")
        self.addCleanup(setattr, APP, "window", None)
        self.addCleanup(APP.pending_files.clear)
        APP.sendEvent(APP, QFileOpenEvent(str(first)))
        APP.start_editor(self.window)
        APP.processEvents()
        self.assertEqual(self.window.path, first)
        self.window.inline.raw.insertPlainText("draft")
        modified = self.window.editor.markdown_text()
        APP.sendEvent(APP, QFileOpenEvent(QUrl.fromLocalFile(str(first))))
        APP.processEvents()
        self.assertEqual(self.window.editor.markdown_text(), modified)
        self.assertTrue(self.window.write_file(first))
        APP.sendEvent(APP, QFileOpenEvent(str(second)))
        APP.processEvents()
        self.assertEqual(self.window.editor.markdown_text(), "日本語")
        APP.sendEvent(APP, QFileOpenEvent(QUrl("https://example.com/file.md")))
        self.assertFalse(APP.pending_files)

    @unittest.skipUnless(sys.platform == "darwin", "macOS keyboard navigation")
    def test_command_arrows_move_across_paragraphs(self):
        self.window.replace_document("first\n\nlast")
        raw = self.window.inline.raw
        QTest.keyClick(raw, Qt.Key.Key_Down, Qt.KeyboardModifier.ControlModifier)
        self.assertTrue(self.window.editor.textCursor().atEnd())
        QTest.keyClick(raw, Qt.Key.Key_Up, Qt.KeyboardModifier.ControlModifier)
        self.assertTrue(self.window.editor.textCursor().atStart())

    def test_find_activates_matching_paragraph_and_wraps(self):
        window = self.window
        window.replace_document("Start\n\n甲😀目标一\n\n乙目标二")
        QTest.keyClick(window.inline.raw, Qt.Key.Key_F, Qt.KeyboardModifier.ControlModifier)
        self.assertTrue(window.find_text.hasFocus())
        window.find_text.setText("目标")
        self.assertEqual(window.editor.textCursor().blockNumber(), 2)
        self.assertEqual(window.inline.raw.textCursor().selectedText(), "目标")
        QTest.keyClick(window.find_text, Qt.Key.Key_Return)
        self.assertEqual(window.inline.raw.markdown_text(), "乙目标二")
        QTest.keyClick(window.find_text, Qt.Key.Key_Return)
        self.assertEqual(window.inline.raw.markdown_text(), "甲😀目标一")
        QTest.keyClick(window.find_text, Qt.Key.Key_Return, Qt.KeyboardModifier.ShiftModifier)
        self.assertEqual(window.inline.raw.markdown_text(), "乙目标二")
        window.find_text.setText("not found")
        self.assertEqual(window.find_status.text(), "无匹配")
        QTest.keyClick(window.find_text, Qt.Key.Key_Escape)
        self.assertFalse(window.find_bar.isVisible())

    def test_chinese_and_japanese_composition_and_undo(self):
        window = self.window
        for preedit, committed in (("zhongwen", "中文"), ("にほんご", "日本語")):
            with self.subTest(committed=committed):
                window.replace_document("one\n\ntwo")
                raw = window.inline.raw
                raw.moveCursor(QTextCursor.MoveOperation.End)
                APP.sendEvent(raw, QInputMethodEvent(preedit, []))
                self.assertTrue(raw.composing)
                window.refresh()
                self.assertEqual(window.editor.markdown_text(), "one\n\ntwo")
                commit = QInputMethodEvent()
                commit.setCommitString(committed)
                APP.sendEvent(raw, commit)
                self.assertEqual(window.editor.markdown_text(), f"one{committed}\n\ntwo")
                QTest.keyClick(raw, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
                self.assertEqual(window.editor.markdown_text(), "one\n\ntwo")
                window.inline.activate_block(2, "two", 0)
                self.assertEqual(raw.markdown_text(), "two")

    def test_force_killed_process_recovers_text_and_pasted_image(self):
        self.root.mkdir()
        child = subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "draft-child", str(self.root)])
        try:
            deadline = time.monotonic() + 15
            while not (self.root / "child-ready").exists() and child.poll() is None and time.monotonic() < deadline:
                time.sleep(0.04)
            self.assertTrue((self.root / "child-ready").exists(), "Child never checkpointed the image")
            self.assertEqual(list(RecoveryDraft.pending(self.root)), [], "A live instance owns its draft")
        finally:
            if child.poll() is None:
                child.kill()
            child.wait(timeout=10)

        def click_restore():
            prompt = APP.activeModalWidget()
            if isinstance(prompt, QMessageBox):
                for button in prompt.buttons():
                    if prompt.buttonRole(button) == QMessageBox.ButtonRole.AcceptRole:
                        button.click()
                        return

        QTimer.singleShot(30, click_restore)
        self.window.offer_recovery()
        self.assertTrue(self.window.editor.document().isModified())
        source = self.window.editor.markdown_text()
        self.assertIn("Unsaved recovery test", source)
        asset = next((self.window.draft.folder / "assets").glob("*.png"))
        self.assertIn(asset.name, source)
        self.window.set_mode("split")
        image = self.window.preview.document().resource(2, QUrl(f"assets/{asset.name}"))
        self.assertEqual(image.width(), 18)
        saved = self.root.parent / "saved.md"
        self.assertTrue(self.window.write_file(saved))
        self.assertEqual((saved.parent / "assets" / asset.name).read_bytes()[:8], b"\x89PNG\r\n\x1a\n")
        self.assertFalse(asset.exists())
        self.assertEqual(list(RecoveryDraft.pending(self.root)), [])


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "startup":
        sys.exit(check_startup(Path(sys.argv[2])))
    if len(sys.argv) == 3 and sys.argv[1] == "draft-child":
        sys.exit(edit_until_killed(Path(sys.argv[2])))
    unittest.main()
