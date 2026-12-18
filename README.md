<div align="center">

# 🎯 ALCPT 線上英語文能力測驗系統

**116 年版** · 空軍線上英測網站：模擬鑑測、聽力／閱讀練習、題庫與成績管理，新增 MFA、班級與好友、安全郵件驗證

![Python](https://img.shields.io/badge/Python-3.12%2B-3776AB?logo=python&logoColor=white)
![Django](https://img.shields.io/badge/Django-5.2.20-092E20?logo=django&logoColor=white)
![MySQL](https://img.shields.io/badge/MySQL-8.0%2B-4479A1?logo=mysql&logoColor=white)
![Branch](https://img.shields.io/badge/branch-116--1-blue)
![Platform](https://img.shields.io/badge/OS-macOS%20%7C%20Ubuntu-lightgrey)

> 這份 README 只為一件事而生：**讓零基礎的人，不用任何交接，照著做就装得起來。**

</div>

| 📦 原始碼倉庫 | <https://github.com/i-MaxYuan/ALCPT.git>（分支 `116-1`，本目錄即是） |
|---|---|
| 💻 開發／測試環境 | macOS + Python 3.14 + MySQL 8+（Linux/Ubuntu 通用） |

### 你要去哪裡？

| 情境 | 直接跳 |
|---|---|
| ✅ 電腦已裝好，只想開網站 | [3 行啟動](#3-行啟動已裝好只看這裡) |
| 🧍 第一次安裝，完全不懂 | [安裝主線（每步都有指令）](#安裝主線指令全部寫好照著複製貼上) |
| 🧯 出現錯誤訊息 | [疑難排解 FAQ](#疑難排解-faq裝不起來先看這裡) |
| 🏗 要部署上正式機 | [正式機部署](#正式機部署nginx--uwsgi) |
| 🆕 想知道 116-1 版改了什麼 | [116-1 版新功能](#參考手冊要查了再點)（參考手冊第一欄） |
| 🔤 看不懂名詞（.env、資料庫…） | [新手術語註解](#新手術語註解點選查閱) |

---

## 3 行啟動（已裝好只看這裡）

```bash
cd ~/Desktop/ALCPT116
source .venv/bin/activate
python manage.py runserver
```

✅ 瀏覽器打開 <http://127.0.0.1:8000/> 出現系統首頁＝成功。
👉 跑不起來或還沒裝？往下照「安裝主線」走一遍。

---

## 安裝流程總覽

```mermaid
flowchart LR
    A["① 選路線"] --> B["② 裝軟體"] --> C["③ 下載專案"] --> D["④ 裝 Python 套件"]
    D --> E["⑤ 設定 .env"] --> F["⑥ 匯入資料庫"] --> G["⑦ 編譯翻譯"] --> H["⑧ 啟動 🎉"]
```

> **遊戲規則**：每一步都有 ✅「完成憑證」欄位。做完一步先核對再往下，出錯時才找得到是哪裡斷了。
> 大概需要：Mac 約 30～60 分鐘（含下載）、虛擬機多抓 1 小時建機。

---

## 先選你的路線

| 你的電腦 | 路線 | 特徵 |
|---|---|---|
| 🍎 Mac | [**Route A：macOS**](#route-a-macos-全流程安裝a1-到-a10-照抄) | 本專案開發機，照做最不會出錯 |
| 🪟 Windows 10/11 | [**Route B：WSL2**](#route-b-windows-全流程安裝b1-到-b3然後接續-route-c) | 在 Windows 裡跑一個真正的 Ubuntu。⚠️ 不要用 .exe 原生裝 Python/MySQL，對新手最坎坷 |
| 🐧 虛擬機 | [**Route C：VirtualBox + Ubuntu**](#route-c-ubuntu-全流程安裝c1-到-c8-照抄) | 從零建一台 Ubuntu（含教學）。建機後指令與路線 B 完全相同 |

> 文中 **⧉ Ubuntu／WSL** ＝路線 B、C 共用的指令（都在 Ubuntu 終端機執行）；**🍎** ＝ Mac 專用。

---

## 安裝主線（指令全部寫好，照著複製貼上）

> 三條路線各有**獨立完整的指令清單**：找到自己那條，從第一步照抄到最後一步，中途不用看別人那條。
> ⚠️ 本專案是 **`116-1` 分支**（116 年度版）——下面的 git 指令已內含 `-b 116-1`，直接複製就不會錯；不會用 git 的看 [ZIP 下載法](#zip-下載116-1-分支)。

### Route A macOS 全流程安裝（A1 到 A10 照抄）

**A1 · 打開終端機**
`Cmd + 空白鍵` → 輸入 `terminal` → Enter。✅ 出現可打字的視窗。

**A2 · 安裝 Homebrew**（先打 `brew --version`，已有版本號就跳 A3）
到 <https://brew.sh/index_zh-tw> 複製首頁那行安裝指令貼進去；或：
```bash
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
```
問 `Press RETURN/ENTER to continue` → 按 Enter；要密碼 → 輸入開機密碼（**螢幕不顯示字是正常**）。
```bash
brew --version        # ✅ 出現 Homebrew 4.x.x
```

**A3 · 安裝必要軟體**（跑幾分鐘到十幾分鐘）
```bash
brew install python@3.14 mysql gettext pkg-config
```
```bash
python3 --version && mysql --version && msgfmt --version   # ✅ 三行都有版本號
```

**A4 · 啟動 MySQL 背景服務**
```bash
brew services start mysql    # ✅ Successfully started "mysql"
```

**A5 · 下載專案（116-1 分支）** ⭐
```bash
cd ~/Desktop
git clone -b 116-1 https://github.com/i-MaxYuan/ALCPT.git ALCPT116
cd ALCPT116
```
> 第一次打 `git` 若彈出「命令列開發工具」視窗 → 按【安裝】，跑完重做一次 A5。
```bash
ls manage.py Online_Exam alcpt templates .env.example Dump20241223.sql   # ✅ 全部列出、無 No such file
```
💡 不想用 git → [ZIP 下載法（116-1 分支）](#zip-下載116-1-分支)

**A6 · 建立 Python 虛擬環境並安裝套件**
```bash
cd ~/Desktop/ALCPT116
python3 -m venv .venv                # 只需第一次
source .venv/bin/activate            # ✅ 提示字元出現 (.venv)
python -m pip install --upgrade pip
pip install -r alcpt-pip-requirement.txt
```
✅ 結尾出現 `Successfully installed Django-5.2.20 ...`
💡 之後**每開新終端機**都要先跑 `source .venv/bin/activate`（🔰 [註解 2](#新手術語註解點選查閱)）

**A7 · 建立並編輯 `.env`**（🔰 [註解 1](#新手術語註解點選查閱)）
```bash
cp .env.example .env
open -e .env                          # 用「文字編輯」打開
```
把以下四項改成這樣（其他不動）：
```ini
DJANGO_SECRET_KEY=貼上亂碼            # 用下面指令產生，整串複製貼上
DJANGO_DEBUG=True
DJANGO_ALLOWED_HOSTS=127.0.0.1,localhost,[::1]
DB_PASSWORD=                          # 留空（brew 的 MySQL root 預設無密碼）
```
```bash
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```
✅ `Cmd + S` 存檔、關視窗。

**A8 · 建資料庫＋匯入資料**（⚠️ `--one-database` 一個字都不能少）
```bash
mysql -h 127.0.0.1 -u root            # 進 MySQL；有設過密碼才加 -p
```
在 `mysql>` 提示字元依序打這兩行（打完 Enter）：
```sql
CREATE DATABASE alcpt CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
exit;
```
回到終端機跑匯入與驗證：
```bash
mysql -h 127.0.0.1 -u root --one-database alcpt < Dump20241223.sql   # 等幾十秒
mysql -h 127.0.0.1 -u root -e "USE alcpt; SHOW TABLES;" | head       # ✅ 列出 alcpt_user 等資料表
```

**A9 · 編譯中英文翻譯**
```bash
python manage.py compilemessages      # ✅ 沒報錯即可
```

**A10 · 啟動並驗證** 🎉
```bash
python manage.py runserver
```
| 瀏覽器打開 | 應該看到 |
|---|---|
| <http://127.0.0.1:8000/health> | `{"status": "ok"}` |
| <http://127.0.0.1:8000/> | 系統首頁（有顯示＝MySQL 通了） |
| <http://127.0.0.1:8000/zh/> | 登入／註冊頁，可以開始用了 |

> 停止網站：終端機按 `Ctrl-C`。8000 被佔用：`python manage.py runserver 8080`。
> 下次再開只要 3 行 → [3 行啟動](#3-行啟動已裝好只看這裡)

### Route B Windows 全流程安裝（B1 到 B3，然後接續 Route C）

**B1 · 開 PowerShell（系統管理員）**
開始選單搜 `PowerShell` → 右鍵 →【以系統管理員身分執行】。

**B2 · 安裝 WSL2（Windows 裡的真正 Ubuntu）**
```powershell
wsl --install
```
跑完 → **重新開機** → 開機後自動出現 Ubuntu 安裝視窗（沒跳出就從開始選單打開 Ubuntu）等幾分鐘。

**B3 · 建立 Ubuntu 帳號與密碼**
依提示輸入：帳號（小寫英文名）、密碼（**輸入時不顯示字＝正常**）。這是 Linux 那边的帳號，跟 Windows 密碼無關。
✅ 打開 Ubuntu 視窗、提示字元結尾是 `$`。

**B4 · 跳去 [Route C](#route-c-ubuntu-全流程安裝c1-到-c8-照抄) 從 C2 開始照抄到 C8**（C1 是建虛擬機，B 路線跳過）。

> ❌ 三個常見失敗：訊息有「虛擬化」→ 進 BIOS 開 Intel VT-x／AMD-V 後重試；有「更新」→ 打 `wsl --update` 再重試；公司安全軟體攔截 → 改走路線 C 虛擬機。

### Route C Ubuntu 全流程安裝（C1 到 C8 照抄）

**C1 ·（已有 Ubuntu 跳過）用 VirtualBox 建一台 Ubuntu**
1. 裝 VirtualBox：<https://www.virtualbox.org/wiki/Downloads>（一路下一步）
2. 下載 ISO：<https://ubuntu.com/download/desktop> 取 **Ubuntu 24.04 LTS Desktop**（約 6GB）
3. VirtualBox【新增】：名稱 `ALCPT`、記憶體 **≥4096 MB**、磁碟 **40 GB**，其餘預設
4.【設定值】→【儲存】→ 光碟圖示 →【選擇一個儲存檔案】選 ISO → 確定
5.【開始】→ 選 `Try or Install Ubuntu` → 安裝精靈全程建議值（**記得設定開機密碼**，之後 sudo 一直要用）
6. 裝完重開機、【機器】→【光碟】移除 ISO；進桌面後按 `Ctrl + Alt + T` 開終端機
✅ Ubuntu 桌面＋終端機開著。

**C2 · 安裝必要軟體**（`sudo` 要求密碼＝剛建機設的密碼，不顯示字＝正常）
```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip mysql-server gettext pkg-config git
sudo apt install -y python3-dev build-essential libssl-dev libmysqlclient-dev
sudo systemctl start mysql && sudo systemctl enable mysql
```
```bash
python3 --version && mysql --version && msgfmt --version   # ✅ 三行都有版本號
```

**C3 · 下載專案（116-1 分支）** ⭐
```bash
cd ~/Desktop                          # 中文版 Ubuntu 可能叫 ~/桌面
git clone -b 116-1 https://github.com/i-MaxYuan/ALCPT.git ALCPT116
cd ALCPT116
```
```bash
ls manage.py Online_Exam alcpt templates .env.example Dump20241223.sql   # ✅ 同 A5 檢查
```
💡 不會 git → [ZIP 下載法](#zip-下載116-1-分支)

**C4 · 建立 Python 虛擬環境並安裝套件**（指令同 A6）
```bash
cd ~/Desktop/ALCPT116
python3 -m venv .venv
source .venv/bin/activate             # ✅ 出現 (.venv)
python -m pip install --upgrade pip
pip install -r alcpt-pip-requirement.txt
```

**C5 · 建立並編輯 `.env`**
```bash
cp .env.example .env
nano .env                             # 編輯模式；改完 Ctrl-O 按 Enter 存檔、Ctrl-X 離開
```
改四項同 A7：`DJANGO_SECRET_KEY`（亂碼）、`DJANGO_DEBUG=True`、`DJANGO_ALLOWED_HOSTS=127.0.0.1,localhost,[::1]`、`DB_PASSWORD=` 先留空（C6 完成後再改）。

**C6 · 建資料庫＋匯入＋建網站帳號**（⧉ 一律 `sudo mysql`，Ubuntu 的 root 不給密碼登入）
```bash
sudo mysql -e "CREATE DATABASE alcpt CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;"
sudo mysql --one-database alcpt < Dump20241223.sql
sudo mysql -e "CREATE USER IF NOT EXISTS 'alcpt'@'127.0.0.1' IDENTIFIED BY 'alcpt123'; GRANT ALL PRIVILEGES ON alcpt.* TO 'alcpt'@'127.0.0.1'; FLUSH PRIVILEGES;"
sudo mysql -e "USE alcpt; SHOW TABLES;" | head        # ✅ 列出資料表
```
然後 `nano .env` 把資料庫三行改成：
```ini
DB_USER=alcpt
DB_PASSWORD=alcpt123
DB_HOST=127.0.0.1
```

**C7 · 編譯中英文翻譯**
```bash
python manage.py compilemessages      # ✅ 沒報錯即可
```

**C8 · 啟動並驗證** 🎉
```bash
python manage.py runserver
```
✅ 驗證同 A10 那張表，在**虛擬機內的瀏覽器**開 <http://127.0.0.1:8000/>。
> 💡 想在外面 Windows/Mac 的瀏覽器看？見 [FAQ Q23](#疑難排解-faq裝不起來先看這裡)。

### ZIP 下載（116-1 分支）

不會用 git 的人用這個，0 指令：
1. 瀏覽器開 **<https://github.com/i-MaxYuan/ALCPT/tree/116-1>**（網址已鎖定 `116-1` 分支）
2. 按綠色按鈕 **`<> Code` → `Download ZIP`**，等下載完成
3. 到「下載」資料夾把 `ALCPT-116-1.zip` **按兩下解壓縮**
4. 移到桌面、重新命名成 **`ALCPT116`**
5. ⚠️ 打開 `ALCPT116` 要**直接看到** `manage.py`；若多一層同名資料夾，把裡層拖出來
6. ⚠️ ZIP 不含 `.env` 和 `.venv` → 之後步驟（A6～A10／C4～C8）**一步都不能跳**

<details>
<summary><b>✅ 安裝完成自我檢查表（8 項全過＝以後不用再碰安裝）</b></summary>

- [ ] 環境工具就緒：🍎 `brew --version`／🪟 能開 Ubuntu 終端機／🐧 虛擬機可開終端機
- [ ] `python3 --version`、`mysql --version` 都有版本號
- [ ] MySQL 背景執行中：🍎 `brew services list`＝`started`／⧉ `sudo systemctl status mysql`＝`active (running)`
- [ ] `ls` 看得到 `manage.py`、`alcpt`、`templates`、`Dump20241223.sql`
- [ ] 提示字元有 `(.venv)`
- [ ] 曾出現 `Successfully installed`
- [ ] `.env` 存在且金鑰非 `change-me`、`DJANGO_DEBUG=True`
- [ ] `SHOW TABLES` 列得出資料表；瀏覽器看得到首頁

</details>

---

## 參考手冊（要查了再點）

<details>
<summary><b>🆕 116-1 版新功能</b></summary>

| 功能 | 說明 | 相關 |
|---|---|---|
| 安全郵件驗證／重設密碼 | 驗證信與重設密碼連結改為**一次性安全代幣**（selector＋雜湊存放、有效期、用過即失效），不再用可解碼的舊連結 | `alcpt/email.py`、`EmailToken` 表（遷移 0020）、`templates/email/` |
| 班級與好友頁 | 新頁面 **`/community/`**（登入後可達）：好友搜尋／邀請／接受／移除／封鎖、班級（Classroom）建立與成員管理；班級由系統管理員或班級管理者維護，好友**不**附帶成績權限 | `alcpt/community.py`、`Friendship`／`Classroom` 表（遷移 0021） |
| 新手操作引導 | 首次進入公告頁自動顯示導覽，可在個人設定開關（`guide_enabled`／`guide_done`），社群頁可重播 | `templates/components/guide.html` |
| 帳號啟用／匯入預覽 | 管理員新增或批次匯入帳號後顯示匯入預覽與**啟用連結頁**，本人自行設定密碼 | `alcpt/system.py`、`templates/user/activation.html` |
| MFA 嘗試鎖定入庫 | 連錯計數與鎖定的來源改為資料庫（不再只靠記憶體／行程內狀態），uwsgi 多程序下仍有效 | `MfaAttempt` 表（遷移 0022）、`alcpt/mfa.py` |
| 歷史遷移自動修復 | 兩支 `0002` 遷移重複建表改為「表已存在就跳過」；`0021` 另相容舊 dump 的 `user.id` INT 欄位，全新庫與舊庫都能 `migrate` | `alcpt/migrations/0002_*.py`、`0021_*.py` |

> 完成 `git pull` 後記得跑 `python manage.py migrate`（0020～0022 是新表），否則社群頁與郵件驗證會報資料表不存在。

</details>

<details>
<summary><b>🧾 .env 全變數速查表</b></summary>

讀取順序：系統環境變數 > `.env`。格式 `KEY=value`，`#` 開頭是註解。

**必要**

| 變數 | 範例 | 說明 | 不設會怎樣 |
|---|---|---|---|
| `DJANGO_SECRET_KEY` | 50 字隨機字串 | 簽名金鑰（session/CSRF）；正式機禁用 `change-me` | DEBUG=True 用內設不安全金鑰；False 直接啟動失敗 |
| `DJANGO_DEBUG` | 本機 `True`／正式 `False` | True＝顯示錯誤細節＋Django 服務靜態檔 | 預設 False |
| `DJANGO_ALLOWED_HOSTS` | `127.0.0.1,localhost,[::1]` | 允許的網域（逗號分隔）；正式機加網域/IP | DEBUG=False 沒設會一直 400 DisallowedHost |

**資料庫**

| 變數 | 範例 | 說明 |
|---|---|---|
| `DB_ENGINE` | `mysql.connector.django` | 驅動，一般不改 |
| `DB_NAME` / `DB_USER` / `DB_PASSWORD` | `alcpt`／`root` 或 `alcpt`／密碼 | 帳密見路線 A（A7）／路線 C（C6） |
| `DB_HOST` / `DB_PORT` | `127.0.0.1` / `3306` | 同機 MySQL 就用預設 |

**郵件（註冊驗證／重設密碼信）**

| 變數 | 範例 | 說明 |
|---|---|---|
| `GMAIL_USER` / `GMAIL_APP_PASSWORD` | xxx@gmail.com / 16 碼 | Gmail 要先開兩步驟驗證，再到「應用程式密碼」產生 16 碼（不是登入密碼！） |
| `EMAIL_HOST` / `EMAIL_PORT` / `EMAIL_USE_TLS` | `smtp.gmail.com` / `587` / `True` | 用 Gmail 不用改 |
| `SITE_URL` | `http://127.0.0.1:8000` | 郵件內連結前綴；正式機改 https 網域 |
| `EMAIL_BACKEND` | 選填 | 本機不想真發信：設 `django.core.mail.backends.console.EmailBackend`，信會印在終端機 |
| `EMAIL_HOST_USER` / `EMAIL_HOST_PASSWORD` | 選填 | 有設就覆蓋 `GMAIL_USER`／`GMAIL_APP_PASSWORD`，用於發信帳號與一般帳號不同的場合 |

**排程與備份**

| 變數 | 說明 |
|---|---|
| `CRON_LOG_PATH` | cron 日誌路徑，**目錄必須先存在**；不設寫到專案 `logs/crontab.log` |
| `DBBACKUP_LOCATION` | 備份存放目錄；不設寫到 `backup_files/` |
| `CACHE_TABLE` | 資料庫快取表名（預設 `alcpt_cache`，供線上人數等快取用） |

**MFA 微調（都有預設值）**

| 變數 | 預設 | 說明 |
|---|---|---|
| `MFA_TOTP_VALID_WINDOW` | 1 | 驗證碼寬容幾個 30 秒週期 |
| `MFA_CHALLENGE_TIMEOUT_SECONDS` | 600 | 登入後 MFA 挑戰有效秒數 |
| `MFA_SETUP_TIMEOUT_SECONDS` | 600 | 設定頁 QR Code 有效秒數 |
| `MFA_MAX_VERIFY_ATTEMPTS` / `MFA_VERIFY_LOCKOUT_SECONDS` | 5 / 900 | 錯 5 次鎖 15 分鐘（按使用者+IP 計） |

**正式機 HTTPS（本機用 http 全部保持 False／0！）**

| 變數 | 注意 |
|---|---|
| `DJANGO_SESSION_COOKIE_SECURE` / `DJANGO_CSRF_COOKIE_SECURE` | DEBUG=False 自動 True。⚠️ 本機 http 誤設 True＝登入後馬上變未登入 |
| `DJANGO_SECURE_SSL_REDIRECT` | True＝http 全導向 https；本機開會導向失敗 |
| `DJANGO_SECURE_HSTS_SECONDS` 等 HSTS 組 | 正式機 https 穩定了才開；先確認所有子網域都支援 https |
| `DJANGO_SESSION_COOKIE_AGE` / `DJANGO_SESSION_SAVE_EVERY_REQUEST` | 預設 1800 秒，True 時每次請求續期 |

</details>

<details>
<summary><b>👤 角色權限與管理員帳號怎麼建</b></summary>

權限是**位元相加制**（欄位 `privilege`）：

| 角色 | 權限值 | 角色 | 權限值 |
|---|---:|---|---:|
| Testee 受測者 | 1 | TBManager 題庫審核 | 8 |
| Viewer 成績檢閱 | 2 | TestManager 考試管理 | 16 |
| TBOperator 題目錄入 | 4 | SystemManager 系統管理 | 32 |

全部角色＝63；註冊的人預設只有 1（受測者）。⚠️ 本專案 `/admin/` 沒註冊自有資料表，**改權限要用指令不是開網頁**：

```bash
python manage.py shell
```
```python
from alcpt.models import User
u = User.objects.get(reg_id='你的帳號ID')
u.privilege = 63
u.save()
exit()
```

或 SQL：`UPDATE alcpt.alcpt_user SET privilege = 63 WHERE reg_id = '你的帳號ID';`
想登入 dump 裡的舊帳號（如 `Maxium1997`）？密碼雜湊沒人知道，用 `u.set_password('新密碼'); u.save()` 改密碼即可。

</details>

<details>
<summary><b>🔐 MFA 多因子認證（116 版新增，第一次登入必遇）</b></summary>

- 註冊／登入後若未綁定 MFA，會被**強制導向設定頁** → 手機裝 Google Authenticator／Authy 掃 QR Code，輸入 6 碼完成。
- 完成時給一組**備用碼**——存好！手機不見時用（每個只能用一次）。
- 之後每次登入多輸入一組 6 碼；可勾「信任此裝置」；驗證碼連錯 5 次鎖 15 分鐘（計數存資料庫 `MfaAttempt` 表，正式機多程序也可靠）。
- 換手機／忘碼：備用碼登入，或請管理員 `u.mfa_enabled=False; u.save()` 重設。
- 改密碼也要 MFA，且會撤銷所有信任裝置。設計細節見 `修改內容新增補包/ALCPT116功能與更改需求整合報告.md` 帳號與多因子章節。

</details>

<details>
<summary><b>💾 自動備份與排程（cron）</b></summary>

| 頻率 | 工作 |
|---|---|
| 每 1 分鐘 | 全庫備份到 `DBBACKUP_LOCATION`（預設 `backup_files/`）——正式機行為，開發機建議關 |
| 每日 03:15 | 清理過期 MFA 信任裝置 |

```bash
python manage.py crontab add / show / remove   # 啟用／查看／移除排程
python manage.py dbbackup                       # 手動備份
python manage.py dbrestore [--input-file=xxx.gz]  # 手動還原（⚠️ 直接覆蓋現有資料）
```
> ⚠️ 每分鐘備份很吃磁碟空間；開發機建議 `crontab remove`。

</details>

<details>
<summary><b>🌐 中英文語系切換</b></summary>

- 網址前綴 `/zh/`（繁中）、`/en-us/`（英文）；根網址依瀏覽器語言自動導向。
- 翻譯檔在 `alcpt/locale/zh/LC_MESSAGES/django.po`；**改完一定要** `python manage.py compilemessages`（Django 只讀編譯後的 .mo）。
- 登入後預設落地頁：`settings.py` 的 `LOGIN_REDIRECT_URL = '/zh/proclamation'`；改成 `en-us` 即「登入後進英文介面」。

</details>

<details>
<summary><b>📁 目錄結構與檔案意義</b></summary>

```
ALCPT116/
├── manage.py                  # 所有指令的入口（runserver/migrate...）
├── Online_Exam/               # 設定層
│   ├── settings.py            # 全部設定（先讀這個）
│   ├── urls.py                # 網址路由總表
│   └── wsgi.py                # 正式機進入點
├── alcpt/                     # 核心 App（業務邏輯 90%）
│   ├── models.py              # 資料表定義
│   ├── views.py registration.py exam.py question.py ... # 各領域頁面
│   ├── mfa.py middleware.py   # ★ MFA 與攔截中介層
│   ├── email.py               # ★ 一次性安全代幣：郵件驗證／重設密碼
│   ├── community.py           # ★ 班級與好友（/community/）
│   ├── definitions.py decorators.py  # 權限常數與檢查
│   ├── migrations/            # 資料庫結構版本紀錄
│   └── locale/zh/             # 中翻英翻譯檔
├── templates/                 # 124 支 HTML 模板（layout/ 為共用版面）
├── static/  media/            # 靜態檔／上傳檔（頭像、音檔）
├── backup_files/              # cron 自動備份輸出
├── alcpt-pip-requirement.txt  # 套件清單（Django 5.2.20 LTS 安全版）
├── .env.example → .env        # 設定範本 → 你的設定（不上傳）
├── Dump20241223.sql           # 完整資料庫備份
├── ALCPT_nginx.conf ALCPT_uwsgi.ini uwsgi_params  # 正式機部署範本
└── 修改內容新增補包/           # ★ 116 版功能整合／資安／郵件修復報告，接手必讀
```

</details>

<details>
<summary><b>⌨️ 常用指令 Cheat Sheet（先 activate 再執行）</b></summary>

| 我想… | 指令 |
|---|---|
| 啟動網站 | `python manage.py runserver`（換 port：`runserver 8080`） |
| 給手機同 WiFi 測 | `python manage.py runserver 0.0.0.0:8000` |
| 環境健檢 | `python manage.py check` |
| 改完 models 產生遷移 | `python manage.py makemigrations && python manage.py migrate` |
| 直接操作資料庫 | `python manage.py dbshell` |
| 改權限/改密碼 | `python manage.py shell` |
| 備份／還原 | `python manage.py dbbackup`／`dbrestore` |
| 排程增卸 | `python manage.py crontab add`／`remove` |
| 重新編譯翻譯 | `python manage.py compilemessages` |
| 收集靜態檔（正式機） | `python manage.py collectstatic` |
| 跑測試 | `python manage.py test`（⚠️ 見已知問題 #1） |

</details>

---

## 正式機部署（nginx + uwsgi）

> 參考官方 Wiki《景睿_在Ubuntu 20.04.01建置開發用環境(ALCPT 112)》更新至 116 版。
> 架構：**瀏覽器 → nginx（門警：收 http/https、發靜態檔）→ uwsgi（總機：12 個程序跑 Django）→ MySQL**。`runserver` 只給開發用。

<details>
<summary><b>部署六步（每步含指令與預期結果）</b></summary>

**① 前置**：Ubuntu 22/24，照安裝主線先跑通一次；`.env` 改正式值（`DEBUG=False`、真金鑰、`ALLOWED_HOSTS=網域`、HTTPS 組照[參考手冊速查表](#參考手冊要查了再點)）。

**② 裝 nginx＋uwsgi**
```bash
sudo apt install -y nginx
curl http://127.0.0.1/            # ✅ 出現 Welcome to nginx
source .venv/bin/activate && pip install uwsgi && uwsgi --version
```
> 80 埠不是 nginx？可能是 apache：`sudo systemctl disable --now apache2 && sudo systemctl restart nginx`

**③ 改 `ALCPT_uwsgi.ini`**——只需補一行 `home`（虛擬環境**絕對路徑**，不能用 `~`；查路徑 `realpath .venv`）：
```ini
home = /home/你的帳號/ALCPT116/.venv
```
> ⚠️ `socket = /tmp/ALCPT.sock` 要與 nginx 的 upstream 一字不差，差一個字就 502。

**④ 改 `ALCPT_nginx.conf` 4 個必改處**

| 位置 | 改成 |
|---|---|
| `server_name` | 你的網域或 IP |
| `location /media { alias ... }` | 專案 `media/` 絕對路徑 |
| `location /static { alias ... }` | 專案靜態檔絕對路徑 |
| `include ... uwsgi_params` | 專案 `uwsgi_params` 絕對路徑 |

> `upstream` 已是 `/tmp/ALCPT.sock` 不用動；順手刪掉範本 `alias` 上方殘留的孤立 `<` 字元，否則 `nginx -t` 報語法錯。

**⑤ 啟用並啟動**
```bash
python manage.py collectstatic --noinput
sudo ln -s /home/你的帳號/ALCPT116/ALCPT_nginx.conf /etc/nginx/sites-enabled/ALCPT_nginx.conf
sudo nginx -t && sudo systemctl restart nginx     # ✅ syntax is ok
uwsgi --ini ALCPT_uwsgi.ini                        # （於虛擬環境、專案根目錄執行）
curl http://127.0.0.1/health                       # ✅ {"status": "ok"} 全鏈路通了
```

**⑥ 收尾**：`python manage.py crontab add`；uwsgi 包進 systemd 開機自啟；HTTPS 用 `sudo apt install certbot python3-certbot-nginx && sudo certbot --nginx`；防火牆 `sudo ufw allow 'Nginx Full'`。

**症狀速查**：502＝uwsgi 沒起/socket 不一致/home 錯｜靜態檔 404＝alias 指錯或沒 collectstatic｜500 DisallowedHost＝`ALLOWED_HOSTS` 沒加網域。

</details>

<details>
<summary><b>📖 舊版 Wiki（112 版）與本 README 差異對照——以本 README 為準</b></summary>

| 項目 | 舊 Wiki（112／Ubuntu 20.04） | 本 README（116 版） |
|---|---|---|
| Django | `pip install django==3.2`＋逐個裝套件 | `pip install -r alcpt-pip-requirement.txt`（5.2.20 LTS 安全版一次到位） |
| 設定方式 | 直接改 settings.py | 全部走 `.env`（當時沒有這機制） |
| MFA | 無 | 116 新增，需手機 TOTP App |
| MySQL root | `ALTER USER ... mysql_native_password`（密碼 alcptalcpt） | 建專案專用帳號；`mysql_native_password` 在 MySQL 9+ 已移除 |
| dump 檔 | `Dump20221218.sql` | `Dump20241223.sql`（加 `--one-database`） |
| 虛擬環境 | pipenv／virtualenv | `.venv`（標準 venv） |
| uwsgi ini | 手改 chdir | 現版 `%d` 自動定位，只補 `home` |
| gettext | 第 8/11 點重複出現 | 已整合進安裝主線（做一次） |

</details>

---

## 疑難排解 FAQ（裝不起來先看這裡）

**最常見 3 錯，先試這組：**

| 錯誤 | 90% 的解法 |
|---|---|
| `Couldn't import Django...` | 沒啟用虛擬環境→ `source .venv/bin/activate` 再跑 |
| 連不上資料庫（2003/1045/1049） | MySQL 沒啟動（🍎 `brew services start mysql`／⧉ `sudo systemctl start mysql`）或 `.env` 帳密不對 |
| 登入後馬上被登出 | 本機 http 卻把 HTTPS 那組變數設了 True → 全部改 False |

<details>
<summary><b>🧨 安裝／環境類錯誤（Q1, Q8, Q16, Q21, Q23）</b></summary>

**Q1. `Couldn't import Django...`** → 虛擬環境沒啟用。`source .venv/bin/activate`（提示字元要有 `(.venv)`），或直接用 `.venv/bin/python manage.py ...`。

**Q8. `pip install` 時 mysqlclient 編譯失敗（mysql_config not found）** → 🍎 `brew install mysql pkg-config`；⧉ `sudo apt install pkg-config libmysqlclient-dev python3-dev build-essential` 後重裝。本專案預設驅動其實是純 Python 的 `mysql-connector-python`，卡住可暫時把 requirements 裡 mysqlclient 那行註解掉，不影響本機開發。

**Q16. `[Errno 48] Address already in use`** → 8000 被佔用：關掉另一個 runserver 或 `runserver 8080`；找佔用者 `lsof -i :8000`。

**Q21. 🪟 `wsl --install` 失敗** → 提到「虛擬化」：BIOS 開 Intel VT-x/AMD-V 後重試；提到「更新」：`wsl --update` 再試；公司安全軟體攔截 → 改走路線 C 虛擬機。

**Q23. 🐧 虛擬機裡正常、宿主機連不到 `127.0.0.1:8000`** → VirtualBox NAT 隔離所致。①【設定值】→【網路】→【進階】→【連接埠轉發】：主機 8000→來賓 8000；或 ② 改「橋接網卡」後用虛擬機 IP（`ip a` 查）連線。

</details>

<details>
<summary><b>🗄 資料庫類錯誤（Q2～Q7, Q22）</b></summary>

**Q2. `DJANGO_SECRET_KEY must be set when DEBUG is disabled`** → `.env` 不存在或金鑰還是 `change-me`。照路線 A 的 A7／路線 C 的 C5 補。

**Q3. `(2003) Can't connect to MySQL server`** → MySQL 沒啟動或 host/port 錯。啟動：🍎 `brew services start mysql`／⧉ `sudo systemctl start mysql`；核對 `.env` 的 `DB_HOST/DB_PORT`。

**Q4. `(1045) Access denied for user 'root'@'localhost'`** → `.env` 的 `DB_PASSWORD` 與實際不符（特殊字元注意引號）。測 `mysql -h 127.0.0.1 -u root -p` 能否登入。

**Q5. `(1049) Unknown database 'alcpt'`** → 資料庫沒建。照路線 A 的 A8／路線 C 的 C6 做。

**Q6. 匯入 dump 後 root 突然登不入／密碼變了** → 匯整份時忘了 `--one-database`，dump 的 `mysql.user` 蓋掉了你的帳號。用 `mysqld --skip-grant-tables` 免登入模式重設 root 密碼，重匯一次並加參數。

**Q7. `Unknown collation: 'utf8mb4_0900_ai_ci'`** → MySQL 5.7 以下匯不進去，此 dump 需要 **8.0+**，升級。

**Q22. ⧉ `mysql -u root -p` 出現 `(1698) Access denied`** → Ubuntu 預設 root 只准 sudo 登入，不是壞了。改用 `sudo mysql ...`，並確認 `.env` 已設 `DB_USER=alcpt`／`DB_PASSWORD=alcpt123`。

</details>

<details>
<summary><b>🖥 網頁與功能類問題（Q9～Q15, Q17, Q20）</b></summary>

**Q9. 登入成功馬上被登出／CSRF 錯誤** → 本機用 http 卻把 `DJANGO_SESSION_COOKIE_SECURE`／`DJANGO_CSRF_COOKIE_SECURE`／`DJANGO_SECURE_SSL_REDIRECT` 設了 True → 全改 False。

**Q10. 樣式全跑掉、CSS/JS 404** → DEBUG=False 時 Django 不服務靜態檔（需 collectstatic＋nginx）；先確認 DEBUG=True，並硬重刷瀏覽器（Cmd-Shift-R）。

**Q12. 中英文切換沒反應** → 沒跑 `python manage.py compilemessages`（或 gettext 沒裝）。

**Q13. `manage.py test` 建測試庫失敗（duplicate alcpt_locationurl）** → 兩支 `0002` 重複建表的舊問題已在 `116-1` 修復（遷移改為偵測既有表就跳過）。若仍失敗：先 `git pull` 取最新遷移，再清掉殘留測試庫重跑（`DROP DATABASE test_alcpt;`）。

**Q14. check 出現 `urls.W005: admin namespace isn't unique`** → 只是警告，可忽略。

**Q15. 驗證碼圖片顯示不出來／500** → `pip install --force-reinstall Pillow==12.2.0`；空資料庫確認已 `migrate`。

**Q17. 聽力練習沒聲音** → 音檔在 `media/`；空資料庫沒有音檔紀錄屬正常；正式機查 nginx alias 與 `media/` 權限。

**Q20. `/admin/` 登不入或沒內容** → 本專案自訂 User 沒接 `is_staff`/`PermissionsMixin`、`admin.py` 未註冊模型；**管理走網站本身頁面**，`/admin/` 基本不使用。

</details>

<details>
<summary><b>✉️ 郵件／排程／其他（Q11, Q18, Q19）</b></summary>

**Q11. 註冊／重設密碼收不到信** → Gmail 要用「應用程式密碼」且先開兩步驟驗證；本機可設 `EMAIL_BACKEND=django.core.mail.backends.console.EmailBackend` 讓信印在終端機；信裡的驗證／重設連結為**一次性且會過期**（申請新連結後舊連結失效）；手動測：`manage.py shell` → `from django.core.mail import send_mail; send_mail('t','b','a@gmail.com',['你的信箱'])`。

**Q18. cron 沒跑／找不到日誌** → 本機先手動開過一次 `crontab -e`；`crontab show` 確認；`CRON_LOG_PATH` 目錄要先存在；macOS 可能要在「系統設定→隐私與安全性→完整磁碟存取權」給 cron 授權。

**Q19. `backup_files/` 越來越大** → 正常（每分鐘備份）。設輪替刪除策略，或開發機 `crontab remove`。

</details>

---

## 新手術語註解（點選查閱）

> 安裝主線只講「怎麼做」；所有「這是什麼／為什麼」都在這裡，**不看也能裝**。

<details>
<summary><b>註解 1｜.env 是什麼？為什麼要隱藏？為什麼要自己做一個？</b>（最多人問）</summary>

**一句話**：`.env` 是一張「只有你電腦適用的設定表」——密碼、密鑰、郵件帳號等**不能跟著程式碼到處跑的機密**都寫在這裡。

**它是什麼？** 專案的「程式碼」每台電腦都一樣；但「你這台的設定」人人不同：MySQL 密碼、發信 Gmail、存放位置……這些寫在 `.env`，一行一條 `名稱=值`，程式啟動時（`runserver`）第一句話就是讀它（`settings.py` 的 `load_env_file()`）。
**類比**：程式碼＝全世界同一份的家具組裝說明書；`.env`＝你家的戶型圖與門鎖密碼。說明書再清楚，沒有你家的資料也組不起來。

**為什麼要「隱藏」？三個原因：**
1. **裡面有 secrets**：資料庫密碼、郵件密碼、SECRET_KEY 都在。GitHub 是半公開空間，所以 `.env` 從不上傳（仓库裡只有空白範本 `.env.example`）——程式碼公開，密碼不外洩。
2. **每人電腦都不同**：寫死在程式碼裡，你改一下我改一下就會互相覆蓋；拆出來大家才能共用同一份程式碼。
3. **防呆**：Mac/Linux 的慣例是「檔名以 `.` 開頭＝預設不顯示」，這就是隱藏檔的全部原理——只是顯示慣例，避免誤改誤刪。

**想親眼看到它？** 終端機 `ls -la`；🍎 Finder 按 `Cmd + Shift + .` 切換顯示隱藏檔。別把 `.env` 傳给别人——那等於給門鎖鑰匙。

**為什麼「先複製再修改」？** `.env` 要求一行一條 `名稱=值`，從空白手打易錯格式；`.env.example` 是已印好欄位的空白表格，`cp` 過來照步驟填 3 格就好。

**改完何時生效？** `Ctrl-C` 停 runserver 再重啟才會重讀（執行中不會自動更新）。

</details>

<details>
<summary><b>註解 2｜虛擬環境（.venv）是什麼？為什麼需要它</b></summary>

**一句話**：`.venv` 是「這個專案專屬的套件抽屜」，避免不同專案的套件版本互相打架。

一台電腦可能有多個 Python 專案：A 要 Django 3、B 要 Django 5，混裝就壞。虛擬環境幫每個專案開一個資料夾（這裡是 `.venv/`），套件各裝各的：
- `python3 -m venv .venv`＝蓋新抽屜（一次）
- `source .venv/bin/activate`＝宣告「接下來的 Python 指令都走這個抽屜」；提示字元出現 `(.venv)` 才生效
- `pip install -r ...`＝把清單上的套件買進這個抽屜
- 為什麼每開新終端機都要再 activate？「走哪個抽屜」只在當前視窗有效，關掉即重置——設計如此，不是壞了。

`.venv` 開頭是 `.`（隱藏）且**不在 GitHub 上**（幾百 MB 套件不必進版控）——所以下載下來它不存在，必須自己建自己裝——這就是 ZIP 下載者「A6 起／C4 起不能跳」的原因。

</details>

<details>
<summary><b>註解 3｜MySQL、資料庫、dump、匯入是什麼</b></summary>

**一句話**：MySQL 是「專門存放與查找大量表格資料的背景軟體」；dump 是把整套資料備份成一個文字檔；匯入就是把備份裝回去。

把資料庫想成超強化、多人同時存取、不會卡的 Excel：每張工作表叫「資料表」（table），本專案數十張（dump 內含 81 張），如 `alcpt_user`（帳號）、`alcpt_question`（題目）。MySQL 就是管理它們的背景軟體（所以要先啟動）。網頁每次顯示題目、存成績，都是透過 `.env` 裡的設定去「問」MySQL 要資料。

- **dump**：`Dump20241223.sql`＝把整顆資料庫「拍照存檔」成 SQL 文字檔。
- **匯入**：`mysql < Dump20241223.sql` 請 MySQL「照檔案重播一遍」，立刻擁有備份當下所有資料。
- **migrate**：不想要舊資料時，讓 Django 照 `alcpt/migrations/` 的藍圖從空白蓋一套**空表**——結構一樣、裡面沒有任何資料。

</details>

<details>
<summary><b>註解 4｜隨機密鑰（SECRET_KEY）是什麼，要用來幹嘛</b></summary>

**一句話**：它是 Django 的「專屬印章」，驗證「你是你」，防偽造防竄改。

登入後瀏覽器裡那張「已登入憑證」（session/cookie）是 Django 用 SECRET_KEY 蓋章簽名的。有人想自稱「我是管理員」，沒有印章就簽不出對得上的章，立刻失效。
- **為什麼要隨機又保密**：`change-me` 是公開的範例值＝人人都拿得到這枚印章＝人人能偽造。自己產生一組別人猜不到的長亂碼，印章才只属于你。
- **換了會怎樣**：舊憑證全失效，所有人重新登入一次（正常現象）。
- 本機這組跟正式機那組不同沒關係，各用各的。

</details>

<details>
<summary><b>註解 5｜GitHub、倉庫、分支、ZIP 有什麼不同</b></summary>

**一句話**：GitHub＝程式碼的網路雲端（含完整歷史）；倉庫＝一個專案；分支＝同一專案的「不同版本」；ZIP＝某版本此刻的快照。

- **倉庫（repo）**：專案在 GitHub 上的家：<https://github.com/i-MaxYuan/ALCPT>，存所有檔案＋每次修改的歷史，可回溯任何人任何時点的改動。
- **分支（branch）**：平行版本。master 是舊學年度、`116-1` 是本年度版——所以 clone 要 `-b 116-1`、ZIP 要開對分支頁面。
- **ZIP vs clone**：ZIP＝列印此刻樣子，無歷史，更新要整個重抓；clone＝接上雲端＋歷史，之後 `git pull` 一行更新。長期維護→clone；跑一次看看→ZIP。
- 小知識：`.env`、`.venv` 被 `.gitignore` 標記，ZIP 與 clone 都抓不到——保密與減重的設計，不是檔案不見。

</details>

<details>
<summary><b>註解 6｜為什麼網址是 http://127.0.0.1:8000</b></summary>

**一句話**：`127.0.0.1`＝「這台電腦自己」的固定代號；`8000`＝runserver 開的門牌号（port）。

`127.0.0.1` 是特殊的「迴環地址」——不管哪台電腦，打它都指「打這句話的這台自己」，資料不出電腦。`localhost` 是別名。一台電腦同時開很多網頁服務，靠埠號區分：本專案預設 8000，被佔用就改 8080（換個門牌）。
**别人想看？** 同 WiFi 裝置把 `127.0.0.1` 換成這台的區網 IP，且 runserver 要改 `runserver 0.0.0.0:8000` 才聽得到外面；🐧 虛擬機情況見 [FAQ Q23](#疑難排解-faq裝不起來先看這裡)。

</details>

<details>
<summary><b>註解 7｜brew、apt、pip、sudo 有什麼不同</b></summary>

**一句話**：前三個都是「幫你裝東西的工具」，裝的層面不同；`sudo` 不是安裝器，是「借管理員權限執行指令」。

| 指令 | 屬於 | 裝什麼／做什麼 | 用在哪 |
|---|---|---|---|
| `brew` | 🍎 macOS 軟體市集 | 系統軟體（Python、MySQL…） | 路線 A（A2～A4） |
| `apt` | 🐧 Ubuntu 內建安裝器 | 同上（Ubuntu 版） | 路線 B／C（C2） |
| `pip` | Python 的套件市集 | Python 程式庫（Django、plotly…） | A6／C4（裝進 `.venv` 抽屜） |
| `python3` | Python 直譯器本身 | 執行 `manage.py` 等 | 步驟 3～7 全部 |
| `sudo` | 所有 Mac/Linux | 「以系統管理員身分執行這條」，會要密碼（不顯示字是常態） | Ubuntu 裝套件、`sudo mysql` |

層面關係：brew／apt 裝「電腦上大家共用的軟體」；pip 裝「某個專案要用的程式庫」——兩邊都會遇到，各管各的、不衝突。

</details>

---

## 已知問題與注意事項

- **兩支 `0002` migration 重複建表**：已修復——遷移改為「表已存在就跳過」，`0021` 亦相容舊 dump 的使用者 ID 欄位；全新空白庫與舊庫都能 `migrate`（`manage.py test` 因此可正常建測試庫）
- `permission_check` 多數只守 GET：二次開發新增 POST 路由請自行補權限檢查（報告 P0-4）
- PDF 下載以 CWD 相對路徑開檔：`runserver` 要在專案根目錄執行（uwsgi 部署注意 P2-7）
- 首頁「線上人數」無心跳會灌水（P2-5）；`/reg_online_list` 公開可見有個資疑慮
- cron 每分鐘全庫備份：正式機注意磁碟空間與輪替
- `credentials.csv`、`.env`、`backup_files/`、`Dump20241223.sql` 含敏感資訊／真實個資，外流時輪換密碼、交付前留意

## 專案文件索引

| 文件 | 內容 |
|---|---|
| `修改內容新增補包/ALCPT116功能與更改需求整合報告.md` | 全站功能盤點＋需求清單（P0×10/P1×20/P2×15/P3×12）＋修復路線圖＋引導/好友/班級新增需求 |
| `修改內容新增補包/ALCPT116資安風險報告.md` | 資安風險盤點 |
| `修改內容新增補包/ALCPT116Email系統修復計畫.md` | 郵件驗證／重設密碼一次性代幣修復計畫 |
| `修改內容新增補包/ALCPT116視覺化摘要.md` | 全站架構與問題視覺化摘要 |
| [GitHub Wiki](https://github.com/i-MaxYuan/ALCPT/wiki) | 歷史文件；《景睿_在Ubuntu 20.04.01建置開發用環境(ALCPT 112)》已被[部署節](#正式機部署nginx--uwsgi)吸收更新，兩版差異見該節摺疊表 |
| `agent.md` | 給 AI 編碼助手的指南（跟安裝無關） |
| 系統使用手冊／系統文件 PDF | 網站上線後頁尾下載（`static/document/`） |

---

<div align="center">

**🎉 装好了？** 每天啟動就是那 3 行：<br>
`cd ~/Desktop/ALCPT116` → `source .venv/bin/activate` → `python manage.py runserver`

</div>


## Render 公告與登入設定

部署新版前請備份資料庫，執行 `python manage.py migrate`，再啟動新版服務。遷移 0023 保留舊公開公告，加入收件範圍、上架狀態與郵件寄送紀錄。

- 設定 `DJANGO_SESSION_COOKIE_AGE=1800` 和 `DJANGO_SESSION_SAVE_EVERY_REQUEST=True`。若已有舊值，請同步更新。閒置逾時前可按「繼續使用」，不影響考試截止時間。
- 寄信需設定 `EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend`、`EMAIL_HOST`、`EMAIL_PORT`、`EMAIL_USE_TLS`、`EMAIL_HOST_USER`、`EMAIL_HOST_PASSWORD`。請在部署平台保管密碼，並確認服務可連線至指定 SMTP 主機。
- 從「系統管理員 → 公告與統一寄信」新增站內公告，預設限登入者閱覽。指定帳號請每行輸入一個。公開公告可供訪客閱讀。發布不會自動寄信。
- 上架後可預覽收件地址數量，確認後才以密件副本寄給範圍內已驗證的信箱。每則公告僅允許一次寄送，每批最多 50 個地址。批次接受數不代表每位收件者都已收到。若中途失敗或長時間顯示寄送中，先查郵件服務紀錄，避免重複寄信。

### 直接寄送 Email

「系統管理員 → 統一寄送 Email」可直接撰寫信件，不需建立公告。指定使用者帳號或全部使用者後，會排除未驗證、空白、格式錯誤和重複信箱。預覽有效 10 分鐘，確認後透過 SMTP 逐封寄送，遷移 0024 的紀錄表僅保存寄件管理員、時間、識別碼和數量。寄送採同步處理，若連線中斷，先查核 SMTP 紀錄再決定是否補寄。
