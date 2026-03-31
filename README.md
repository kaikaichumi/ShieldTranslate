# ShieldTranslate

ShieldTranslate 是本機離線翻譯工具，適合無法連外網或有高資安要求的環境。

## 核心特色

- 本機翻譯，資料不出網
- 支援 55 種語言
- 支援 CPU / CUDA GPU
- 支援文字、文件（txt/docx/pdf）與螢幕擷取翻譯
- 提供主視窗與懸浮翻譯工具

## 安裝方式

### 1) 一般（CPU）

```bat
install.bat
```

### 2) CUDA 版

```bat
install_cuda.bat
```

## 執行

```bat
run.bat
```

## 模型下載方式

ShieldTranslate 預設會在首次啟動時自動下載模型。  
你也可以手動下載後自行放置（離線環境建議用這種方式）。

### 模型放置路徑

`%USERPROFILE%\.shieldtranslate\models\`

例如：

`C:\Users\<你的帳號>\.shieldtranslate\models\`

### 可手動放置的檔名（需對應下列名稱）

- `translategemma-4b-it.Q2_K.gguf`
- `translategemma-4b-it.Q4_K_S.gguf`
- `translategemma-4b-it.Q4_K_M.gguf`（預設）
- `translategemma-4b-it.Q6_K.gguf`
- `translategemma-4b-it.Q8_0.gguf`

下載來源可用：

- <https://huggingface.co/mradermacher/translategemma-4b-it-GGUF>

## EXE 是否免安裝？

是。`dist\ShieldTranslate\ShieldTranslate.exe` 是可攜版（免安裝）執行檔。  
但請注意要保留同層的 `_internal` 資料夾，不能只單獨複製 `.exe`。

另外也可使用安裝版：

- `installer_output\ShieldTranslate-Setup.exe`

## 打包

### 建立 EXE（可攜版）

```bat
build_exe.bat
```

輸出：

- `dist\ShieldTranslate\ShieldTranslate.exe`

### 建立安裝檔（Inno Setup）

```bat
build_installer.bat
```

輸出：

- `installer_output\ShieldTranslate-Setup.exe`

## 授權與來源

- 專案程式碼：MIT License
- 模型授權：Gemma License（請依模型來源頁面為準）

