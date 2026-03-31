# TranslateGemma Desktop Tool

本地運行的翻譯工具，使用 Google TranslateGemma 模型，支援 55 種語言翻譯。

## 特色功能

- 🌐 **55 種語言翻譯** - 基於 Google TranslateGemma 模型
- 💻 **完全本地運行** - 無需網路，保護隱私
- ⚡ **CPU/CUDA 支援** - 可選 GPU 加速
- 📁 **檔案翻譯** - 支援 txt, docx, pdf 等格式
- 🖱️ **拖曳檔案** - 直接拖曳檔案到視窗翻譯
- 📷 **截圖翻譯** - 選取螢幕範圍進行翻譯
- 🔲 **漂浮小工具** - 快速存取翻譯功能
- 💾 **低記憶體需求** - 量化模型僅需 3-4 GB RAM

## 系統需求

- **作業系統**: Windows 10/11
- **Python**: 3.10 或更高版本
- **記憶體**: 至少 4 GB RAM (建議 8 GB)
- **硬碟空間**: 約 3 GB (模型檔案)
- **CUDA** (選用): NVIDIA GPU + CUDA Toolkit 11.7+

## 安裝方式

### 方法一：CPU 版本 (推薦大多數用戶)

1. 確認已安裝 [Python 3.10+](https://www.python.org/downloads/)
2. 雙擊執行 `install.bat`
3. 等待安裝完成

### 方法二：CUDA GPU 加速版本

需要 NVIDIA 顯示卡及 CUDA Toolkit:

1. 安裝 [CUDA Toolkit](https://developer.nvidia.com/cuda-downloads)
2. 安裝 [Visual Studio Build Tools](https://visualstudio.microsoft.com/visual-cpp-build-tools/)
3. 雙擊執行 `install_cuda.bat`
4. 等待編譯及安裝完成

## 打包發佈 (EXE / Installer)

- 產生 EXE: 執行 `build_exe.bat`
- 產生安裝檔: 先安裝 Inno Setup 6，再執行 `build_installer.bat`
- 詳細說明與 CUDA 注意事項請見: `PACKAGING.md`

## 使用方式

1. 雙擊 `run.bat` 啟動程式
2. 首次執行會自動下載模型 (約 2.6 GB)
3. 在左側輸入文字或拖曳檔案
4. 選擇來源語言和目標語言
5. 點擊「翻譯」按鈕

## 功能說明

### 主視窗

- **文字輸入**: 直接在左側文字框輸入要翻譯的內容
- **檔案拖曳**: 將 txt/docx/pdf 檔案拖曳到輸入框
- **語言切換**: 使用 ⇄ 按鈕快速交換語言

### 漂浮小工具

- 點擊選單「工具 > 顯示漂浮工具」
- 可以拖曳到螢幕任意位置
- 支援快速貼上剪貼簿內容翻譯
- 右鍵選單可開啟主視窗

### 設定選項

- **模型選擇**: Q4_K_M (推薦) / Q4_K_S / Q6_K / Q8_0
- **運算裝置**: CPU 或 CUDA GPU
- **GPU 層數**: -1 表示全部在 GPU 運行

## 模型說明

使用 [mradermacher/translategemma-4b-it-GGUF](https://huggingface.co/mradermacher/translategemma-4b-it-GGUF) 量化版本:

| 量化類型 | 檔案大小 | 品質 |
|---------|---------|------|
| Q4_K_S | 2.5 GB | 推薦 - 速度快 |
| Q4_K_M | 2.6 GB | 推薦 - 最佳平衡 |
| Q6_K | 3.3 GB | 高品質 |
| Q8_0 | 4.2 GB | 最高品質 |

## 支援的語言

英文、繁體中文、簡體中文、日文、韓文、西班牙文、法文、德文、義大利文、葡萄牙文、俄文、阿拉伯文、印地文、泰文、越南文、印尼文、馬來文、荷蘭文、波蘭文、土耳其文... 等 55 種語言。

## 常見問題

### Q: 翻譯速度很慢？
A: 首次翻譯需要載入模型，約需 10-30 秒。建議使用 CUDA GPU 加速或選擇較小的量化模型。

### Q: 記憶體不足？
A: 嘗試使用較小的量化模型 (Q4_K_S 或 Q2_K)，或關閉其他程式。

### Q: CUDA 版本安裝失敗？
A: 確認已正確安裝 CUDA Toolkit 和 Visual Studio Build Tools，並將 CUDA bin 目錄加入 PATH。

### Q: 翻譯品質不佳？
A: 嘗試使用較大的量化模型 (Q6_K 或 Q8_0)，或分段翻譯較長的文字。

## 授權

- 本工具: MIT License
- TranslateGemma 模型: [Gemma License](https://ai.google.dev/gemma/terms)

## 致謝

- [Google TranslateGemma](https://huggingface.co/google/translategemma-4b-it)
- [mradermacher GGUF 量化版本](https://huggingface.co/mradermacher/translategemma-4b-it-GGUF)
- [llama.cpp](https://github.com/ggml-org/llama.cpp)
- [llama-cpp-python](https://github.com/abetlen/llama-cpp-python)
