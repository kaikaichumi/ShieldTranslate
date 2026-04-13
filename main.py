"""
ShieldTranslate - Main Entry Point

A local translation tool using GGUF quantized models.
Supports 55 languages with CPU/CUDA acceleration options.
"""
import sys
import os

# Add current directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Suppress noisy Qt font-db logs on some Windows environments.
qt_rules = [
    "qt.text.font.db.warning=false",
    "qt.text.font.db.debug=false",
]
existing_rules = os.environ.get("QT_LOGGING_RULES", "").strip()
if existing_rules:
    os.environ["QT_LOGGING_RULES"] = f"{existing_rules};{';'.join(qt_rules)}"
else:
    os.environ["QT_LOGGING_RULES"] = ";".join(qt_rules)

from main_window import run_app

if __name__ == "__main__":
    run_app()
