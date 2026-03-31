"""
TranslateGemma Desktop Tool - Main Entry Point

A local translation tool using TranslateGemma model with GGUF quantization.
Supports 55 languages with CPU/CUDA acceleration options.
"""
import sys
import os

# Add current directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from main_window import run_app

if __name__ == "__main__":
    run_app()
