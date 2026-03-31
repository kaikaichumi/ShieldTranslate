# Packaging Guide (EXE / Installer)

## 1) Build EXE

Use:

```bat
build_exe.bat
```

Output:

- `dist\TranslateGemmaDesktop\TranslateGemmaDesktop.exe`

This produces a `onedir` package (folder + exe), which is more stable than `onefile` for large PyQt + torch/easyocr apps.

## 2) Build Installer (Inno Setup)

Prerequisite:

- Install Inno Setup 6: <https://jrsoftware.org/isdl.php>

Then run:

```bat
build_installer.bat
```

Output:

- `installer_output\TranslateGemmaDesktop-Setup.exe`

## CUDA Impact

Packaging itself does **not** disable CUDA.  
What matters is the environment you use when building:

- If your venv is created by `install.bat` (CPU wheel), the packaged app is CPU build.
- If your venv is created by `install_cuda.bat` (CUDA wheel), the packaged app is CUDA-capable.

Runtime notes:

- Target machine still needs NVIDIA driver and compatible CUDA runtime/driver stack.
- `nvcuda.dll` is provided by GPU driver on user machine, not bundled by installer.
- If CUDA is unavailable on target machine, app should still work in CPU mode.

## Recommended Release Matrix

- `TranslateGemmaDesktop-CPU-Setup.exe`: built from CPU environment.
- `TranslateGemmaDesktop-CUDA-Setup.exe`: built from CUDA environment.

This keeps end-user expectations clear and avoids mixed dependency confusion.
