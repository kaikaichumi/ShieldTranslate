"""
Translation engine for ShieldTranslate using llama-cpp-python.
"""
import re
import sys
import threading
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional

from config import AppConfig, MODEL_CONFIGS, SUPPORTED_LANGUAGES, ensure_directories


@dataclass
class TranslationResult:
    """Translation result container."""
    success: bool
    translated_text: str
    source_lang: str
    target_lang: str
    error_message: Optional[str] = None


class ShieldTranslateEngine:
    """Translation engine used by ShieldTranslate."""

    def __init__(self, config: AppConfig):
        self.config = config
        self.model = None
        self._is_loaded = False

    def is_loaded(self) -> bool:
        """Check if model is loaded."""
        return self._is_loaded

    def get_model_path(self) -> Path:
        """Get the model file path."""
        return self.config.get_model_path()

    def _expected_model_size_bytes(self) -> int:
        """Expected model size in bytes from config metadata."""
        info = MODEL_CONFIGS.get(self.config.model_type, {})
        size_gb = float(info.get("size_gb", 0) or 0)
        return int(size_gb * (1024 ** 3))

    def _is_model_file_valid(self) -> bool:
        """Validate GGUF header and a reasonable minimum file size."""
        model_path = self.get_model_path()
        if not model_path.exists():
            return False

        try:
            file_size = model_path.stat().st_size
            if file_size < 1024:
                return False

            with open(model_path, "rb") as f:
                magic = f.read(4)
            if magic != b"GGUF":
                print(f"Invalid model header: {model_path}")
                return False

            expected = self._expected_model_size_bytes()
            # Allow tolerance because upstream quantized files can vary slightly.
            if expected > 0 and file_size < int(expected * 0.60):
                print(
                    f"Model file appears incomplete: {file_size // (1024*1024)}MB "
                    f"(expected about {expected // (1024*1024)}MB)"
                )
                return False

            return True
        except Exception as e:
            print(f"Model validation failed: {e}")
            return False

    def is_model_downloaded(self) -> bool:
        """Check if the model file exists and looks valid."""
        return self._is_model_file_valid()

    def download_model(self, progress_callback: Optional[Callable[[int, int], None]] = None) -> bool:
        """
        Download the model file from Hugging Face.

        Args:
            progress_callback: Optional callback function(downloaded_bytes, total_bytes).

        Returns:
            True if download successful, False otherwise.
        """
        ensure_directories()
        model_path = self.get_model_path()
        model_url = self.config.get_model_url()

        print(f"Downloading model from: {model_url}")
        print(f"Saving to: {model_path}")

        try:
            def report_progress(block_num, block_size, total_size):
                if progress_callback:
                    downloaded = block_num * block_size
                    progress_callback(downloaded, total_size)

            urllib.request.urlretrieve(model_url, model_path, reporthook=report_progress)

            if not self._is_model_file_valid():
                print("Downloaded model file failed validation.")
                if model_path.exists():
                    model_path.unlink()
                return False

            return True
        except Exception as e:
            print(f"Download failed: {e}")
            if model_path.exists():
                model_path.unlink()
            return False

    def load_model(self) -> bool:
        """Load the translation model."""
        if self._is_loaded:
            return True

        model_path = self.get_model_path()
        if not model_path.exists():
            raise FileNotFoundError(f"Model file not found: {model_path}")

        # Guard against truncated/corrupted files to avoid llama-cpp internal
        # partial-init edge cases when model parsing fails.
        if not self._is_model_file_valid():
            try:
                model_path.unlink()
            except OSError:
                pass
            print("Model file is invalid or incomplete. It was removed and will be re-downloaded.")
            self._is_loaded = False
            return False

        try:
            Llama = self._import_llama()

            n_gpu_layers = self.config.gpu_layers if self.config.use_gpu else 0
            print(f"Loading model: {model_path}")
            print(f"GPU layers: {n_gpu_layers}")

            self.model = Llama(
                model_path=str(model_path),
                n_ctx=self.config.context_length,
                n_gpu_layers=n_gpu_layers,
                verbose=False,
            )
            self._is_loaded = True
            print("Model loaded successfully!")
            return True
        except ModuleNotFoundError:
            print(
                "Failed to load model: No module named 'llama_cpp'. "
                "Please install dependencies with install.bat/install_cuda.bat, "
                "or run via run.bat."
            )
            self._is_loaded = False
            return False
        except Exception as e:
            print(f"Failed to load model: {e}")
            self._is_loaded = False
            return False

    @staticmethod
    def _import_llama():
        """Import llama_cpp with a frozen-app fallback path fix."""
        try:
            from llama_cpp import Llama
            return Llama
        except ModuleNotFoundError as e:
            if e.name != "llama_cpp":
                raise
            if getattr(sys, "frozen", False):
                exe_dir = Path(sys.executable).resolve().parent
                candidates = [
                    Path(getattr(sys, "_MEIPASS", "")),
                    exe_dir / "_internal",
                    exe_dir,
                ]
                for candidate in candidates:
                    if candidate and candidate.exists() and str(candidate) not in sys.path:
                        sys.path.insert(0, str(candidate))
                from llama_cpp import Llama
                return Llama
            raise

    def unload_model(self):
        """Unload the model to free memory."""
        if self.model is not None:
            del self.model
            self.model = None
        self._is_loaded = False

    def _build_prompt(self, text: str, source_lang: str, target_lang: str) -> str:
        """
        Build the translation prompt.

        The model uses a turn-based instruction format for translation tasks.
        """
        source_name = SUPPORTED_LANGUAGES.get(source_lang, source_lang)
        target_name = SUPPORTED_LANGUAGES.get(target_lang, target_lang)

        return f"""<start_of_turn>user
Translate from {source_name} to {target_name}. Output ONLY the translated text, nothing else. No labels, no explanations, just the translation.

{text}
<end_of_turn>
<start_of_turn>model
"""

    def translate(
        self,
        text: str,
        source_lang: Optional[str] = None,
        target_lang: Optional[str] = None,
    ) -> TranslationResult:
        """
        Translate text from source language to target language.
        """
        if not self._is_loaded:
            return TranslationResult(
                success=False,
                translated_text="",
                source_lang=source_lang or self.config.source_lang,
                target_lang=target_lang or self.config.target_lang,
                error_message="Model not loaded",
            )

        source = source_lang or self.config.source_lang
        target = target_lang or self.config.target_lang

        if not text.strip():
            return TranslationResult(
                success=True,
                translated_text="",
                source_lang=source,
                target_lang=target,
            )

        try:
            prompt = self._build_prompt(text, source, target)
            response = self.model(
                prompt,
                max_tokens=self.config.max_tokens,
                stop=["<end_of_turn>", "<start_of_turn>"],
                echo=False,
            )

            translated = response["choices"][0]["text"].strip()
            translated = re.sub(r"<[^>]+>", "", translated).strip()

            return TranslationResult(
                success=True,
                translated_text=translated,
                source_lang=source,
                target_lang=target,
            )
        except Exception as e:
            return TranslationResult(
                success=False,
                translated_text="",
                source_lang=source,
                target_lang=target,
                error_message=str(e),
            )

    def translate_batch(
        self,
        texts: list[str],
        source_lang: Optional[str] = None,
        target_lang: Optional[str] = None,
        progress_callback: Optional[Callable[[int, int], None]] = None,
    ) -> list[TranslationResult]:
        """Translate multiple texts."""
        results = []
        total = len(texts)

        for i, text in enumerate(texts):
            result = self.translate(text, source_lang, target_lang)
            results.append(result)
            if progress_callback:
                progress_callback(i + 1, total)

        return results


class TranslationManager:
    """High-level translation manager."""

    def __init__(self):
        self.config = AppConfig.load()
        self.engine = ShieldTranslateEngine(self.config)
        self._model_lock = threading.RLock()

    def reload_config(self):
        """Reload configuration from file."""
        self.config = AppConfig.load()

    def update_config(self, **kwargs):
        """Update configuration and save."""
        for key, value in kwargs.items():
            if hasattr(self.config, key):
                setattr(self.config, key, value)
        self.config.save()

    def ensure_model_ready(
        self,
        progress_callback: Optional[Callable[[str, int, int], None]] = None,
    ) -> bool:
        """
        Ensure the model is downloaded and loaded.
        """
        with self._model_lock:
            if not self.engine.is_model_downloaded():
                model_path = self.engine.get_model_path()
                if model_path.exists():
                    try:
                        model_path.unlink()
                    except OSError:
                        pass

                if progress_callback:
                    progress_callback("Downloading model...", 0, 100)

                def download_progress(downloaded, total):
                    if progress_callback and total > 0:
                        percent = int(downloaded * 100 / total)
                        progress_callback(
                            f"Downloading model... {downloaded // 1024 // 1024}MB / {total // 1024 // 1024}MB",
                            percent,
                            100,
                        )

                if not self.engine.download_model(download_progress):
                    return False

            if not self.engine.is_loaded():
                if progress_callback:
                    progress_callback("Loading model...", 0, 0)

                if not self.engine.load_model():
                    return False

            return True

    def translate(
        self,
        text: str,
        source_lang: Optional[str] = None,
        target_lang: Optional[str] = None,
    ) -> TranslationResult:
        """Translate text."""
        with self._model_lock:
            return self.engine.translate(text, source_lang, target_lang)

    def get_supported_languages(self) -> dict[str, str]:
        """Get supported languages."""
        return SUPPORTED_LANGUAGES.copy()

    def switch_device(self, use_gpu: bool, gpu_layers: int = -1):
        """Switch between CPU and GPU."""
        with self._model_lock:
            if self.config.use_gpu != use_gpu or self.config.gpu_layers != gpu_layers:
                self.config.use_gpu = use_gpu
                self.config.gpu_layers = gpu_layers
                self.config.save()
                self.engine.unload_model()
                self.engine = ShieldTranslateEngine(self.config)

    def switch_model(self, model_type: str):
        """Switch to a different model quantization."""
        with self._model_lock:
            if model_type in MODEL_CONFIGS and model_type != self.config.model_type:
                self.config.model_type = model_type
                self.config.model_path = None
                self.config.save()
                self.engine.unload_model()
                self.engine = ShieldTranslateEngine(self.config)
