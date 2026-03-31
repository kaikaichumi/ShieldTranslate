"""
Screenshot capture utility with region selection
"""
import sys
from typing import Optional, Tuple
from dataclasses import dataclass
from PIL import Image
import mss
import mss.tools


@dataclass
class ScreenshotResult:
    """Screenshot result container"""
    success: bool
    image: Optional[Image.Image] = None
    region: Optional[Tuple[int, int, int, int]] = None  # x, y, width, height
    error_message: Optional[str] = None


class ScreenCapture:
    """Screen capture utility"""

    @staticmethod
    def capture_full_screen(monitor_index: int = 0) -> ScreenshotResult:
        """
        Capture the full screen

        Args:
            monitor_index: Index of the monitor (0 = all monitors, 1 = first monitor, etc.)

        Returns:
            ScreenshotResult with the captured image
        """
        try:
            with mss.mss() as sct:
                monitors = sct.monitors
                if monitor_index >= len(monitors):
                    monitor_index = 0

                monitor = monitors[monitor_index]
                screenshot = sct.grab(monitor)

                # Convert to PIL Image
                img = Image.frombytes(
                    'RGB',
                    (screenshot.width, screenshot.height),
                    screenshot.rgb
                )

                return ScreenshotResult(
                    success=True,
                    image=img,
                    region=(monitor['left'], monitor['top'], monitor['width'], monitor['height'])
                )
        except Exception as e:
            return ScreenshotResult(
                success=False,
                error_message=str(e)
            )

    @staticmethod
    def capture_region(x: int, y: int, width: int, height: int) -> ScreenshotResult:
        """
        Capture a specific region of the screen

        Args:
            x: Left coordinate
            y: Top coordinate
            width: Width of the region
            height: Height of the region

        Returns:
            ScreenshotResult with the captured image
        """
        try:
            with mss.mss() as sct:
                region = {
                    'left': x,
                    'top': y,
                    'width': width,
                    'height': height
                }
                screenshot = sct.grab(region)

                # Convert to PIL Image
                img = Image.frombytes(
                    'RGB',
                    (screenshot.width, screenshot.height),
                    screenshot.rgb
                )

                return ScreenshotResult(
                    success=True,
                    image=img,
                    region=(x, y, width, height)
                )
        except Exception as e:
            return ScreenshotResult(
                success=False,
                error_message=str(e)
            )

    @staticmethod
    def get_monitors() -> list[dict]:
        """Get list of available monitors"""
        with mss.mss() as sct:
            return [
                {
                    'index': i,
                    'left': m['left'],
                    'top': m['top'],
                    'width': m['width'],
                    'height': m['height']
                }
                for i, m in enumerate(sct.monitors)
            ]

    @staticmethod
    def save_screenshot(image: Image.Image, path: str, format: str = 'PNG') -> bool:
        """
        Save screenshot to file

        Args:
            image: PIL Image to save
            path: Output file path
            format: Image format (PNG, JPEG, etc.)

        Returns:
            True if successful
        """
        try:
            image.save(path, format=format)
            return True
        except Exception as e:
            print(f"Error saving screenshot: {e}")
            return False


class RegionSelector:
    """
    Screen region selector using PyQt6
    Creates a semi-transparent overlay for selecting a region
    """

    def __init__(self):
        self.selected_region: Optional[Tuple[int, int, int, int]] = None

    def select_region(self) -> Optional[Tuple[int, int, int, int]]:
        """
        Open region selection overlay and return selected region

        Returns:
            Tuple of (x, y, width, height) or None if cancelled
        """
        from PyQt6.QtWidgets import QApplication, QWidget
        from PyQt6.QtCore import Qt, QRect, QPoint
        from PyQt6.QtGui import QPainter, QColor, QPen, QGuiApplication

        app = QApplication.instance()
        if app is None:
            app = QApplication(sys.argv)

        class SelectionOverlay(QWidget):
            def __init__(self, parent_selector):
                super().__init__()
                self.parent_selector = parent_selector
                self.start_pos = None
                self.end_pos = None
                self.is_selecting = False

                # Get the combined geometry of all screens
                screens = QGuiApplication.screens()
                combined_rect = QRect()
                for screen in screens:
                    combined_rect = combined_rect.united(screen.geometry())

                self.setGeometry(combined_rect)
                self.setWindowFlags(
                    Qt.WindowType.FramelessWindowHint |
                    Qt.WindowType.WindowStaysOnTopHint |
                    Qt.WindowType.Tool
                )
                self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
                self.setCursor(Qt.CursorShape.CrossCursor)
                self.setMouseTracking(True)

            def paintEvent(self, event):
                painter = QPainter(self)

                # Semi-transparent overlay
                painter.fillRect(self.rect(), QColor(0, 0, 0, 100))

                if self.start_pos and self.end_pos:
                    # Calculate selection rectangle
                    x1 = min(self.start_pos.x(), self.end_pos.x())
                    y1 = min(self.start_pos.y(), self.end_pos.y())
                    x2 = max(self.start_pos.x(), self.end_pos.x())
                    y2 = max(self.start_pos.y(), self.end_pos.y())

                    selection_rect = QRect(x1, y1, x2 - x1, y2 - y1)

                    # Clear the selection area (make it transparent)
                    painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Clear)
                    painter.fillRect(selection_rect, Qt.GlobalColor.transparent)

                    # Draw selection border
                    painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
                    pen = QPen(QColor(0, 120, 215), 2)
                    painter.setPen(pen)
                    painter.drawRect(selection_rect)

                    # Draw size info
                    size_text = f"{x2 - x1} x {y2 - y1}"
                    painter.setPen(QColor(255, 255, 255))
                    painter.drawText(x1 + 5, y1 - 5, size_text)

            def mousePressEvent(self, event):
                if event.button() == Qt.MouseButton.LeftButton:
                    self.start_pos = event.globalPosition().toPoint()
                    self.end_pos = self.start_pos
                    self.is_selecting = True
                    self.update()

            def mouseMoveEvent(self, event):
                if self.is_selecting:
                    self.end_pos = event.globalPosition().toPoint()
                    self.update()

            def mouseReleaseEvent(self, event):
                if event.button() == Qt.MouseButton.LeftButton and self.is_selecting:
                    self.is_selecting = False
                    self.end_pos = event.globalPosition().toPoint()

                    # Calculate final region
                    x1 = min(self.start_pos.x(), self.end_pos.x())
                    y1 = min(self.start_pos.y(), self.end_pos.y())
                    x2 = max(self.start_pos.x(), self.end_pos.x())
                    y2 = max(self.start_pos.y(), self.end_pos.y())

                    width = x2 - x1
                    height = y2 - y1

                    if width > 10 and height > 10:
                        self.parent_selector.selected_region = (x1, y1, width, height)

                    self.close()

            def keyPressEvent(self, event):
                if event.key() == Qt.Key.Key_Escape:
                    self.parent_selector.selected_region = None
                    self.close()

        overlay = SelectionOverlay(self)
        overlay.showFullScreen()
        overlay.activateWindow()

        # Wait for selection
        while overlay.isVisible():
            app.processEvents()

        return self.selected_region


def capture_selected_region() -> ScreenshotResult:
    """
    Open region selector and capture the selected area

    Returns:
        ScreenshotResult with the captured image
    """
    selector = RegionSelector()
    region = selector.select_region()

    if region is None:
        return ScreenshotResult(
            success=False,
            error_message="Selection cancelled"
        )

    x, y, width, height = region
    return ScreenCapture.capture_region(x, y, width, height)
