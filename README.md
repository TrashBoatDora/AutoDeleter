# AutoDeletion.py 使用說明

## 功能簡介

`AutoDeletion.py` 是一個自動化產生「挖空程式碼檔案」與對應行號記錄的工具，適合用於 AI 補全、程式自動批改、或自動補 Code 練習場景。

主要功能：
- 掃描指定工作目錄下所有專案資料夾，尋找所有 `.py` 檔案。
- 將每個 `.py` 檔案複製到對應的 `_AutoDeletion` 專案資料夾下。
- 解析原始碼，隨機選取部分可被 AI 補全的程式碼行，將其內容清空（保留行數）。
- 產生一份 `auto_deletion_input.json`，記錄每個被挖空檔案的相對路徑與需要補 code 的行號範圍。

## 使用方法

1. **安裝 Python 3**
   - 請確保你的環境已安裝 Python 3。

2. **執行程式**
   - 於終端機（命令提示字元、PowerShell、Terminal）執行：
     ```sh
     python AutoDeletion.py
     ```
   - 程式會跳出視窗，請選擇你要進行 AutoDeletion 的工作目錄（例如一個包含多個專案的資料夾）。

3. **程式流程**
   - 程式會自動：
     - 掃描所有專案資料夾（排除 `_AutoDeletion`、隱藏資料夾、AutoComplete 等）。
     - 對每個專案下所有 `.py` 檔案：
       - 複製到對應的 `_AutoDeletion` 專案資料夾。
       - 隨機挖空部分可補全的程式碼行。
       - 記錄挖空行號到 `auto_deletion_input.json`。
   - 最後會在工作目錄下產生一份 `auto_deletion_input.json`，格式如下：
     ```json
     {
       "your_project_AutoDeletion/scripts/your_script.py": [[9, 9], [66, 66], [69, 69]],
       ...
     }
     ```
     每個鍵為挖空檔案的相對路徑，值為需要補 code 的行號區間（1-based, [start, end]）。

4. **應用場景**
   - 可用於 AI 補全練習、程式自動批改、或自動補全競賽。
   - 可搭配 Copilot、ChatGPT、或自製自動補全工具。

## 注意事項
- 只會處理 `.py` 檔案。
- 每次執行會覆蓋 `auto_deletion_input.json`。
- 挖空行數與區間會依原始碼結構自動選取。
- 請勿在重要原始碼目錄直接執行，建議先備份。

---

如有建議或問題，歡迎於 GitHub repo 提出 issue！
