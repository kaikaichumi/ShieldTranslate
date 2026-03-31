"""
File handler for reading and writing various document formats
With support for format preservation and PDF OCR
"""
import os
import re
from pathlib import Path
from typing import Optional, List, Callable
from dataclasses import dataclass, field


@dataclass
class FileContent:
    """Container for file content"""
    success: bool
    content: str
    file_path: str
    file_type: str
    error_message: Optional[str] = None
    # For format preservation
    paragraphs: List[str] = field(default_factory=list)
    original_doc: object = None  # Store original document for format preservation


@dataclass
class ChunkInfo:
    """Information about a text chunk"""
    text: str
    start_index: int
    end_index: int
    paragraph_indices: List[int] = field(default_factory=list)


class TextChunker:
    """Split text into chunks for translation"""

    def __init__(self, max_chunk_size: int = 800):
        """
        Initialize chunker

        Args:
            max_chunk_size: Maximum characters per chunk (leave room for prompt)
        """
        self.max_chunk_size = max_chunk_size

    def split_text(self, text: str) -> List[ChunkInfo]:
        """
        Split text into chunks, trying to break at sentence boundaries

        Args:
            text: Text to split

        Returns:
            List of ChunkInfo objects
        """
        if len(text) <= self.max_chunk_size:
            return [ChunkInfo(text=text, start_index=0, end_index=len(text))]

        chunks = []
        current_pos = 0

        while current_pos < len(text):
            # Calculate end position for this chunk
            end_pos = min(current_pos + self.max_chunk_size, len(text))

            # If not at the end, try to find a good break point
            if end_pos < len(text):
                # Look for sentence endings (。.!?！？\n)
                break_chars = ['。', '.', '!', '?', '！', '？', '\n', '；', ';']
                best_break = -1

                # Search backwards from end_pos for a break point
                search_start = max(current_pos + self.max_chunk_size // 2, current_pos)
                for i in range(end_pos - 1, search_start - 1, -1):
                    if text[i] in break_chars:
                        best_break = i + 1
                        break

                if best_break > current_pos:
                    end_pos = best_break

            chunk_text = text[current_pos:end_pos].strip()
            if chunk_text:
                chunks.append(ChunkInfo(
                    text=chunk_text,
                    start_index=current_pos,
                    end_index=end_pos
                ))

            current_pos = end_pos

        return chunks

    def split_paragraphs(self, paragraphs: List[str]) -> List[ChunkInfo]:
        """
        Split paragraphs into chunks, preserving paragraph boundaries

        Args:
            paragraphs: List of paragraphs

        Returns:
            List of ChunkInfo objects with paragraph indices
        """
        chunks = []
        current_chunk_text = []
        current_chunk_indices = []
        current_size = 0

        for i, para in enumerate(paragraphs):
            para_size = len(para)

            # If single paragraph exceeds max size, split it
            if para_size > self.max_chunk_size:
                # First, flush current chunk if any
                if current_chunk_text:
                    chunks.append(ChunkInfo(
                        text='\n\n'.join(current_chunk_text),
                        start_index=0,
                        end_index=0,
                        paragraph_indices=current_chunk_indices.copy()
                    ))
                    current_chunk_text = []
                    current_chunk_indices = []
                    current_size = 0

                # Split the large paragraph
                sub_chunks = self.split_text(para)
                for j, sub in enumerate(sub_chunks):
                    # Use negative indices for split paragraphs
                    chunks.append(ChunkInfo(
                        text=sub.text,
                        start_index=sub.start_index,
                        end_index=sub.end_index,
                        paragraph_indices=[i] if j == 0 else [-i - 1]  # Mark continuation
                    ))
            else:
                # Check if adding this paragraph exceeds limit
                if current_size + para_size + 2 > self.max_chunk_size and current_chunk_text:
                    # Flush current chunk
                    chunks.append(ChunkInfo(
                        text='\n\n'.join(current_chunk_text),
                        start_index=0,
                        end_index=0,
                        paragraph_indices=current_chunk_indices.copy()
                    ))
                    current_chunk_text = []
                    current_chunk_indices = []
                    current_size = 0

                current_chunk_text.append(para)
                current_chunk_indices.append(i)
                current_size += para_size + 2

        # Flush remaining
        if current_chunk_text:
            chunks.append(ChunkInfo(
                text='\n\n'.join(current_chunk_text),
                start_index=0,
                end_index=0,
                paragraph_indices=current_chunk_indices.copy()
            ))

        return chunks


class FileHandler:
    """Handle reading and writing various file formats"""

    SUPPORTED_EXTENSIONS = {
        '.txt': 'text',
        '.md': 'text',
        '.json': 'text',
        '.xml': 'text',
        '.html': 'text',
        '.htm': 'text',
        '.csv': 'text',
        '.docx': 'docx',
        '.pdf': 'pdf',
        '.srt': 'srt',
        '.vtt': 'vtt',
    }

    @classmethod
    def is_supported(cls, file_path: str) -> bool:
        """Check if file type is supported"""
        ext = Path(file_path).suffix.lower()
        return ext in cls.SUPPORTED_EXTENSIONS

    @classmethod
    def get_supported_extensions(cls) -> list[str]:
        """Get list of supported file extensions"""
        return list(cls.SUPPORTED_EXTENSIONS.keys())

    @classmethod
    def read_file(cls, file_path: str, use_ocr: bool = False) -> FileContent:
        """
        Read content from a file

        Args:
            file_path: Path to the file
            use_ocr: For PDF files, use OCR instead of text extraction

        Returns:
            FileContent object with the file content
        """
        path = Path(file_path)

        if not path.exists():
            return FileContent(
                success=False,
                content="",
                file_path=file_path,
                file_type="unknown",
                error_message=f"File not found: {file_path}"
            )

        ext = path.suffix.lower()
        if ext not in cls.SUPPORTED_EXTENSIONS:
            return FileContent(
                success=False,
                content="",
                file_path=file_path,
                file_type="unknown",
                error_message=f"Unsupported file type: {ext}"
            )

        file_type = cls.SUPPORTED_EXTENSIONS[ext]

        try:
            if file_type == 'text' or file_type == 'srt' or file_type == 'vtt':
                return cls._read_text_file(file_path, file_type)
            elif file_type == 'docx':
                return cls._read_docx_file(file_path)
            elif file_type == 'pdf':
                if use_ocr:
                    return cls._read_pdf_with_ocr(file_path)
                else:
                    return cls._read_pdf_file(file_path)
            else:
                return FileContent(
                    success=False,
                    content="",
                    file_path=file_path,
                    file_type=file_type,
                    error_message=f"Handler not implemented for: {file_type}"
                )
        except Exception as e:
            return FileContent(
                success=False,
                content="",
                file_path=file_path,
                file_type=file_type,
                error_message=str(e)
            )

    @classmethod
    def _read_text_file(cls, file_path: str, file_type: str) -> FileContent:
        """Read a plain text file"""
        encodings = ['utf-8', 'utf-8-sig', 'gbk', 'big5', 'latin-1']

        for encoding in encodings:
            try:
                with open(file_path, 'r', encoding=encoding) as f:
                    content = f.read()

                # Split into paragraphs for chunking
                paragraphs = [p.strip() for p in content.split('\n\n') if p.strip()]

                return FileContent(
                    success=True,
                    content=content,
                    file_path=file_path,
                    file_type=file_type,
                    paragraphs=paragraphs
                )
            except UnicodeDecodeError:
                continue

        return FileContent(
            success=False,
            content="",
            file_path=file_path,
            file_type=file_type,
            error_message="Unable to decode file with supported encodings"
        )

    @classmethod
    def _read_docx_file(cls, file_path: str) -> FileContent:
        """Read a Word document with structure preservation"""
        try:
            from docx import Document
        except ImportError:
            return FileContent(
                success=False,
                content="",
                file_path=file_path,
                file_type="docx",
                error_message="python-docx not installed. Run: pip install python-docx"
            )

        doc = Document(file_path)
        paragraphs = [para.text for para in doc.paragraphs if para.text.strip()]
        content = '\n\n'.join(paragraphs)

        return FileContent(
            success=True,
            content=content,
            file_path=file_path,
            file_type="docx",
            paragraphs=paragraphs,
            original_doc=doc  # Keep for format preservation
        )

    @classmethod
    def _read_pdf_file(cls, file_path: str) -> FileContent:
        """Read a PDF document using text extraction"""
        try:
            import PyPDF2
        except ImportError:
            return FileContent(
                success=False,
                content="",
                file_path=file_path,
                file_type="pdf",
                error_message="PyPDF2 not installed. Run: pip install PyPDF2"
            )

        with open(file_path, 'rb') as f:
            reader = PyPDF2.PdfReader(f)
            text_parts = []
            for page in reader.pages:
                text = page.extract_text()
                if text:
                    text_parts.append(text.strip())

        content = '\n\n'.join(text_parts)
        paragraphs = [p.strip() for p in content.split('\n\n') if p.strip()]

        return FileContent(
            success=True,
            content=content,
            file_path=file_path,
            file_type="pdf",
            paragraphs=paragraphs
        )

    @classmethod
    def _read_pdf_with_ocr(cls, file_path: str) -> FileContent:
        """Read a PDF document using OCR (for scanned PDFs)"""
        try:
            import fitz  # PyMuPDF
        except ImportError:
            return FileContent(
                success=False,
                content="",
                file_path=file_path,
                file_type="pdf",
                error_message="PyMuPDF not installed. Run: pip install pymupdf"
            )

        try:
            from ocr import extract_text_from_image
            from PIL import Image
            import io
        except ImportError as e:
            return FileContent(
                success=False,
                content="",
                file_path=file_path,
                file_type="pdf",
                error_message=f"OCR dependencies not available: {e}"
            )

        doc = fitz.open(file_path)
        text_parts = []

        for page_num in range(len(doc)):
            page = doc[page_num]

            # Render page to image
            pix = page.get_pixmap(matrix=fitz.Matrix(2, 2))  # 2x zoom for better OCR
            img_data = pix.tobytes("png")

            # Convert to PIL Image
            image = Image.open(io.BytesIO(img_data))

            # Run OCR
            ocr_result = extract_text_from_image(image)
            if ocr_result.success and ocr_result.text.strip():
                text_parts.append(ocr_result.text.strip())

        doc.close()

        content = '\n\n'.join(text_parts)
        paragraphs = [p.strip() for p in content.split('\n\n') if p.strip()]

        return FileContent(
            success=True,
            content=content,
            file_path=file_path,
            file_type="pdf",
            paragraphs=paragraphs
        )

    @classmethod
    def write_file(cls, file_path: str, content: str, original_content: FileContent = None) -> bool:
        """
        Write content to a file

        Args:
            file_path: Path to the output file
            content: Content to write
            original_content: Original FileContent for format preservation

        Returns:
            True if successful, False otherwise
        """
        path = Path(file_path)
        ext = path.suffix.lower()

        try:
            if ext == '.docx':
                return cls._write_docx_file(file_path, content, original_content)
            elif ext == '.srt':
                with open(file_path, 'w', encoding='utf-8') as f:
                    f.write(content)
                return True
            elif ext == '.vtt':
                with open(file_path, 'w', encoding='utf-8') as f:
                    f.write(content)
                return True
            else:
                # Default to text file
                with open(file_path, 'w', encoding='utf-8') as f:
                    f.write(content)
                return True
        except Exception as e:
            print(f"Error writing file: {e}")
            return False

    @classmethod
    def _write_docx_file(cls, file_path: str, content: str, original_content: FileContent = None) -> bool:
        """Write content to a Word document with format preservation"""
        try:
            from docx import Document
        except ImportError:
            print("python-docx not installed")
            return False

        # If we have original document, try to preserve formatting
        if original_content and original_content.original_doc:
            try:
                return cls._write_docx_preserve_format(file_path, content, original_content)
            except Exception as e:
                print(f"Format preservation failed, using simple write: {e}")

        # Simple write
        doc = Document()
        for paragraph in content.split('\n\n'):
            if paragraph.strip():
                doc.add_paragraph(paragraph.strip())

        doc.save(file_path)
        return True

    @classmethod
    def _write_docx_preserve_format(cls, file_path: str, content: str, original_content: FileContent) -> bool:
        """Write docx while preserving original formatting"""
        from docx import Document
        from copy import deepcopy

        original_doc = original_content.original_doc
        translated_paragraphs = [p.strip() for p in content.split('\n\n') if p.strip()]

        # Create a new document
        new_doc = Document()

        # Copy document properties if possible
        try:
            new_doc.core_properties.author = original_doc.core_properties.author
            new_doc.core_properties.title = original_doc.core_properties.title
        except:
            pass

        # Match translated paragraphs with original
        orig_para_idx = 0
        trans_para_idx = 0

        for orig_para in original_doc.paragraphs:
            if not orig_para.text.strip():
                # Keep empty paragraphs
                new_doc.add_paragraph()
                continue

            if trans_para_idx < len(translated_paragraphs):
                # Create new paragraph with translated text but original style
                new_para = new_doc.add_paragraph()
                new_para.style = orig_para.style

                # Copy paragraph formatting
                if orig_para.paragraph_format.alignment:
                    new_para.paragraph_format.alignment = orig_para.paragraph_format.alignment

                # Add translated text with original run formatting (if single run)
                if len(orig_para.runs) == 1:
                    run = new_para.add_run(translated_paragraphs[trans_para_idx])
                    orig_run = orig_para.runs[0]
                    run.bold = orig_run.bold
                    run.italic = orig_run.italic
                    run.underline = orig_run.underline
                    if orig_run.font.size:
                        run.font.size = orig_run.font.size
                    if orig_run.font.name:
                        run.font.name = orig_run.font.name
                else:
                    new_para.add_run(translated_paragraphs[trans_para_idx])

                trans_para_idx += 1
            orig_para_idx += 1

        # Add any remaining translated paragraphs
        while trans_para_idx < len(translated_paragraphs):
            new_doc.add_paragraph(translated_paragraphs[trans_para_idx])
            trans_para_idx += 1

        new_doc.save(file_path)
        return True

    @classmethod
    def get_output_path(cls, input_path: str, suffix: str = "_translated") -> str:
        """
        Generate output file path based on input path

        Args:
            input_path: Original file path
            suffix: Suffix to add before extension

        Returns:
            Output file path
        """
        path = Path(input_path)
        return str(path.parent / f"{path.stem}{suffix}{path.suffix}")


class SubtitleHandler:
    """Handle subtitle files (SRT, VTT) for translation"""

    @staticmethod
    def parse_srt(content: str) -> list[dict]:
        """
        Parse SRT subtitle content

        Returns:
            List of subtitle entries with index, timestamp, and text
        """
        entries = []
        blocks = re.split(r'\n\n+', content.strip())

        for block in blocks:
            lines = block.strip().split('\n')
            if len(lines) >= 3:
                try:
                    index = int(lines[0])
                    timestamp = lines[1]
                    text = '\n'.join(lines[2:])
                    entries.append({
                        'index': index,
                        'timestamp': timestamp,
                        'text': text
                    })
                except (ValueError, IndexError):
                    continue

        return entries

    @staticmethod
    def build_srt(entries: list[dict]) -> str:
        """Build SRT content from entries"""
        lines = []
        for entry in entries:
            lines.append(str(entry['index']))
            lines.append(entry['timestamp'])
            lines.append(entry['text'])
            lines.append('')

        return '\n'.join(lines)

    @staticmethod
    def parse_vtt(content: str) -> list[dict]:
        """Parse VTT subtitle content"""
        entries = []

        # Remove WEBVTT header
        content = re.sub(r'^WEBVTT\s*\n', '', content.strip())

        blocks = re.split(r'\n\n+', content.strip())
        index = 1

        for block in blocks:
            lines = block.strip().split('\n')
            # Find timestamp line
            timestamp_idx = -1
            for i, line in enumerate(lines):
                if '-->' in line:
                    timestamp_idx = i
                    break

            if timestamp_idx >= 0 and timestamp_idx < len(lines) - 1:
                timestamp = lines[timestamp_idx]
                text = '\n'.join(lines[timestamp_idx + 1:])
                entries.append({
                    'index': index,
                    'timestamp': timestamp,
                    'text': text
                })
                index += 1

        return entries

    @staticmethod
    def build_vtt(entries: list[dict]) -> str:
        """Build VTT content from entries"""
        lines = ['WEBVTT', '']
        for entry in entries:
            lines.append(entry['timestamp'])
            lines.append(entry['text'])
            lines.append('')

        return '\n'.join(lines)


class DocumentTranslator:
    """Translate documents with chunking and format preservation"""

    def __init__(self, translator_func: Callable[[str], str], chunk_size: int = 800):
        """
        Initialize document translator

        Args:
            translator_func: Function that takes text and returns translated text
            chunk_size: Maximum chunk size for translation
        """
        self.translate = translator_func
        self.chunker = TextChunker(max_chunk_size=chunk_size)

    def translate_document(
        self,
        file_content: FileContent,
        progress_callback: Callable[[int, int, str], None] = None
    ) -> str:
        """
        Translate a document with chunking

        Args:
            file_content: FileContent object from FileHandler
            progress_callback: Optional callback(current, total, status_message)

        Returns:
            Translated content
        """
        if not file_content.paragraphs:
            # Fallback to simple text chunking
            chunks = self.chunker.split_text(file_content.content)
        else:
            chunks = self.chunker.split_paragraphs(file_content.paragraphs)

        total_chunks = len(chunks)
        translated_parts = []

        for i, chunk in enumerate(chunks):
            if progress_callback:
                progress_callback(i + 1, total_chunks, f"翻譯中 {i + 1}/{total_chunks}...")

            translated = self.translate(chunk.text)
            translated_parts.append(translated)

        # Join translated parts
        return '\n\n'.join(translated_parts)

    def translate_subtitles(
        self,
        file_content: FileContent,
        progress_callback: Callable[[int, int, str], None] = None
    ) -> str:
        """
        Translate subtitle file with format preservation

        Args:
            file_content: FileContent object
            progress_callback: Optional callback

        Returns:
            Translated subtitle content
        """
        if file_content.file_type == 'srt':
            entries = SubtitleHandler.parse_srt(file_content.content)
            builder = SubtitleHandler.build_srt
        elif file_content.file_type == 'vtt':
            entries = SubtitleHandler.parse_vtt(file_content.content)
            builder = SubtitleHandler.build_vtt
        else:
            return self.translate_document(file_content, progress_callback)

        total = len(entries)

        for i, entry in enumerate(entries):
            if progress_callback:
                progress_callback(i + 1, total, f"翻譯字幕 {i + 1}/{total}...")

            entry['text'] = self.translate(entry['text'])

        return builder(entries)
