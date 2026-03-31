"""
Translation engine using TranslateGemma with llama-cpp-python
"""
import os
import re
import threading
import urllib.request
from pathlib import Path
from typing import Optional, Callable
from dataclasses import dataclass

from config import AppConfig, MODELS_DIR, MODEL_CONFIGS, SUPPORTED_LANGUAGES, ensure_directories


@dataclass
class TranslationResult:
    """Translation result container"""
    success: bool
    translated_text: str
    source_lang: str
    target_lang: str
    error_message: Optional[str] = None


class TranslateGemmaEngine:
    """Translation engine using TranslateGemma GGUF model"""

    def __init__(self, config: AppConfig):
        self.config = config
        self.model = None
        self._is_loaded = False

    def is_loaded(self) -> bool:
        """Check if model is loaded"""
        return self._is_loaded

    def get_model_path(self) -> Path:
        """Get the model file path"""
        return self.config.get_model_path()

    def is_model_downloaded(self) -> bool:
        """Check if the model file exists"""
        return self.get_model_path().exists()

    def download_model(self, progress_callback: Optional[Callable[[int, int], None]] = None) -> bool:
        """
        Download the model file from Hugging Face

        Args:
            progress_callback: Optional callback function(downloaded_bytes, total_bytes)

        Returns:
            True if download successful, False otherwise
        """
        ensure_directories()
        model_path = self.get_model_path()
        model_url = self.config.get_model_url()

        print(f"Downloading model from: {model_url}")
        print(f"Saving to: {model_path}")

        try:
            # Create a custom opener with progress reporting
            def report_progress(block_num, block_size, total_size):
                if progress_callback:
                    downloaded = block_num * block_size
                    progress_callback(downloaded, total_size)

            urllib.request.urlretrieve(model_url, model_path, reporthook=report_progress)
            return True
        except Exception as e:
            print(f"Download failed: {e}")
            if model_path.exists():
                model_path.unlink()
            return False

    def load_model(self) -> bool:
        """Load the translation model"""
        if self._is_loaded:
            return True

        model_path = self.get_model_path()
        if not model_path.exists():
            raise FileNotFoundError(f"Model file not found: {model_path}")

        try:
            from llama_cpp import Llama

            # Configure GPU layers
            n_gpu_layers = 0
            if self.config.use_gpu:
                n_gpu_layers = self.config.gpu_layers  # -1 for all layers

            print(f"Loading model: {model_path}")
            print(f"GPU layers: {n_gpu_layers}")

            self.model = Llama(
                model_path=str(model_path),
                n_ctx=self.config.context_length,
                n_gpu_layers=n_gpu_layers,
                verbose=False
            )
            self._is_loaded = True
            print("Model loaded successfully!")
            return True
        except Exception as e:
            print(f"Failed to load model: {e}")
            self._is_loaded = False
            return False

    def unload_model(self):
        """Unload the model to free memory"""
        if self.model:
            del self.model
            self.model = None
        self._is_loaded = False

    def _build_prompt(self, text: str, source_lang: str, target_lang: str) -> str:
        """
        Build the translation prompt for TranslateGemma

        TranslateGemma uses a specific format for translation tasks.
        """
        # Get language names for better context
        source_name = SUPPORTED_LANGUAGES.get(source_lang, source_lang)
        target_name = SUPPORTED_LANGUAGES.get(target_lang, target_lang)

        # TranslateGemma prompt format - instruct to output only the translation
        prompt = f"""<start_of_turn>user
Translate from {source_name} to {target_name}. Output ONLY the translated text, nothing else. No labels, no explanations, just the translation.

{text}
<end_of_turn>
<start_of_turn>model
"""
        return prompt

    def translate(
        self,
        text: str,
        source_lang: Optional[str] = None,
        target_lang: Optional[str] = None
    ) -> TranslationResult:
        """
        Translate text from source language to target language

        Args:
            text: Text to translate
            source_lang: Source language code (default: from config)
            target_lang: Target language code (default: from config)

        Returns:
            TranslationResult object
        """
        if not self._is_loaded:
            return TranslationResult(
                success=False,
                translated_text="",
                source_lang=source_lang or self.config.source_lang,
                target_lang=target_lang or self.config.target_lang,
                error_message="Model not loaded"
            )

        source = source_lang or self.config.source_lang
        target = target_lang or self.config.target_lang

        if not text.strip():
            return TranslationResult(
                success=True,
                translated_text="",
                source_lang=source,
                target_lang=target
            )

        try:
            prompt = self._build_prompt(text, source, target)

            # Generate translation
            response = self.model(
                prompt,
                max_tokens=self.config.max_tokens,
                stop=["<end_of_turn>", "<start_of_turn>"],
                echo=False
            )

            # Extract translated text
            translated = response['choices'][0]['text'].strip()

            # Clean up any remaining special tokens
            translated = re.sub(r'<[^>]+>', '', translated).strip()

            return TranslationResult(
                success=True,
                translated_text=translated,
                source_lang=source,
                target_lang=target
            )
        except Exception as e:
            return TranslationResult(
                success=False,
                translated_text="",
                source_lang=source,
                target_lang=target,
                error_message=str(e)
            )

    def translate_batch(
        self,
        texts: list[str],
        source_lang: Optional[str] = None,
        target_lang: Optional[str] = None,
        progress_callback: Optional[Callable[[int, int], None]] = None
    ) -> list[TranslationResult]:
        """
        Translate multiple texts

        Args:
            texts: List of texts to translate
            source_lang: Source language code
            target_lang: Target language code
            progress_callback: Optional callback(current_index, total)

        Returns:
            List of TranslationResult objects
        """
        results = []
        total = len(texts)

        for i, text in enumerate(texts):
            result = self.translate(text, source_lang, target_lang)
            results.append(result)

            if progress_callback:
                progress_callback(i + 1, total)

        return results


class TranslationManager:
    """High-level translation manager"""

    def __init__(self):
        self.config = AppConfig.load()
        self.engine = TranslateGemmaEngine(self.config)
        self._model_lock = threading.RLock()

    def reload_config(self):
        """Reload configuration from file"""
        self.config = AppConfig.load()

    def update_config(self, **kwargs):
        """Update configuration and save"""
        for key, value in kwargs.items():
            if hasattr(self.config, key):
                setattr(self.config, key, value)
        self.config.save()

    def ensure_model_ready(self, progress_callback: Optional[Callable[[str, int, int], None]] = None) -> bool:
        """
        Ensure the model is downloaded and loaded

        Args:
            progress_callback: Optional callback(status_message, current, total)

        Returns:
            True if model is ready, False otherwise
        """
        with self._model_lock:
            # Check if model needs to be downloaded
            if not self.engine.is_model_downloaded():
                if progress_callback:
                    progress_callback("下載模型中...", 0, 100)

                def download_progress(downloaded, total):
                    if progress_callback and total > 0:
                        percent = int(downloaded * 100 / total)
                        progress_callback(f"下載模型中... {downloaded // 1024 // 1024}MB / {total // 1024 // 1024}MB", percent, 100)

                if not self.engine.download_model(download_progress):
                    return False

            # Load model if not loaded
            if not self.engine.is_loaded():
                if progress_callback:
                    progress_callback("載入模型中...", 0, 0)

                if not self.engine.load_model():
                    return False

            return True

    def translate(self, text: str, source_lang: Optional[str] = None, target_lang: Optional[str] = None) -> TranslationResult:
        """Translate text"""
        with self._model_lock:
            return self.engine.translate(text, source_lang, target_lang)

    def get_supported_languages(self) -> dict[str, str]:
        """Get supported languages"""
        return SUPPORTED_LANGUAGES.copy()

    def switch_device(self, use_gpu: bool, gpu_layers: int = -1):
        """Switch between CPU and GPU"""
        with self._model_lock:
            if self.config.use_gpu != use_gpu or self.config.gpu_layers != gpu_layers:
                self.config.use_gpu = use_gpu
                self.config.gpu_layers = gpu_layers
                self.config.save()

                # Reload model with new settings
                self.engine.unload_model()
                self.engine = TranslateGemmaEngine(self.config)

    def switch_model(self, model_type: str):
        """Switch to a different model quantization"""
        with self._model_lock:
            if model_type in MODEL_CONFIGS and model_type != self.config.model_type:
                self.config.model_type = model_type
                self.config.model_path = None  # Reset to default path
                self.config.save()

                # Unload current model
                self.engine.unload_model()
                self.engine = TranslateGemmaEngine(self.config)
