"""
Configuration module for TranslateGemma Desktop Tool
"""
import json
import os
from pathlib import Path
from dataclasses import dataclass, asdict
from typing import Optional

# Application paths
APP_NAME = "TranslateGemma Desktop"
APP_VERSION = "1.0.0"

# Default paths
CONFIG_DIR = Path.home() / ".translategemma"
CONFIG_FILE = CONFIG_DIR / "config.json"
MODELS_DIR = CONFIG_DIR / "models"

# Supported languages (TranslateGemma supports 55 languages)
SUPPORTED_LANGUAGES = {
    "en": "English",
    "zh-TW": "繁體中文",
    "zh-CN": "简体中文",
    "ja": "日本語",
    "ko": "한국어",
    "es": "Español",
    "fr": "Français",
    "de": "Deutsch",
    "it": "Italiano",
    "pt": "Português",
    "ru": "Русский",
    "ar": "العربية",
    "hi": "हिन्दी",
    "th": "ไทย",
    "vi": "Tiếng Việt",
    "id": "Bahasa Indonesia",
    "ms": "Bahasa Melayu",
    "nl": "Nederlands",
    "pl": "Polski",
    "tr": "Türkçe",
    "uk": "Українська",
    "cs": "Čeština",
    "sv": "Svenska",
    "da": "Dansk",
    "fi": "Suomi",
    "no": "Norsk",
    "el": "Ελληνικά",
    "he": "עברית",
    "hu": "Magyar",
    "ro": "Română",
    "sk": "Slovenčina",
    "bg": "Български",
    "hr": "Hrvatski",
    "sl": "Slovenščina",
    "et": "Eesti",
    "lv": "Latviešu",
    "lt": "Lietuvių",
    "bn": "বাংলা",
    "ta": "தமிழ்",
    "te": "తెలుగు",
    "mr": "मराठी",
    "gu": "ગુજરાતી",
    "kn": "ಕನ್ನಡ",
    "ml": "മലയാളം",
    "pa": "ਪੰਜਾਬੀ",
    "ur": "اردو",
    "fa": "فارسی",
    "sw": "Kiswahili",
    "af": "Afrikaans",
    "fil": "Filipino",
}

# Model configurations
MODEL_CONFIGS = {
    "Q2_K": {
        "filename": "translategemma-4b-it.Q2_K.gguf",
        "size_gb": 1.8,
        "quality": "低品質，最小檔案",
        "url": "https://huggingface.co/mradermacher/translategemma-4b-it-GGUF/resolve/main/translategemma-4b-it.Q2_K.gguf"
    },
    "Q4_K_S": {
        "filename": "translategemma-4b-it.Q4_K_S.gguf",
        "size_gb": 2.5,
        "quality": "推薦 - 速度快，品質良好",
        "url": "https://huggingface.co/mradermacher/translategemma-4b-it-GGUF/resolve/main/translategemma-4b-it.Q4_K_S.gguf"
    },
    "Q4_K_M": {
        "filename": "translategemma-4b-it.Q4_K_M.gguf",
        "size_gb": 2.6,
        "quality": "推薦 - 最佳平衡",
        "url": "https://huggingface.co/mradermacher/translategemma-4b-it-GGUF/resolve/main/translategemma-4b-it.Q4_K_M.gguf"
    },
    "Q6_K": {
        "filename": "translategemma-4b-it.Q6_K.gguf",
        "size_gb": 3.3,
        "quality": "高品質",
        "url": "https://huggingface.co/mradermacher/translategemma-4b-it-GGUF/resolve/main/translategemma-4b-it.Q6_K.gguf"
    },
    "Q8_0": {
        "filename": "translategemma-4b-it.Q8_0.gguf",
        "size_gb": 4.2,
        "quality": "最高品質",
        "url": "https://huggingface.co/mradermacher/translategemma-4b-it-GGUF/resolve/main/translategemma-4b-it.Q8_0.gguf"
    }
}

DEFAULT_MODEL = "Q4_K_M"


@dataclass
class AppConfig:
    """Application configuration"""
    # Model settings
    model_type: str = DEFAULT_MODEL
    model_path: Optional[str] = None

    # Device settings
    use_gpu: bool = False
    gpu_layers: int = -1  # -1 means all layers on GPU

    # Translation settings
    source_lang: str = "en"
    target_lang: str = "zh-TW"

    # Context settings
    context_length: int = 2048
    max_tokens: int = 1024

    # Document settings
    pdf_use_ocr: bool = False  # Use OCR for PDF instead of text extraction
    chunk_size: int = 800  # Max characters per translation chunk

    # UI settings
    theme: str = "system"  # system, light, dark
    floating_widget_enabled: bool = True
    floating_widget_opacity: int = 100
    floating_widget_x: int = 100
    floating_widget_y: int = 100

    # Window settings
    main_window_width: int = 800
    main_window_height: int = 600

    def save(self):
        """Save configuration to file"""
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        with open(CONFIG_FILE, 'w', encoding='utf-8') as f:
            json.dump(asdict(self), f, indent=2, ensure_ascii=False)

    @classmethod
    def load(cls) -> 'AppConfig':
        """Load configuration from file"""
        if CONFIG_FILE.exists():
            try:
                with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                return cls(**data)
            except (json.JSONDecodeError, TypeError):
                pass
        return cls()

    def get_model_path(self) -> Path:
        """Get the full path to the model file"""
        if self.model_path:
            return Path(self.model_path)
        return MODELS_DIR / MODEL_CONFIGS[self.model_type]["filename"]

    def get_model_url(self) -> str:
        """Get the download URL for the current model"""
        return MODEL_CONFIGS[self.model_type]["url"]


def check_cuda_available() -> bool:
    """Check if CUDA is available"""
    try:
        import torch
        return torch.cuda.is_available()
    except ImportError:
        pass

    # Alternative: check llama-cpp-python CUDA support
    try:
        from llama_cpp import Llama
        # Try to check if compiled with CUDA
        return True  # Will be verified when loading model
    except ImportError:
        pass

    return False


def get_cuda_device_name() -> Optional[str]:
    """Get CUDA device name if available"""
    try:
        import torch
        if torch.cuda.is_available():
            return torch.cuda.get_device_name(0)
    except ImportError:
        pass
    return None


def ensure_directories():
    """Ensure all necessary directories exist"""
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
