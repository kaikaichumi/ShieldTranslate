# ShieldTranslate Packaging Guide

## 1) Build Portable EXE

Run:

```bat
build_exe.bat
```

Output:

- `dist\ShieldTranslate\ShieldTranslate.exe`

Notes:

- This is a portable build (no installer needed).
- Keep `ShieldTranslate.exe` and `_internal\` together.
- EXE icon is loaded from `assets\icons\shieldtranslate.ico`.

## 2) Build Installer

Prerequisite:

- Inno Setup 6 installed (`iscc` in PATH)

Run:

```bat
build_installer.bat
```

Output:

- `installer_output\ShieldTranslate-Setup.exe`

## CUDA Packaging Behavior

Packaging itself does not disable CUDA.  
Final capability depends on the build environment:

- `install.bat` environment => CPU build
- `install_cuda.bat` environment => CUDA-capable build

Runtime requirements on target machine:

- NVIDIA driver (for GPU mode)
- Compatible CUDA runtime/driver stack
- If CUDA is unavailable, app should still run in CPU mode

