"""
Main window for TranslateGemma Desktop Tool
"""
import sys
import os
from pathlib import Path
from typing import Optional

from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QTextEdit, QPushButton, QComboBox, QLabel, QProgressBar,
    QFileDialog, QMessageBox, QSplitter, QFrame, QStatusBar,
    QToolBar, QMenu, QMenuBar, QDialog, QGroupBox, QRadioButton,
    QSpinBox, QCheckBox, QDialogButtonBox, QFormLayout, QTabWidget,
    QSlider
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal, QMimeData, QTimer, QLoggingCategory
from PyQt6.QtGui import QAction, QIcon, QDragEnterEvent, QDropEvent, QFont

from config import (
    AppConfig, APP_NAME, APP_VERSION, SUPPORTED_LANGUAGES,
    MODEL_CONFIGS, check_cuda_available, get_cuda_device_name
)
from translator import TranslationManager, TranslationResult
from file_handler import FileHandler


class TranslationWorker(QThread):
    """Worker thread for translation with chunking support for long documents"""
    finished = pyqtSignal(object)  # TranslationResult
    progress = pyqtSignal(str, int, int)  # message, current, total
    error = pyqtSignal(str)

    def __init__(self, manager: TranslationManager, text: str,
                 source_lang: str, target_lang: str, chunk_size: int = 800):
        super().__init__()
        self.manager = manager
        self.text = text
        self.source_lang = source_lang
        self.target_lang = target_lang
        self.chunk_size = chunk_size

    def run(self):
        try:
            # Ensure model is ready
            def progress_callback(msg, current, total):
                self.progress.emit(msg, current, total)

            if not self.manager.ensure_model_ready(progress_callback):
                self.error.emit("無法載入模型")
                return

            # Check if text needs chunking
            if len(self.text) <= self.chunk_size:
                # Simple translation for short text
                self.progress.emit("翻譯中...", 0, 0)
                result = self.manager.translate(
                    self.text,
                    self.source_lang,
                    self.target_lang
                )
                self.finished.emit(result)
            else:
                # Chunked translation for long text
                from file_handler import TextChunker
                chunker = TextChunker(max_chunk_size=self.chunk_size)
                chunks = chunker.split_text(self.text)

                translated_parts = []
                total_chunks = len(chunks)

                for i, chunk in enumerate(chunks):
                    self.progress.emit(f"翻譯中 {i + 1}/{total_chunks}...", i + 1, total_chunks)

                    result = self.manager.translate(
                        chunk.text,
                        self.source_lang,
                        self.target_lang
                    )

                    if result.success:
                        translated_parts.append(result.translated_text)
                    else:
                        self.error.emit(f"區塊 {i + 1} 翻譯失敗: {result.error_message}")
                        return

                # Combine results
                combined_result = TranslationResult(
                    success=True,
                    translated_text='\n\n'.join(translated_parts),
                    source_lang=self.source_lang,
                    target_lang=self.target_lang
                )
                self.finished.emit(combined_result)

        except Exception as e:
            self.error.emit(str(e))


class ModelWarmupWorker(QThread):
    """Worker thread for model warmup (download + load)."""
    progress = pyqtSignal(str, int, int)  # message, current, total
    completed = pyqtSignal(bool)
    error = pyqtSignal(str)

    def __init__(self, manager: TranslationManager):
        super().__init__()
        self.manager = manager

    def run(self):
        try:
            def progress_callback(message, current, total):
                self.progress.emit(message, current, total)

            success = self.manager.ensure_model_ready(progress_callback)
            self.completed.emit(success)
        except Exception as e:
            self.error.emit(str(e))


class SettingsDialog(QDialog):
    """Settings dialog for configuring the application"""
    floating_opacity_preview = pyqtSignal(int)

    def __init__(self, config: AppConfig, parent=None):
        super().__init__(parent)
        self.config = config
        self.setWindowTitle("設定")
        self.setMinimumWidth(450)
        self.setup_ui()

    def setup_ui(self):
        layout = QVBoxLayout(self)

        # Tabs
        tabs = QTabWidget()

        # Model settings tab
        model_tab = QWidget()
        model_layout = QVBoxLayout(model_tab)

        # Model selection
        model_group = QGroupBox("模型選擇")
        model_group_layout = QVBoxLayout(model_group)

        self.model_radios = {}
        for model_type, info in MODEL_CONFIGS.items():
            radio = QRadioButton(f"{model_type} ({info['size_gb']} GB) - {info['quality']}")
            radio.setChecked(model_type == self.config.model_type)
            self.model_radios[model_type] = radio
            model_group_layout.addWidget(radio)

        model_layout.addWidget(model_group)

        # Device settings
        device_group = QGroupBox("運算裝置")
        device_layout = QVBoxLayout(device_group)

        self.cpu_radio = QRadioButton("CPU (較慢但相容性高)")
        self.gpu_radio = QRadioButton("CUDA GPU (需要 NVIDIA 顯示卡)")

        cuda_available = check_cuda_available()
        cuda_device = get_cuda_device_name()

        if cuda_available and cuda_device:
            self.gpu_radio.setText(f"CUDA GPU - {cuda_device}")
        elif not cuda_available:
            self.gpu_radio.setEnabled(False)
            self.gpu_radio.setText("CUDA GPU (未偵測到)")

        self.cpu_radio.setChecked(not self.config.use_gpu)
        self.gpu_radio.setChecked(self.config.use_gpu)

        device_layout.addWidget(self.cpu_radio)
        device_layout.addWidget(self.gpu_radio)

        # GPU layers setting
        gpu_layers_layout = QHBoxLayout()
        gpu_layers_layout.addWidget(QLabel("GPU 層數:"))
        self.gpu_layers_spin = QSpinBox()
        self.gpu_layers_spin.setRange(-1, 100)
        self.gpu_layers_spin.setValue(self.config.gpu_layers)
        self.gpu_layers_spin.setToolTip("-1 = 全部層數在 GPU 上運行")
        gpu_layers_layout.addWidget(self.gpu_layers_spin)
        gpu_layers_layout.addWidget(QLabel("(-1 = 全部)"))
        gpu_layers_layout.addStretch()
        device_layout.addLayout(gpu_layers_layout)

        model_layout.addWidget(device_group)
        model_layout.addStretch()

        tabs.addTab(model_tab, "模型設定")

        # Translation settings tab
        trans_tab = QWidget()
        trans_layout = QFormLayout(trans_tab)

        self.context_spin = QSpinBox()
        self.context_spin.setRange(512, 8192)
        self.context_spin.setValue(self.config.context_length)
        self.context_spin.setSingleStep(256)
        trans_layout.addRow("上下文長度:", self.context_spin)

        self.max_tokens_spin = QSpinBox()
        self.max_tokens_spin.setRange(128, 4096)
        self.max_tokens_spin.setValue(self.config.max_tokens)
        self.max_tokens_spin.setSingleStep(128)
        trans_layout.addRow("最大輸出長度:", self.max_tokens_spin)

        self.chunk_size_spin = QSpinBox()
        self.chunk_size_spin.setRange(200, 2000)
        self.chunk_size_spin.setValue(self.config.chunk_size)
        self.chunk_size_spin.setSingleStep(100)
        self.chunk_size_spin.setToolTip("長文件會分段翻譯，此為每段最大字數")
        trans_layout.addRow("分段大小:", self.chunk_size_spin)

        tabs.addTab(trans_tab, "翻譯設定")

        # Document settings tab
        doc_tab = QWidget()
        doc_layout = QVBoxLayout(doc_tab)

        self.pdf_ocr_checkbox = QCheckBox("PDF 使用 OCR 模式（掃描檔）")
        self.pdf_ocr_checkbox.setChecked(self.config.pdf_use_ocr)
        self.pdf_ocr_checkbox.setToolTip("啟用後會將 PDF 頁面轉為圖片再用 OCR 辨識文字，適合掃描的 PDF")
        doc_layout.addWidget(self.pdf_ocr_checkbox)

        ocr_note = QLabel("注意：OCR 模式需要安裝 pymupdf 套件\npip install pymupdf")
        ocr_note.setStyleSheet("color: #666; font-size: 11px;")
        doc_layout.addWidget(ocr_note)

        doc_layout.addStretch()
        tabs.addTab(doc_tab, "文件設定")

        # UI settings tab
        ui_tab = QWidget()
        ui_layout = QVBoxLayout(ui_tab)

        self.floating_checkbox = QCheckBox("啟用漂浮小工具")
        self.floating_checkbox.setChecked(self.config.floating_widget_enabled)
        ui_layout.addWidget(self.floating_checkbox)

        opacity_layout = QHBoxLayout()
        opacity_label = QLabel("懸浮工具透明度")
        self.floating_opacity_slider = QSlider(Qt.Orientation.Horizontal)
        self.floating_opacity_slider.setRange(30, 100)
        self.floating_opacity_slider.setValue(
            max(30, min(100, getattr(self.config, 'floating_widget_opacity', 100)))
        )
        self.floating_opacity_value_label = QLabel(f"{self.floating_opacity_slider.value()}%")
        self.floating_opacity_slider.valueChanged.connect(
            self.on_floating_opacity_changed
        )
        opacity_layout.addWidget(opacity_label)
        opacity_layout.addWidget(self.floating_opacity_slider, 1)
        opacity_layout.addWidget(self.floating_opacity_value_label)
        ui_layout.addLayout(opacity_layout)

        ui_layout.addStretch()
        tabs.addTab(ui_tab, "介面設定")

        layout.addWidget(tabs)

        # Dialog buttons
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok |
            QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def on_floating_opacity_changed(self, value: int):
        """Handle floating opacity slider changes."""
        self.floating_opacity_value_label.setText(f"{value}%")
        self.floating_opacity_preview.emit(value)

    def get_settings(self) -> dict:
        """Get the current settings from the dialog"""
        settings = {
            'context_length': self.context_spin.value(),
            'max_tokens': self.max_tokens_spin.value(),
            'use_gpu': self.gpu_radio.isChecked(),
            'gpu_layers': self.gpu_layers_spin.value(),
            'floating_widget_enabled': self.floating_checkbox.isChecked(),
            'floating_widget_opacity': self.floating_opacity_slider.value(),
            'chunk_size': self.chunk_size_spin.value(),
            'pdf_use_ocr': self.pdf_ocr_checkbox.isChecked(),
        }

        # Get selected model
        for model_type, radio in self.model_radios.items():
            if radio.isChecked():
                settings['model_type'] = model_type
                break

        return settings


class DropArea(QTextEdit):
    """Text edit with drag and drop support"""
    file_dropped = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAcceptDrops(True)
        self.setPlaceholderText("在此輸入文字或拖曳檔案...")

    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            # Check if it's a supported file
            for url in event.mimeData().urls():
                if url.isLocalFile():
                    file_path = url.toLocalFile()
                    if FileHandler.is_supported(file_path):
                        event.acceptProposedAction()
                        return
        elif event.mimeData().hasText():
            event.acceptProposedAction()
            return
        event.ignore()

    def dropEvent(self, event: QDropEvent):
        if event.mimeData().hasUrls():
            for url in event.mimeData().urls():
                if url.isLocalFile():
                    file_path = url.toLocalFile()
                    if FileHandler.is_supported(file_path):
                        self.file_dropped.emit(file_path)
                        event.acceptProposedAction()
                        return
        elif event.mimeData().hasText():
            self.insertPlainText(event.mimeData().text())
            event.acceptProposedAction()
            return
        event.ignore()


class MainWindow(QMainWindow):
    """Main application window"""

    def __init__(self):
        super().__init__()
        self.config = AppConfig.load()
        self.manager = TranslationManager()
        self.current_worker = None
        self.model_warmup_worker = None
        self.floating_widget = None
        self.current_file_content = None  # For format preservation
        self.current_file_path = None

        self.setup_ui()
        self.setup_menu()
        self.setup_statusbar()
        QTimer.singleShot(100, self.preload_model_in_background)

        # Check if floating widget should be shown
        if self.config.floating_widget_enabled:
            QTimer.singleShot(500, self.show_floating_widget)

    def setup_ui(self):
        """Setup the main UI"""
        self.setWindowTitle(f"{APP_NAME} v{APP_VERSION}")
        self.resize(self.config.main_window_width, self.config.main_window_height)

        # Central widget
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)

        # Language selection bar
        lang_bar = QHBoxLayout()

        lang_bar.addWidget(QLabel("來源語言:"))
        self.source_lang_combo = QComboBox()
        for code, name in SUPPORTED_LANGUAGES.items():
            self.source_lang_combo.addItem(f"{name} ({code})", code)
        self.source_lang_combo.setCurrentIndex(
            list(SUPPORTED_LANGUAGES.keys()).index(self.config.source_lang)
            if self.config.source_lang in SUPPORTED_LANGUAGES else 0
        )
        lang_bar.addWidget(self.source_lang_combo)

        # Swap button
        swap_btn = QPushButton("⇄")
        swap_btn.setFixedWidth(40)
        swap_btn.clicked.connect(self.swap_languages)
        lang_bar.addWidget(swap_btn)

        lang_bar.addWidget(QLabel("目標語言:"))
        self.target_lang_combo = QComboBox()
        for code, name in SUPPORTED_LANGUAGES.items():
            self.target_lang_combo.addItem(f"{name} ({code})", code)
        self.target_lang_combo.setCurrentIndex(
            list(SUPPORTED_LANGUAGES.keys()).index(self.config.target_lang)
            if self.config.target_lang in SUPPORTED_LANGUAGES else 1
        )
        lang_bar.addWidget(self.target_lang_combo)

        lang_bar.addStretch()
        layout.addLayout(lang_bar)

        # Text areas
        splitter = QSplitter(Qt.Orientation.Horizontal)

        # Source text area
        source_frame = QFrame()
        source_layout = QVBoxLayout(source_frame)
        source_layout.setContentsMargins(0, 0, 0, 0)

        source_header = QHBoxLayout()
        source_header.addWidget(QLabel("原文"))
        self.clear_source_btn = QPushButton("清除")
        self.clear_source_btn.clicked.connect(lambda: self.source_text.clear())
        source_header.addWidget(self.clear_source_btn)
        source_layout.addLayout(source_header)

        self.source_text = DropArea()
        self.source_text.file_dropped.connect(self.load_file)
        source_layout.addWidget(self.source_text)

        splitter.addWidget(source_frame)

        # Target text area
        target_frame = QFrame()
        target_layout = QVBoxLayout(target_frame)
        target_layout.setContentsMargins(0, 0, 0, 0)

        target_header = QHBoxLayout()
        target_header.addWidget(QLabel("譯文"))
        self.copy_btn = QPushButton("複製")
        self.copy_btn.clicked.connect(self.copy_translation)
        target_header.addWidget(self.copy_btn)
        target_layout.addLayout(target_header)

        self.target_text = QTextEdit()
        self.target_text.setReadOnly(True)
        self.target_text.setPlaceholderText("翻譯結果將顯示在此...")
        target_layout.addWidget(self.target_text)

        splitter.addWidget(target_frame)
        splitter.setSizes([400, 400])

        layout.addWidget(splitter)

        # Progress bar
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        layout.addWidget(self.progress_bar)

        # Action buttons
        btn_layout = QHBoxLayout()

        self.translate_btn = QPushButton("翻譯")
        self.translate_btn.setMinimumHeight(40)
        self.translate_btn.clicked.connect(self.start_translation)
        btn_layout.addWidget(self.translate_btn)

        self.screenshot_btn = QPushButton("📷 截圖翻譯")
        self.screenshot_btn.setMinimumHeight(40)
        self.screenshot_btn.clicked.connect(self.screenshot_translate)
        btn_layout.addWidget(self.screenshot_btn)

        self.open_file_btn = QPushButton("📁 開啟檔案")
        self.open_file_btn.setMinimumHeight(40)
        self.open_file_btn.clicked.connect(self.open_file_dialog)
        btn_layout.addWidget(self.open_file_btn)

        self.save_btn = QPushButton("💾 儲存譯文")
        self.save_btn.setMinimumHeight(40)
        self.save_btn.clicked.connect(self.save_translation)
        btn_layout.addWidget(self.save_btn)

        self.floating_btn = QPushButton("🔲 懸浮視窗")
        self.floating_btn.setMinimumHeight(40)
        self.floating_btn.clicked.connect(self.show_floating_widget)
        self.floating_btn.setToolTip("顯示/隱藏懸浮翻譯工具")
        btn_layout.addWidget(self.floating_btn)

        layout.addLayout(btn_layout)

    def setup_menu(self):
        """Setup menu bar"""
        menubar = self.menuBar()

        # File menu
        file_menu = menubar.addMenu("檔案(&F)")

        open_action = QAction("開啟檔案(&O)", self)
        open_action.setShortcut("Ctrl+O")
        open_action.triggered.connect(self.open_file_dialog)
        file_menu.addAction(open_action)

        save_action = QAction("儲存譯文(&S)", self)
        save_action.setShortcut("Ctrl+S")
        save_action.triggered.connect(self.save_translation)
        file_menu.addAction(save_action)

        file_menu.addSeparator()

        exit_action = QAction("結束(&X)", self)
        exit_action.setShortcut("Ctrl+Q")
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)

        # Edit menu
        edit_menu = menubar.addMenu("編輯(&E)")

        clear_action = QAction("清除全部(&C)", self)
        clear_action.triggered.connect(self.clear_all)
        edit_menu.addAction(clear_action)

        copy_action = QAction("複製譯文(&Y)", self)
        copy_action.setShortcut("Ctrl+Shift+C")
        copy_action.triggered.connect(self.copy_translation)
        edit_menu.addAction(copy_action)

        # Tools menu
        tools_menu = menubar.addMenu("工具(&T)")

        screenshot_action = QAction("截圖翻譯(&S)", self)
        screenshot_action.setShortcut("Ctrl+Shift+S")
        screenshot_action.triggered.connect(self.screenshot_translate)
        tools_menu.addAction(screenshot_action)

        floating_action = QAction("顯示漂浮工具(&F)", self)
        floating_action.triggered.connect(self.show_floating_widget)
        tools_menu.addAction(floating_action)

        tools_menu.addSeparator()

        settings_action = QAction("設定(&O)", self)
        settings_action.setShortcut("Ctrl+,")
        settings_action.triggered.connect(self.show_settings)
        tools_menu.addAction(settings_action)

        # Help menu
        help_menu = menubar.addMenu("說明(&H)")

        about_action = QAction("關於(&A)", self)
        about_action.triggered.connect(self.show_about)
        help_menu.addAction(about_action)

    def setup_statusbar(self):
        """Setup status bar"""
        self.statusbar = QStatusBar()
        self.setStatusBar(self.statusbar)
        self.statusbar.showMessage("就緒")

    def preload_model_in_background(self):
        """Preload model in a background worker right after startup."""
        if self.model_warmup_worker and self.model_warmup_worker.isRunning():
            return

        self.model_warmup_worker = ModelWarmupWorker(self.manager)
        self.model_warmup_worker.progress.connect(self.on_model_warmup_progress)
        self.model_warmup_worker.completed.connect(self.on_model_warmup_finished)
        self.model_warmup_worker.error.connect(self.on_model_warmup_error)
        self.model_warmup_worker.start()

    def on_model_warmup_progress(self, message: str, current: int, total: int):
        """Handle model warmup progress updates."""
        if self.current_worker and self.current_worker.isRunning():
            return
        self.statusbar.showMessage(message)

    def on_model_warmup_finished(self, success: bool):
        """Handle model warmup completion."""
        self.model_warmup_worker = None
        if self.current_worker and self.current_worker.isRunning():
            return
        if success:
            self.statusbar.showMessage("模型已預載完成")
        else:
            self.statusbar.showMessage("模型預載失敗，翻譯時會重試")

    def on_model_warmup_error(self, error: str):
        """Handle model warmup failure."""
        self.model_warmup_worker = None
        if self.current_worker and self.current_worker.isRunning():
            return
        self.statusbar.showMessage(f"模型預載錯誤: {error}")

    def swap_languages(self):
        """Swap source and target languages"""
        source_idx = self.source_lang_combo.currentIndex()
        target_idx = self.target_lang_combo.currentIndex()
        self.source_lang_combo.setCurrentIndex(target_idx)
        self.target_lang_combo.setCurrentIndex(source_idx)

    def start_translation(self):
        """Start translation in background thread"""
        text = self.source_text.toPlainText().strip()
        if not text:
            QMessageBox.warning(self, "警告", "請輸入要翻譯的文字")
            return

        source_lang = self.source_lang_combo.currentData()
        target_lang = self.target_lang_combo.currentData()

        # Check if text is long and using CPU - warn user
        estimated_chunks = len(text) // self.config.chunk_size + 1
        if estimated_chunks > 3 and not self.config.use_gpu:
            reply = QMessageBox.question(
                self, "長文警告",
                f"文本較長（約 {len(text)} 字，預計分 {estimated_chunks} 段翻譯）。\n\n"
                f"目前使用 CPU 模式，翻譯可能需要較長時間。\n\n"
                f"建議：\n"
                f"• 使用 GPU 可大幅加速\n"
                f"• 或將文本分成較小段落\n\n"
                f"是否繼續？",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No
            )
            if reply != QMessageBox.StandardButton.Yes:
                return

        # Disable UI during translation
        self.translate_btn.setEnabled(False)
        self.progress_bar.setVisible(True)
        self.progress_bar.setRange(0, 0)  # Indeterminate
        self.statusbar.showMessage("翻譯中...")

        # Start worker thread with chunk size from config
        self.current_worker = TranslationWorker(
            self.manager, text, source_lang, target_lang,
            chunk_size=self.config.chunk_size
        )
        self.current_worker.finished.connect(self.on_translation_finished)
        self.current_worker.progress.connect(self.on_translation_progress)
        self.current_worker.error.connect(self.on_translation_error)
        self.current_worker.start()

    def on_translation_progress(self, message: str, current: int, total: int):
        """Handle translation progress updates"""
        self.statusbar.showMessage(message)
        if total > 0:
            self.progress_bar.setRange(0, total)
            self.progress_bar.setValue(current)
        else:
            self.progress_bar.setRange(0, 0)

    def on_translation_finished(self, result: TranslationResult):
        """Handle translation completion"""
        self.translate_btn.setEnabled(True)
        self.progress_bar.setVisible(False)

        if result.success:
            self.target_text.setPlainText(result.translated_text)
            self.statusbar.showMessage("翻譯完成")
        else:
            QMessageBox.warning(self, "翻譯失敗", result.error_message or "未知錯誤")
            self.statusbar.showMessage("翻譯失敗")

    def on_translation_error(self, error: str):
        """Handle translation error"""
        self.translate_btn.setEnabled(True)
        self.progress_bar.setVisible(False)
        QMessageBox.critical(self, "錯誤", error)
        self.statusbar.showMessage("發生錯誤")

    def load_file(self, file_path: str):
        """Load content from a file"""
        # Check if PDF OCR mode is enabled
        use_ocr = self.config.pdf_use_ocr and file_path.lower().endswith('.pdf')

        if use_ocr:
            self.statusbar.showMessage("正在使用 OCR 讀取 PDF...")
            QApplication.processEvents()

        result = FileHandler.read_file(file_path, use_ocr=use_ocr)
        if result.success:
            self.source_text.setPlainText(result.content)
            self.current_file_content = result  # Store for format preservation
            self.current_file_path = file_path
            self.statusbar.showMessage(f"已載入: {file_path}")
        else:
            QMessageBox.warning(self, "載入失敗", result.error_message)
            self.current_file_content = None
            self.current_file_path = None

    def open_file_dialog(self):
        """Open file dialog to select a file"""
        extensions = FileHandler.get_supported_extensions()
        filter_str = "支援的檔案 (" + " ".join(f"*{ext}" for ext in extensions) + ")"

        file_path, _ = QFileDialog.getOpenFileName(
            self, "開啟檔案", "", filter_str
        )
        if file_path:
            self.load_file(file_path)

    def save_translation(self):
        """Save translation to file"""
        text = self.target_text.toPlainText().strip()
        if not text:
            QMessageBox.warning(self, "警告", "沒有可儲存的譯文")
            return

        # Suggest same format as original file if available
        default_name = ""
        filter_str = "文字檔案 (*.txt);;Word 文件 (*.docx);;SRT 字幕 (*.srt);;VTT 字幕 (*.vtt)"

        if hasattr(self, 'current_file_path') and self.current_file_path:
            default_name = FileHandler.get_output_path(self.current_file_path)

        file_path, _ = QFileDialog.getSaveFileName(
            self, "儲存譯文", default_name, filter_str
        )
        if file_path:
            # Pass original content for format preservation
            original = getattr(self, 'current_file_content', None)
            if FileHandler.write_file(file_path, text, original):
                self.statusbar.showMessage(f"已儲存: {file_path}")
            else:
                QMessageBox.warning(self, "儲存失敗", "無法儲存檔案")

    def copy_translation(self):
        """Copy translation to clipboard"""
        text = self.target_text.toPlainText()
        if text:
            QApplication.clipboard().setText(text)
            self.statusbar.showMessage("已複製到剪貼簿")

    def clear_all(self):
        """Clear all text areas"""
        self.source_text.clear()
        self.target_text.clear()

    def screenshot_translate(self):
        """Capture screenshot, OCR, and translate"""
        from screenshot import capture_selected_region

        # Hide window temporarily
        self.hide()
        QApplication.processEvents()

        # Small delay to ensure window is hidden
        import time
        time.sleep(0.3)

        result = capture_selected_region()

        # Show window again
        self.show()
        self.activateWindow()

        if not result.success:
            if result.error_message != "Selection cancelled":
                QMessageBox.warning(self, "截圖失敗", result.error_message)
            return

        # Perform OCR on the captured image
        try:
            from ocr import extract_text_from_image

            self.statusbar.showMessage("正在識別文字...")
            QApplication.processEvents()

            ocr_result = extract_text_from_image(result.image)

            if not ocr_result.success:
                QMessageBox.warning(
                    self, "OCR 失敗",
                    f"文字識別失敗：{ocr_result.error_message}\n\n"
                    "請確認已安裝 easyocr：pip install easyocr"
                )
                return

            if not ocr_result.text.strip():
                QMessageBox.information(self, "OCR 結果", "未識別到文字")
                return

            # Put OCR text in source and start translation
            self.source_text.setPlainText(ocr_result.text)
            self.statusbar.showMessage(f"識別完成 (置信度: {ocr_result.confidence:.1%})")

            # Auto-start translation
            self.start_translation()

        except ImportError:
            QMessageBox.warning(
                self, "缺少 OCR 套件",
                "請安裝 EasyOCR 套件：\n\n"
                "pip install easyocr\n\n"
                "首次使用會自動下載語言模型"
            )
        except Exception as e:
            QMessageBox.warning(
                self, "OCR 錯誤",
                f"OCR 處理時發生錯誤：\n\n{str(e)}"
            )

    def show_floating_widget(self):
        """Show the floating translation widget"""
        if self.floating_widget is None:
            from floating_widget import FloatingWidget
            self.floating_widget = FloatingWidget(self.manager, self.config)
            self.floating_widget.translate_requested.connect(self.handle_floating_translate)
            self.floating_widget.send_to_main.connect(self.handle_send_to_main)

        self.floating_widget.show()
        self.floating_widget.activateWindow()

    def handle_floating_translate(self, text: str, source_lang: str, target_lang: str):
        """Handle translation request from floating widget"""
        self.source_text.setPlainText(text)

        # Find and set language indices
        source_codes = list(SUPPORTED_LANGUAGES.keys())
        target_codes = list(SUPPORTED_LANGUAGES.keys())

        if source_lang in source_codes:
            self.source_lang_combo.setCurrentIndex(source_codes.index(source_lang))
        if target_lang in target_codes:
            self.target_lang_combo.setCurrentIndex(target_codes.index(target_lang))

        self.show()
        self.activateWindow()
        self.start_translation()

    def handle_send_to_main(self, source: str, translated: str):
        """Handle send to main window from floating widget"""
        if source:
            self.source_text.setPlainText(source)
        if translated:
            self.target_text.setPlainText(translated)
        self.show()
        self.activateWindow()
        self.statusbar.showMessage("已從懸浮視窗接收內容")

    def show_settings(self):
        """Show settings dialog"""
        dialog = SettingsDialog(self.config, self)
        original_floating_opacity = getattr(self.config, 'floating_widget_opacity', 100)

        if self.floating_widget:
            dialog.floating_opacity_preview.connect(
                self.floating_widget.apply_opacity_value
            )

        if dialog.exec() == QDialog.DialogCode.Accepted:
            settings = dialog.get_settings()

            # Check if model changed
            model_changed = settings.get('model_type') != self.config.model_type
            device_changed = settings.get('use_gpu') != self.config.use_gpu

            # Update config
            for key, value in settings.items():
                if hasattr(self.config, key):
                    setattr(self.config, key, value)
            self.config.save()

            if self.floating_widget:
                self.floating_widget.refresh_from_config()

            # Apply changes
            if model_changed:
                self.manager.switch_model(self.config.model_type)
                QMessageBox.information(
                    self, "模型已變更",
                    "已切換至新模型。下次翻譯時將自動下載（如果需要）。"
                )
            elif device_changed:
                self.manager.switch_device(self.config.use_gpu, self.config.gpu_layers)

            if model_changed or device_changed:
                QTimer.singleShot(100, self.preload_model_in_background)

            self.statusbar.showMessage("設定已儲存")
        elif self.floating_widget:
            self.floating_widget.apply_opacity_value(original_floating_opacity)

    def show_about(self):
        """Show about dialog"""
        QMessageBox.about(
            self, f"關於 {APP_NAME}",
            f"<h3>{APP_NAME}</h3>"
            f"<p>版本: {APP_VERSION}</p>"
            f"<p>使用 TranslateGemma 模型的本地翻譯工具</p>"
            f"<p>支援 55 種語言翻譯</p>"
            f"<hr>"
            f"<p>模型來源: Google TranslateGemma</p>"
            f"<p>量化版本: mradermacher/translategemma-4b-it-GGUF</p>"
        )

    def closeEvent(self, event):
        """Handle window close event"""
        # Save window size
        self.config.main_window_width = self.width()
        self.config.main_window_height = self.height()
        self.config.save()

        # Close floating widget
        if self.floating_widget:
            self.floating_widget.close()

        event.accept()


def run_app():
    """Run the application"""
    QLoggingCategory.setFilterRules("qt.text.font.db.warning=false")

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(APP_VERSION)

    # Set default font for Chinese support
    font = QFont("Microsoft JhengHei", 10)
    app.setFont(font)

    window = MainWindow()
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    run_app()
