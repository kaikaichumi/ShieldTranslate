"""
OCR (Optical Character Recognition) module for extracting text from images
"""
import io
from typing import Optional, List
from dataclasses import dataclass
from PIL import Image


@dataclass
class OCRResult:
    """OCR result container"""
    success: bool
    text: str
    confidence: float = 0.0
    error_message: Optional[str] = None


class OCREngine:
    """OCR engine using EasyOCR"""

    def __init__(self):
        self._reader = None
        self._languages = ['ch_sim', 'en']  # Default: Simplified Chinese + English

    def set_languages(self, languages: List[str]):
        """
        Set OCR languages

        Common language codes:
        - 'ch_sim': Simplified Chinese
        - 'ch_tra': Traditional Chinese
        - 'en': English
        - 'ja': Japanese
        - 'ko': Korean
        """
        if self._languages != languages:
            self._languages = languages
            self._reader = None  # Force reload with new languages

    def _ensure_reader(self):
        """Ensure the OCR reader is loaded"""
        if self._reader is None:
            try:
                import easyocr
                print(f"Loading EasyOCR with languages: {self._languages}")
                self._reader = easyocr.Reader(self._languages, gpu=False)
                print("EasyOCR loaded successfully")
            except ImportError as e:
                import sys
                raise ImportError(
                    f"EasyOCR is not installed. Please install it with:\n"
                    f"pip install easyocr\n\n"
                    f"Python: {sys.executable}\n"
                    f"Error: {e}"
                )
            except Exception as e:
                raise RuntimeError(f"Failed to load EasyOCR: {e}")

    def extract_text(self, image: Image.Image) -> OCRResult:
        """
        Extract text from a PIL Image

        Args:
            image: PIL Image object

        Returns:
            OCRResult with extracted text
        """
        try:
            self._ensure_reader()

            # Convert PIL Image to bytes for EasyOCR
            img_byte_arr = io.BytesIO()
            image.save(img_byte_arr, format='PNG')
            img_byte_arr = img_byte_arr.getvalue()

            # Run OCR
            results = self._reader.readtext(img_byte_arr)

            if not results:
                return OCRResult(
                    success=True,
                    text="",
                    confidence=0.0
                )

            # Combine all detected text
            texts = []
            total_confidence = 0.0

            for (bbox, text, confidence) in results:
                texts.append(text)
                total_confidence += confidence

            combined_text = ' '.join(texts)
            avg_confidence = total_confidence / len(results) if results else 0.0

            return OCRResult(
                success=True,
                text=combined_text,
                confidence=avg_confidence
            )

        except ImportError as e:
            return OCRResult(
                success=False,
                text="",
                error_message=str(e)
            )
        except Exception as e:
            return OCRResult(
                success=False,
                text="",
                error_message=f"OCR failed: {str(e)}"
            )

    def extract_text_from_file(self, file_path: str) -> OCRResult:
        """
        Extract text from an image file

        Args:
            file_path: Path to the image file

        Returns:
            OCRResult with extracted text
        """
        try:
            image = Image.open(file_path)
            return self.extract_text(image)
        except Exception as e:
            return OCRResult(
                success=False,
                text="",
                error_message=f"Failed to open image: {str(e)}"
            )


# Global OCR engine instance
_ocr_engine: Optional[OCREngine] = None


def get_ocr_engine() -> OCREngine:
    """Get the global OCR engine instance"""
    global _ocr_engine
    if _ocr_engine is None:
        _ocr_engine = OCREngine()
    return _ocr_engine


def extract_text_from_image(image: Image.Image, languages: Optional[List[str]] = None) -> OCRResult:
    """
    Convenience function to extract text from an image

    Args:
        image: PIL Image object
        languages: Optional list of language codes

    Returns:
        OCRResult with extracted text
    """
    engine = get_ocr_engine()
    if languages:
        engine.set_languages(languages)
    return engine.extract_text(image)
