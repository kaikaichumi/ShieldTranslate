"""
Floating widget for quick translation access
"""
import sys
from typing import Optional

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTextEdit, QPushButton,
    QComboBox, QLabel, QApplication, QMenu, QProgressBar
)
from PyQt6.QtCore import Qt, pyqtSignal, QPoint, QThread, QTimer
from PyQt6.QtGui import QFont, QAction, QCursor

from config import AppConfig, SUPPORTED_LANGUAGES
from translator import TranslationManager, TranslationResult


class QuickTranslateWorker(QThread):
    """Worker thread for quick translation"""
    finished = pyqtSignal(object)  # TranslationResult
    progress = pyqtSignal(str)
    error = pyqtSignal(str)

    def __init__(self, manager: TranslationManager, text: str,
                 source_lang: str, target_lang: str):
        super().__init__()
        self.manager = manager
        self.text = text
        self.source_lang = source_lang
        self.target_lang = target_lang

    def run(self):
        try:
            # Ensure model is ready
            def progress_callback(msg, current, total):
                self.progress.emit(msg)

            if not self.manager.ensure_model_ready(progress_callback):
                self.error.emit("無法載入模型")
                return

            self.progress.emit("翻譯中...")
            result = self.manager.translate(
                self.text,
                self.source_lang,
                self.target_lang
            )
            self.finished.emit(result)
        except Exception as e:
            self.error.emit(str(e))


class FloatingWidget(QWidget):
    """
    Floating widget for quick translation access

    Features:
    - Always on top
    - Draggable
    - Collapsible
    - Quick translate from clipboard
    - Screenshot translation trigger
    """

    translate_requested = pyqtSignal(str, str, str)  # text, source_lang, target_lang
    send_to_main = pyqtSignal(str, str)  # source_text, translated_text

    def __init__(self, manager: TranslationManager, config: AppConfig, parent=None):
        super().__init__(parent)
        self.manager = manager
        self.config = config
        self.worker = None
        self.is_collapsed = False
        self.drag_position = None

        self.setup_ui()
        self.setup_style()
        self.refresh_from_config()

        # Position the widget
        self.move(config.floating_widget_x, config.floating_widget_y)

    def setup_ui(self):
        """Setup the widget UI"""
        self.setWindowTitle("翻譯小工具")
        self.setWindowFlags(
            Qt.WindowType.WindowStaysOnTopHint |
            Qt.WindowType.FramelessWindowHint |
            Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, False)

        # Main layout
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(6)

        # Title bar
        title_bar = QHBoxLayout()
        title_bar.setSpacing(4)

        self.icon_label = QLabel("🌐")
        self.icon_label.setStyleSheet("font-size: 14px;")
        title_bar.addWidget(self.icon_label)

        self.title_label = QLabel("翻譯")
        self.title_label.setStyleSheet("font-weight: bold; color: #333;")
        title_bar.addWidget(self.title_label)

        title_bar.addStretch()

        # Collapse button
        self.collapse_btn = QPushButton("▲")
        self.collapse_btn.setFixedSize(24, 24)
        self.collapse_btn.setObjectName("collapseBtn")
        self.collapse_btn.clicked.connect(self.toggle_collapse)
        self.collapse_btn.setToolTip("收起/展開")
        title_bar.addWidget(self.collapse_btn)

        title_bar.addSpacing(4)  # 按鈕間隔

        # Close button
        self.close_btn = QPushButton("✕")
        self.close_btn.setFixedSize(24, 24)
        self.close_btn.setObjectName("closeBtn")
        self.close_btn.clicked.connect(self.hide)
        self.close_btn.setToolTip("隱藏")
        title_bar.addWidget(self.close_btn)

        layout.addLayout(title_bar)

        # Content area (collapsible)
        self.content_widget = QWidget()
        content_layout = QVBoxLayout(self.content_widget)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(6)

        # Language selection
        lang_layout = QHBoxLayout()

        self.source_combo = QComboBox()
        self.source_combo.setFixedWidth(100)
        for code, name in SUPPORTED_LANGUAGES.items():
            self.source_combo.addItem(name, code)
        # Set default source language
        source_idx = list(SUPPORTED_LANGUAGES.keys()).index(self.config.source_lang) \
            if self.config.source_lang in SUPPORTED_LANGUAGES else 0
        self.source_combo.setCurrentIndex(source_idx)
        lang_layout.addWidget(self.source_combo)

        swap_btn = QPushButton("⇄")
        swap_btn.setFixedWidth(30)
        swap_btn.clicked.connect(self.swap_languages)
        lang_layout.addWidget(swap_btn)

        self.target_combo = QComboBox()
        self.target_combo.setFixedWidth(100)
        for code, name in SUPPORTED_LANGUAGES.items():
            self.target_combo.addItem(name, code)
        # Set default target language
        target_idx = list(SUPPORTED_LANGUAGES.keys()).index(self.config.target_lang) \
            if self.config.target_lang in SUPPORTED_LANGUAGES else 1
        self.target_combo.setCurrentIndex(target_idx)
        lang_layout.addWidget(self.target_combo)

        content_layout.addLayout(lang_layout)

        # Input text area
        self.input_text = QTextEdit()
        self.input_text.setPlaceholderText("輸入文字...")
        self.input_text.setMaximumHeight(60)
        content_layout.addWidget(self.input_text)

        # Action buttons
        btn_layout = QHBoxLayout()

        self.translate_btn = QPushButton("翻譯")
        self.translate_btn.clicked.connect(self.do_translate)
        btn_layout.addWidget(self.translate_btn)

        self.paste_btn = QPushButton("📋 貼上")
        self.paste_btn.clicked.connect(self.paste_and_translate)
        self.paste_btn.setToolTip("貼上剪貼簿內容並翻譯")
        btn_layout.addWidget(self.paste_btn)

        self.screenshot_btn = QPushButton("📷")
        self.screenshot_btn.setFixedWidth(30)
        self.screenshot_btn.clicked.connect(self.screenshot_translate)
        self.screenshot_btn.setToolTip("截圖翻譯")
        btn_layout.addWidget(self.screenshot_btn)

        content_layout.addLayout(btn_layout)

        # Status/Progress
        self.status_label = QLabel("")
        self.status_label.setStyleSheet("color: #666; font-size: 11px;")
        content_layout.addWidget(self.status_label)

        # Output text area
        self.output_text = QTextEdit()
        self.output_text.setPlaceholderText("翻譯結果...")
        self.output_text.setReadOnly(True)
        self.output_text.setMaximumHeight(80)
        content_layout.addWidget(self.output_text)

        # Copy button and send to main window button
        copy_layout = QHBoxLayout()
        copy_layout.addStretch()

        self.send_main_btn = QPushButton("📤 主視窗")
        self.send_main_btn.clicked.connect(self.send_to_main_window)
        self.send_main_btn.setToolTip("將內容複製到主視窗")
        copy_layout.addWidget(self.send_main_btn)

        self.copy_btn = QPushButton("複製結果")
        self.copy_btn.clicked.connect(self.copy_result)
        copy_layout.addWidget(self.copy_btn)
        content_layout.addLayout(copy_layout)

        layout.addWidget(self.content_widget)

        # Set initial size
        self.setFixedWidth(260)

    def setup_style(self):
        """Setup widget style"""
        self.setStyleSheet("""
            FloatingWidget {
                background-color: #f5f5f5;
                border: 1px solid #ccc;
                border-radius: 8px;
            }
            QTextEdit {
                border: 1px solid #ddd;
                border-radius: 4px;
                padding: 4px;
                background-color: white;
                font-size: 12px;
            }
            QPushButton {
                background-color: #0078d4;
                color: white;
                border: none;
                border-radius: 4px;
                padding: 6px 12px;
                font-size: 12px;
            }
            QPushButton:hover {
                background-color: #106ebe;
            }
            QPushButton:pressed {
                background-color: #005a9e;
            }
            QPushButton:disabled {
                background-color: #ccc;
            }
            QPushButton#collapseBtn, QPushButton#closeBtn {
                padding: 0px;
                font-size: 14px;
                font-weight: bold;
            }
            QComboBox {
                border: 1px solid #ddd;
                border-radius: 4px;
                padding: 4px;
                background-color: white;
            }
            QLabel {
                color: #333;
            }
        """)

    def refresh_from_config(self):
        """Refresh runtime settings from config."""
        self.apply_opacity()

    def apply_opacity_value(self, opacity_percent: int):
        """Apply floating widget opacity from an explicit percentage."""
        opacity_percent = max(30, min(100, int(opacity_percent)))
        self.setWindowOpacity(opacity_percent / 100.0)

    def apply_opacity(self):
        """Apply floating widget opacity from config."""
        self.apply_opacity_value(getattr(self.config, "floating_widget_opacity", 100))

    def toggle_collapse(self):
        """Toggle collapsed state"""
        self.is_collapsed = not self.is_collapsed
        self.content_widget.setVisible(not self.is_collapsed)
        self.collapse_btn.setText("▼" if self.is_collapsed else "▲")
        self.title_label.setVisible(not self.is_collapsed)

        if self.is_collapsed:
            self.setFixedWidth(80)
            self.setFixedHeight(36)
        else:
            self.setFixedWidth(260)
            self.setFixedHeight(self.sizeHint().height())

    def swap_languages(self):
        """Swap source and target languages"""
        source_idx = self.source_combo.currentIndex()
        target_idx = self.target_combo.currentIndex()
        self.source_combo.setCurrentIndex(target_idx)
        self.target_combo.setCurrentIndex(source_idx)

    def do_translate(self):
        """Perform translation"""
        text = self.input_text.toPlainText().strip()
        if not text:
            self.status_label.setText("請輸入文字")
            return

        source_lang = self.source_combo.currentData()
        target_lang = self.target_combo.currentData()

        # Disable UI
        self.translate_btn.setEnabled(False)
        self.paste_btn.setEnabled(False)
        self.status_label.setText("翻譯中...")

        # Start worker
        self.worker = QuickTranslateWorker(
            self.manager, text, source_lang, target_lang
        )
        self.worker.finished.connect(self.on_translate_finished)
        self.worker.progress.connect(self.on_translate_progress)
        self.worker.error.connect(self.on_translate_error)
        self.worker.start()

    def on_translate_progress(self, message: str):
        """Handle progress updates"""
        self.status_label.setText(message)

    def on_translate_finished(self, result: TranslationResult):
        """Handle translation completion"""
        self.translate_btn.setEnabled(True)
        self.paste_btn.setEnabled(True)

        if result.success:
            self.output_text.setPlainText(result.translated_text)
            self.status_label.setText("完成")
        else:
            self.status_label.setText(f"錯誤: {result.error_message}")

    def on_translate_error(self, error: str):
        """Handle translation error"""
        self.translate_btn.setEnabled(True)
        self.paste_btn.setEnabled(True)
        self.status_label.setText(f"錯誤: {error}")

    def paste_and_translate(self):
        """Paste clipboard content and translate"""
        clipboard = QApplication.clipboard()
        text = clipboard.text()
        if text:
            self.input_text.setPlainText(text)
            self.do_translate()
        else:
            self.status_label.setText("剪貼簿是空的")

    def copy_result(self):
        """Copy result to clipboard"""
        text = self.output_text.toPlainText()
        if text:
            QApplication.clipboard().setText(text)
            self.status_label.setText("已複製")

    def send_to_main_window(self):
        """Send content to main window"""
        source = self.input_text.toPlainText()
        translated = self.output_text.toPlainText()
        if source or translated:
            self.send_to_main.emit(source, translated)
            self.status_label.setText("已送到主視窗")
        else:
            self.status_label.setText("沒有內容")

    def screenshot_translate(self):
        """Trigger screenshot translation with OCR"""
        from screenshot import capture_selected_region

        # Hide widget temporarily
        self.hide()
        QApplication.processEvents()

        import time
        time.sleep(0.2)

        result = capture_selected_region()

        # Show widget again
        self.show()

        if not result.success:
            if result.error_message != "Selection cancelled":
                self.status_label.setText(f"截圖失敗: {result.error_message}")
            return

        # Perform OCR on the captured image
        try:
            from ocr import extract_text_from_image

            self.status_label.setText("正在識別文字...")
            QApplication.processEvents()

            ocr_result = extract_text_from_image(result.image)

            if not ocr_result.success:
                self.status_label.setText(f"OCR失敗: {ocr_result.error_message}")
                return

            if not ocr_result.text.strip():
                self.status_label.setText("未識別到文字")
                return

            # Put OCR text in input and translate
            self.input_text.setPlainText(ocr_result.text)
            self.status_label.setText(f"識別完成 ({ocr_result.confidence:.0%})")

            # Auto-start translation
            self.do_translate()

        except ImportError:
            self.status_label.setText("請安裝 easyocr")
        except Exception as e:
            self.status_label.setText(f"OCR錯誤: {str(e)[:30]}")

    def mousePressEvent(self, event):
        """Handle mouse press for dragging"""
        if event.button() == Qt.MouseButton.LeftButton:
            self.drag_position = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()

    def mouseMoveEvent(self, event):
        """Handle mouse move for dragging"""
        if event.buttons() == Qt.MouseButton.LeftButton and self.drag_position:
            self.move(event.globalPosition().toPoint() - self.drag_position)
            event.accept()

    def mouseReleaseEvent(self, event):
        """Handle mouse release"""
        if event.button() == Qt.MouseButton.LeftButton:
            self.drag_position = None
            # Save position
            self.config.floating_widget_x = self.x()
            self.config.floating_widget_y = self.y()
            self.config.save()

    def contextMenuEvent(self, event):
        """Show context menu"""
        menu = QMenu(self)

        open_main_action = QAction("開啟主視窗", self)
        open_main_action.triggered.connect(self.open_main_window)
        menu.addAction(open_main_action)

        menu.addSeparator()

        hide_action = QAction("隱藏", self)
        hide_action.triggered.connect(self.hide)
        menu.addAction(hide_action)

        menu.exec(event.globalPos())

    def open_main_window(self):
        """Signal to open main window"""
        text = self.input_text.toPlainText()
        source_lang = self.source_combo.currentData()
        target_lang = self.target_combo.currentData()
        self.translate_requested.emit(text, source_lang, target_lang)


def run_floating_widget():
    """Run floating widget standalone"""
    app = QApplication(sys.argv)

    config = AppConfig.load()
    manager = TranslationManager()

    widget = FloatingWidget(manager, config)
    widget.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    run_floating_widget()
