# ALCPT 線上英語文能力測驗系統

本網站供空軍學員準備 ALCPT（American Language Course Placement Test）。受測者可自行練習聽力與閱讀、參加排定的模擬鑑測並檢討答案。教學與管理人員可分工出題、審題、組卷、排考及匯出成績。網站另提供班級、聊天、公告與問題回報。

本文件對應 [`116-1` 分支](https://github.com/i-MaxYuan/ALCPT/tree/116-1)。**已有站台網址的使用者只需要瀏覽器、信箱與手機驗證器。** 要在自己的電腦架站或開發，請從「第一次安裝」開始。

| 想完成的工作 | 閱讀順序 |
| --- | --- |
| 使用學校提供的網站 | [登入與選單](#使用現有網站) → [練習與參加考試](#練習與參加考試) → [確認答案已儲存](#儲存與續答) → [查分與考後複習](#查分與考後複習) |
| 第一次在本機架站 | [安裝](#第一次安裝) → [啟動](#每天啟動) → [註冊與驗證](#註冊與驗證) → [完成 10 題閱讀練習](#完成閱讀練習) |
| 維護題庫或舉辦鑑測 | [角色與權限](#角色與操作流程) → [新站第一次排考](#新站第一次排考) → [出題與審核](#出題與審核) → [組卷與排考](#組卷與排考) → [檢閱與匯出成績](#檢閱與匯出成績) |
| 管理校務與聯絡 | [帳號與單位](#帳號與單位) · [班級與好友](#班級與好友) · [公告與寄信](#公告與寄信) · [問題回報](#問題回報) |
| 維護程式與部署 | [系統架構](#系統架構) · [從網址找程式](#從網址找程式) · [更新與測試](#更新與測試) · [MySQL](#切換到本機-mysql) · [疑難排解](#疑難排解) |
| 接管正式站 | [升級與部署](#正式站維護) · [逾時結算](#逾時結算與排程) · [聽力音檔](#檢查聽力音檔) · [交接清單](#交接清單) · [歷屆文件](#歷屆文件) |

**流程圖**　[登入與驗證](#使用現有網站) · [安裝與驗收](#第一次安裝) · [練習與交卷](#練習與參加考試) · [出題到查分](#題目怎麼變成一場考試) · [回報與結案](#問題回報) · [系統架構](#系統架構) · [答案卷與題目版本](#答案卷與題目版本) · [逾時結算](#逾時結算與排程)

若編輯器只顯示 `flowchart TD` 等文字，請用 GitHub 的 README 預覽或支援 Mermaid 的 Markdown 閱讀器開啟。

## 使用現有網站

1. 開啟學校提供的網址。首頁列出你能閱讀的公告。可用 `/zh/` 切到繁體中文、`/en-us/` 切到英文，`/about` 提供系統介紹。下方以 `/` 開頭的路徑都接在站台網域後，`127.0.0.1` 連結只供本機教學使用。
2. **已有帳號**請輸入帳號、密碼及圖形驗證碼。**收到啟用連結**請先開啟連結設定密碼，再登入。**自行註冊**請選實際身分，學生還要選中隊、系別、年級並填年班，例如 `116`。
3. 首次使用時，依畫面設定多因子驗證（MFA）。用手機驗證器掃描 QR Code，輸入 6 位數動態碼並保存一次性備用碼。在「信箱設定」寄出驗證信，到登記的信箱收信，用登入同一帳號的瀏覽器開啟信中連結。
4. 回到首頁，依[角色選單](#角色與操作流程)進入功能。要參加排定的考試，選「受測者 → 參加考試」。要自己選題，選「聽力練習」或「閱讀練習」。

```mermaid
flowchart TD
    Existing["已有帳號與密碼"] --> Login["帳號、密碼與圖形驗證碼"]
    Invite["用啟用連結設定密碼"] --> Login
    Login --> State{"MFA 狀態"}
    State -->|尚未綁定| Setup["綁定驗證器並保存備用碼"]
    New["自行註冊"] --> Setup
    State -->|需驗證| Code["輸入動態碼或備用碼"]
    Code --> Email{"信箱已驗證？"}
    State -->|裝置仍受信任| Email
    Setup --> Email
    Email -->|否| Verify["收信並開啟驗證連結"]
    Verify --> Menu["依角色使用網站"]
    Email -->|是| Menu
```

| 帳號功能 | 入口 | 操作與結果 |
| --- | --- | --- |
| 註冊與登入 | `/accounts/register/`、`/accounts/login/` | 先註冊或使用已啟用的帳號。若在其他瀏覽器登入同一帳號，原本的分頁可能需要重新登入 |
| 個人資料 | `/accounts/profile`、`/accounts/edit` | 檢視或修改個資、上傳並裁切頭像與封面。學生可核對學號、年班及所屬單位 |
| 帳號安全 | `/accounts/security` | 管理信任裝置、重新產生備用碼。換發後舊備用碼失效 |
| 信箱設定 | `/email_setting` | 驗證目前地址或輸入新地址。本人換信箱時，開啟驗證連結後才套用新地址 |
| 密碼管理 | `/accounts/password/change`、`/accounts/password/forget` | 登入後用原密碼及 MFA 修改密碼。忘記密碼時，輸入帳號與登記信箱取得重設連結 |

信箱驗證連結有效 **48 小時**，啟用與重設密碼連結有效 **24 小時**。同類連結請使用最新的一封，每個連結只能使用一次。請勿分享 QR Code、備用碼或信件連結。

## 第一次安裝

以下在本機建立空白站台，使用 SQLite 儲存資料、`aiosmtpd` 接收測試信。最後用 10 題示範題驗收。只需準備手機驗證器，不需要正式帳密、MySQL 伺服器或歷屆資料。

```mermaid
flowchart TD
    Tools["安裝工具並取得程式碼"] --> Repo["建立虛擬環境並安裝套件"]
    Repo --> Config["建立並核對本機 .env"]
    Config --> Init["建表、編譯翻譯與系統檢查"]
    Init --> Site["終端機 A 啟動 Django"]
    Init --> Mail["終端機 B 啟動測試信箱"]
    Site --> Account["註冊訪客並完成驗證"]
    Mail --> Account
    Account --> Demo["練習 10 題並核對成績"]
```

> **接手舊電腦時先確認資料庫。** 請先核對 `.env` 和終端機裡的 `DB_HOST`、`DB_NAME`、`SITE_URL`。如果指向正式站，另開一份乾淨的專案練習。不要在正式站執行下方的建帳號、加題或測試指令。

### 1. 準備工具

本機教學使用 Python 3.12 至 3.14。依作業系統選一組指令。即使使用 SQLite，[套件清單](alcpt-pip-requirement.txt) 仍包含 `mysqlclient`，編譯時會用到 MySQL 開發工具。前端的 CSS 和 JavaScript 已隨專案提供，啟動網站不需 Node.js。若要跑[前端測試](#執行自動測試)，再安裝支援 `node --test` 的 Node.js。

**macOS**　開啟「終端機」。若沒有 `brew`，先照 [Homebrew 安裝說明](https://brew.sh/index_zh-tw) 安裝。若系統提示安裝命令列開發工具，請先完成安裝。

```bash
brew install python@3.14 mysql-client pkg-config gettext git
export PATH="$(brew --prefix gettext)/bin:$(brew --prefix mysql-client)/bin:$PATH"
export PKG_CONFIG_PATH="$(brew --prefix mysql-client)/lib/pkgconfig:$PKG_CONFIG_PATH"
python3.14 --version
pkg-config --modversion mysqlclient
```

**Windows**　在系統管理員 PowerShell 執行下方指令。依提示重新開機，開啟 Ubuntu 並建立 Linux 帳號。從下一段起，所有指令都在 Ubuntu 終端機執行。已裝 WSL 的人直接開 Ubuntu。

```powershell
wsl --install -d Ubuntu-24.04
```

**Ubuntu 24.04、WSL 或 Ubuntu 虛擬機**　開啟終端機，執行以下指令。輸入 `sudo` 密碼時畫面不會顯示字元。

```bash
sudo apt update
sudo apt install -y git python3 python3-venv python3-dev python3-pip build-essential pkg-config libmysqlclient-dev gettext
python3 --version
pkg-config --modversion mysqlclient
```

### 2. 取得程式碼與安裝套件

以下把專案放在家目錄的 `ALCPT116`。已有程式碼就進入含有 `manage.py` 的資料夾，略過下載。使用 ZIP 時，從 [116-1 分支](https://github.com/i-MaxYuan/ALCPT/tree/116-1) 選 **Code → Download ZIP**。後續範例中的 `~/ALCPT116` 都要換成實際解壓或存放位置，例如 `~/Desktop/ALCPT116`。

```bash
cd ~
git clone --branch 116-1 https://github.com/i-MaxYuan/ALCPT.git ALCPT116
cd ~/ALCPT116
ls manage.py alcpt-pip-requirement.txt .env.example
```

建立專案專用的 Python 環境 `.venv`，這一步只需做一次。

| 平台 | 在專案根目錄執行 |
| --- | --- |
| macOS | `python3.14 -m venv .venv` |
| Ubuntu／WSL | `python3 -m venv .venv` |

接著啟用環境並安裝套件。

```bash
source .venv/bin/activate
python --version
python -m pip install -r alcpt-pip-requirement.txt
python -m pip install aiosmtpd
python -m pip check
```

最後應看到 `No broken requirements found.`。`aiosmtpd` 是本教學額外用來接收測試信的工具，只裝在開發環境。日後每開一個終端機，都要先進入專案並啟用 `.venv`。

### 3. 建立本機設定

在專案根目錄貼上整段，包含最後一行 `PY`。它會產生隨機金鑰並建立 `.env`。如果檔案已存在，會停止並保留原檔。

```bash
python - <<'PY'
from pathlib import Path
from secrets import token_urlsafe

if not Path('manage.py').is_file():
    raise SystemExit('請先進入有 manage.py 的專案資料夾')
if Path('.env').exists():
    raise SystemExit('已有 .env，已保留原檔。請對照 README 核對本機設定。')
with open('.env', 'x', encoding='utf-8') as f:
    f.write(f"""DJANGO_SECRET_KEY={token_urlsafe(48)}
DJANGO_DEBUG=True
DJANGO_ALLOWED_HOSTS=127.0.0.1,localhost
DJANGO_SESSION_COOKIE_SECURE=False
DJANGO_CSRF_COOKIE_SECURE=False
DJANGO_SECURE_SSL_REDIRECT=False
DJANGO_SECURE_HSTS_SECONDS=0
SITE_URL=http://127.0.0.1:8000
DB_ENGINE=django.db.backends.sqlite3
DB_NAME=db.sqlite3
EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend
EMAIL_HOST=127.0.0.1
EMAIL_PORT=8025
EMAIL_USE_TLS=False
EMAIL_HOST_USER=
EMAIL_HOST_PASSWORD=
""")
PY
```

[`.env.example`](.env.example) 列出更多選項，其中有正式站的 HTTPS 設定。本機用 HTTP 時請以上方設定為準。[設定載入程式](Online_Exam/settings.py) 優先採用系統環境變數，同名欄位只讀第一次出現的值。直接修改原有那一行，註解另起一行，存檔後重啟網站。

**寫入資料前先檢查生效的設定。** 下列指令只讀取設定，不會列出密碼或金鑰。若顯示「請核對設定」，先檢查終端機有沒有繼承其他站台的環境變數。

```bash
python - <<'PY'
from Online_Exam import settings as s

db = s.DATABASES['default']
local = (
    s.DEBUG and db['ENGINE'] == 'django.db.backends.sqlite3' and db['NAME'] == 'db.sqlite3'
    and s.SITE_URL == 'http://127.0.0.1:8000'
    and s.EMAIL_BACKEND == 'django.core.mail.backends.smtp.EmailBackend'
    and (s.EMAIL_HOST, s.EMAIL_PORT) == ('127.0.0.1', 8025) and not s.EMAIL_USE_TLS
    and not s.GMAIL_API_ENABLED and not s.MEDIA_S3_ENABLED
)
if not local:
    raise SystemExit('請核對設定，暫停建立資料表')
print('已確認使用本機 SQLite、測試信箱與本機檔案')
PY
```

### 4. 建立資料表與編譯翻譯

```bash
python manage.py migrate
python manage.py createcachetable
python manage.py compilemessages -l zh --ignore=.venv
python manage.py check
python manage.py showmigrations alcpt axes
```

`migrate` 依照[遷移檔](alcpt/migrations/)建立資料表。`createcachetable` 另外建立 `alcpt_cache`，忘記密碼等功能會用到。`compilemessages` 編譯繁體中文介面，若提示已是最新版即可繼續。確認 `check` 顯示 `System check identified no issues`，且 `showmigrations` 的 `alcpt` 和 `axes` 均已打勾，包含 `[X] 0032_exam_attempt` 與 `[X] 0033_alter_student_grade`。這時資料庫還沒有帳號與題目。

## 每天啟動

**終端機 A 開網站。** 若專案在桌面，第一行改成 `cd ~/Desktop/ALCPT116`。使用 MySQL 的人先確認本機資料庫已啟動。

```bash
cd ~/ALCPT116
source .venv/bin/activate
python manage.py runserver
```

| 用瀏覽器開啟 | 預期結果 |
| --- | --- |
| [健康檢查](http://127.0.0.1:8000/health) | 回傳 `{"status": "ok"}`，只確認 Django 有回應 |
| [首頁](http://127.0.0.1:8000/) | 顯示公告區，會讀取資料庫。新站沒有公告也正常 |
| [登入](http://127.0.0.1:8000/accounts/login/) | 顯示帳號、密碼與圖形驗證碼 |

**終端機 B 收測試信。** 首次註冊、驗證信箱或測試重設密碼時，另開一個視窗執行以下指令，保持視窗開啟。測試信會直接印在這個視窗，不會送到外部信箱。

```bash
cd ~/ALCPT116
source .venv/bin/activate
python -m aiosmtpd -n -l 127.0.0.1:8025
```

用完在各視窗按 `Ctrl+C` 停止。要執行其他 `manage.py` 指令，可暫停 A 或另開已啟用 `.venv` 的終端機。

## 註冊與驗證

1. 在[註冊頁](http://127.0.0.1:8000/accounts/register/)選 **訪客**，用 `reader01` 和 `reader01@example.test` 等測試資料註冊，自行設定密碼。新資料庫還沒有中隊和系別，選學生會缺少必填選項。
2. 用支援 TOTP 的驗證器掃描 QR Code，輸入 6 位數動態驗證碼，完成多因子驗證（MFA）。保存一次性備用碼後按「已妥善保存，進入首頁」。
3. 本分支會將尚未驗證的帳號帶到[信箱設定](http://127.0.0.1:8000/email_setting)。確認地址後按「寄送驗證信到目前信箱」。
4. 在**終端機 B** 找到最新一封信，把含 `email_verification_done/` 的完整純文字網址貼到**剛才登入的同一個瀏覽器**。全程使用 `127.0.0.1`，避免切換到 `localhost` 後遺失登入狀態。
5. 驗證後會進入個人資料頁。確認能開啟[閱讀練習](http://127.0.0.1:8000/testee/practice/reading)，再建立下方的示範題。

若勾選「信任這部私人裝置 30 天」，同一帳號在同一瀏覽器保留 Cookie 時，30 天內再次登入只需通過密碼及圖形驗證。清除 Cookie、更改密碼或移除信任後，登入時需再次完成 MFA。共用電腦請勿勾選。每個動態碼只能成功使用一次。

## 完成閱讀練習

在專案根目錄、已啟用 `.venv` 的終端機執行一次。下方只會在上述本機 SQLite 設定建立 10 題已審核的文法題，重跑會略過相同題目。

```bash
python manage.py shell <<'PY'
from django.conf import settings
from django.db import transaction
from alcpt.models import Question, Choice

db = settings.DATABASES['default']
if not (settings.DEBUG and db['ENGINE'] == 'django.db.backends.sqlite3' and db['NAME'] == 'db.sqlite3'):
    raise SystemExit('只適用於本機的 db.sqlite3')
examples = [
    ('Amy', 'is'), ('They', 'are'), ('Tom', 'is'), ('We', 'are'), ('She', 'is'),
    ('You', 'are'), ('He', 'is'), ('My friends', 'are'), ('Iris', 'is'), ('The students', 'are'),
]
with transaction.atomic():
    for subject, correct in examples:
        question, created = Question.objects.get_or_create(
            q_content=f'[DEMO] {subject} ___ ready.', q_type=3, difficulty=1, state=1)
        if created:
            for word in ['is', 'are', 'am', 'be']:
                Choice.objects.create(question=question, c_content=word, is_answer=(word == correct))
print('示範題已備妥')
PY
```

1. 重新整理[閱讀練習](http://127.0.0.1:8000/testee/practice/reading)，讓頁面重新讀取可用題數。在「自訂測驗」只勾 **文法**，選 **簡單、10 題**，時間留白，按「建立測驗」。若選不到 10 題，先查[實際可用題數](#為什麼題庫有題目卻抽不到-10-題)。
2. 在[練習清單](http://127.0.0.1:8000/testee/exam/list/4)按「開始」。單數人名及 He、She 選 `is`，They、We、You 和複數主詞選 `are`。
3. 第一題選答後，等畫面顯示 **已儲存**。按「暫時離開 → 返回清單」，再按「繼續」，確認第一題保留原選項。完成其餘各題，最後按「交卷」並確認。
4. 到[閱讀成績](http://127.0.0.1:8000/testee/4)確認多了一筆紀錄。全答對應為 **100 分**，重整後仍應看得到。點該筆成績可逐題檢討。

這代表註冊、驗證、選題、作答、計分和成績查詢都跑過一次了。示範題只供本機練習，聽力與正式模擬鑑測另需題庫與音檔。

## 角色與操作流程

**身分決定自行註冊時的初始角色。** 訪客和學生取得受測者權限，老師取得成績檢閱者權限。之後由系統管理員在「使用者管理」調整角色。一人可兼任多個角色，例如老師要排考，還須勾選「考試管理員」。

| 角色 | 權限值 | 主要工作 | 操作說明 |
| --- | ---: | --- | --- |
| 受測者 `Testee` | 1 | 練習、參加鑑測、查個人成績與檢討答案 | [作答](#練習與參加考試) · [複習與成就](#查分與考後複習) |
| 成績檢閱者 `Viewer` | 2 | 查看排定的鑑測、單場統計及名單，下載報表 | [成績報表](#檢閱與匯出成績) |
| 題目操作員 `TBOperator` | 4 | 新增聽力、閱讀題，匯入題目並送審 | [建立題目](#出題與審核) |
| 題庫管理員 `TBManager` | 8 | 審核、退回題目，處理試題疑義 | [審題](#出題與審核) · [試題回報](#問題回報) |
| 考試管理員 `TestManager` | 16 | 建立試卷、管理受測群組及考試時段 | [組卷與排考](#組卷與排考) |
| 系統管理員 `SystemManager` | 32 | 維護帳號、單位、班級、公告、寄信、回報分類、單字與成就 | [管理功能](#帳號與單位) · [學習資源](#查分與考後複習) |

**本機需要管理員時**，在開發資料庫執行 `python manage.py createsuperuser`，依提示輸入新的 `reg_id` 和密碼。從一般登入頁完成 MFA，再到信箱設定輸入另一個測試地址（如 `admin01@example.test`），從終端機 B 取得驗證連結。

角色以 [`UserType`](alcpt/definitions.py) 的權限值相加存入 `User.privilege`，網站依 [`ROLE_TASKS`](alcpt/jinja2.py) 顯示選單。只勾「系統管理員」的權限值是 32，專案的 [`create_superuser`](alcpt/models.py) 會給六種角色（合計 63）。保留一般受測者帳號，方便核對不同角色看見的功能。

### 新站第一次排考

若只要練習，完成[閱讀範例](#完成閱讀練習)即可。要讓一批學員參加同一場鑑測，請先在測試站依序完成下表。示範題只有文法，還缺聽力、片語和閱讀理解等題型。

| 步驟 | 使用哪個系統 | 完成時要看到的結果 |
| --- | --- | --- |
| 1. 建立人員 | [帳號與單位](#帳號與單位) | 學生可選中隊與系別。工作人員有對應角色，受測帳號已完成驗證，可以登入 |
| 2. 準備題庫 | [出題與審核](#出題與審核) | 五種題型都達到[組卷配額](#組卷與排考)，正解已核對，聽力音檔能播放 |
| 3. 準備試卷與名單 | [組卷與排考](#組卷與排考) | 一份有效的 100 題試卷、一個含受測者的群組。加入班級後仍要另外加入受測群組 |
| 4. 排定場次 | [安排考試](#組卷與排考)及[通知中心](#公告與寄信) | 受測者收到通知，能在「參加考試」看到正確的場次和時間 |
| 5. 驗收成績 | [作答](#練習與參加考試)與[報表](#檢閱與匯出成績) | 確認自動儲存、續答與交卷。截止後核對個人答案卷、場次人數及匯出分數 |

若要讓學員在考後提出試題疑義，請先設定[回報分類與負責角色](#問題回報)。需要班級公告、聊天室或好友聯絡時，另依[班級與好友](#班級與好友)建班。

### 練習與參加考試

| 要做什麼 | 選單與路徑 | 出題與時間規則 |
| --- | --- | --- |
| 練聽力 | 聽力練習 `/testee/practice/listening` | 從問答、簡短會話抽題。開始前確認裝置能播放音檔 |
| 練閱讀 | 閱讀練習 `/testee/practice/reading` | 從文法、片語、閱讀理解抽題 |
| 回到自己的練習 | 繼續練習 `/testee/exam/list/3` | 清單合併本人建立的聽力與閱讀練習，依名稱和類型找出要繼續的那一份 |
| 參加模擬鑑測 | 參加考試 `/testee/exam/list/1` | 只顯示自己在名單上的場次。全場共用起訖時間，遲到不會延後截止 |

**建立個人練習**時，先選科目與模式。依「可選題數」選 10、20、30、50 或 100 題。時間留白不限時，填入 1 至 999 分鐘則從清單按「開始」時計時。按「建立測驗」只會建立練習，還可以稍後再開始。

| 模式 | 系統如何選題 | 題數不能選時 |
| --- | --- | --- |
| 自訂測驗 | 勾選一或多個題型，再選一種難度。題數平均分配，餘數給編號最大的題型。例如閱讀 10 題全選，需同一難度的文法 3 題、片語 3 題、閱讀理解 4 題 | 先選題型，再看可用難度。任一題型不足就無法出這份卷，可減少題型或換難度 |
| 隨機題目測驗 | 從該科全部可用題目中抽取，跨難度、題型不設配額，同一份不重複 | 該科至少要有 10 題。只有 10 題文法也能建立隨機閱讀練習 |

```mermaid
flowchart TD
    Practice["聽力或閱讀練習"] --> Mode["選模式、題數與時限"]
    Mode --> Enough{"可用題目足夠？"}
    Enough -->|是| List["在練習清單按開始"]
    Enough -->|否| Adjust["調整題型、難度或題數"]
    Adjust --> Mode
    Scheduled["名單內的模擬鑑測"] --> Open["在考試時段按開始"]
    List --> Answer["選答並確認已儲存"]
    Open --> Answer
    Answer -->|暫時離開| Resume["返回清單，倒數繼續"]
    Resume -->|截止前按繼續| Answer
    Answer -->|完成作答| Check["檢查未答題並確認交卷"]
    Answer -->|時間到| Settle["由作答頁、清單或排程結算"]
    Check --> Score["計分並更新個人成績與成就"]
    Settle --> Score
    Score -->|個人練習| Review["開啟答案卷檢討"]
    Score -->|模擬鑑測| Wait["等全場考試結束"]
    Wait --> Review
```

#### 儲存與續答

**選答案就會自動儲存。** 同一場測驗只開一個分頁。想改答案時，直接重選並等畫面顯示「已儲存」。請依畫面狀態決定下一步。

| 畫面訊息 | 代表什麼 | 接下來怎麼做 |
| --- | --- | --- |
| 儲存中… | 正在送出這次選擇 | 先保持連線，避免關閉分頁 |
| 已儲存 | 伺服器已確認選項 | 可換題、暫時離開或準備交卷 |
| 未確認儲存，請重選或換題重試 | 連線失敗或等候回應逾時，這次修改可能尚未寫入 | 恢復連線後重選或換題重試，回該題核對選項。不要只憑畫面上的勾選判斷 |
| 答案已在其他頁變更，請重新整理 | 伺服器已有不同答案，這次變更被拒絕 | 關閉其他作答分頁，重新整理後核對，必要時在截止前重選 |

1. **換題與標記**　按「下一題」、回上一題或點題號。手機上可先展開題號側欄。想先跳過時，留空按「稍後作答」。標記暫存於目前分頁，關閉分頁後可能消失。交卷前用題號欄檢查漏答。
2. **離開與續答**　按「暫時離開」後，選「繼續作答」留在原頁，或選「返回清單」暫時離開。若已選答案，系統會等候儲存結果。儲存失敗或有衝突時會留在作答頁，請依提示處理。**限時測驗離開後仍會倒數。** 截止前從「繼續練習」或「參加考試」按「繼續」，再從題號欄選要接續的題目。
3. **交卷**　在最後一題或「暫時離開」對話框按「交卷」。若有空白題，系統會提醒，選「繼續作答」可回去補答。確認交卷後無法修改。若網路中斷，恢復連線後先查該科成績，再回清單確認狀態。
4. **時間到**　以伺服器時間為準。作答頁會嘗試自動交卷，逾時只計入截止前伺服器已收到並儲存的答案。關閉頁面後若還沒看到成績，回到練習或鑑測清單，重新整理後按「結算已儲存答案」。管理員另見[逾時結算與排程](#逾時結算與排程)。

| 練習清單狀態 | 可以做什麼 |
| --- | --- |
| 尚未開始 | 按「開始」進入第一題。限時練習從這時開始計時 |
| 作答中 | 按「繼續」回到作答頁。按「交卷」會先要求確認，取消後仍能續答。從清單確認交卷只計入已存答案，想檢查漏答請先按「繼續」 |
| 已逾時、尚未計分 | 按「結算已儲存答案」取得成績，無法再改答案 |
| 已完成 | 清單只顯示狀態，從「查看成績」進入檢討 |

### 查分與考後複習

到「查看成績」切換 **模擬鑑測** `/testee/1`、**閱讀** `/testee/4` 或 **聽力** `/testee/3`。清單顯示已交卷且有分數的紀錄，折線圖顯示最近 8 次，合格率採用該類別的全部有效紀錄。

- **計分**　答對題數乘以 100 再除以總題數，無條件捨去小數。未答題計入總題數，60 分以上合格。例如 30 題答對 20 題，成績為 66 分。
- **檢討**　點成績列查看自己的答案、正解及各科正確率。練習交卷後即可看，鑑測要等全場截止。若出現「此為舊版答案卷」，總分是交卷時的紀錄，逐題解析與圖表採用目前題庫，可能與原分數不同。詳見[答案卷與題目版本](#答案卷與題目版本)。
- **名次與百分等級（PR）**　鑑測依有成績的答案卷統計，分數較高的人數加 1 就是名次，同分並列。PR 為 `(低於自己的人數 × 100 + 同分人數 × 50) ÷ 有成績人數`，取整數部分，同分人數包含自己。例如 10 人中有 6 人較低、2 人同分、2 人較高，名次為第 3，PR 為 70。

| 功能與入口 | 受測者如何使用 | 資料如何更新 |
| --- | --- | --- |
| 收藏題目 `/testee/exam/favorite_question_list` | 在答案卷按愛心加入或取消，再依題型、難度或關鍵字查找 | 只變更自己的收藏 |
| 討論區 `/testee/forum` | 從答案卷的對話圖示留言，或在討論區回覆已有討論的題目 | 留言依題目集中顯示。要請管理員修題，改用[問題回報](#問題回報) |
| 共用單字庫 `/testee/word_library` | 查閱英文單字和中文翻譯 | 系統管理員從「管理共用單字庫」新增、編輯或刪除，所有受測者共用 |
| 我的成就 `/testee/achievement_list` | 查看可領取、進行中與已解鎖的成就，領取符合等級的項目 | 系統管理員從 `/user/achievement` 設定類別、等級、目標次數及經驗值。交卷後依成就條件累計完成次數或 30 分以下次數，達標後取得經驗值 |
| 排行榜 `/testee/leaderboard` | 查看最近建立的模擬鑑測及使用者等級排行 | 各顯示至多 10 名。要找特定場次的個人成績，請回「查看成績」 |

### 題目怎麼變成一場考試

**有效的 100 題試卷**決定考什麼，**受測群組**決定誰能考。考試管理員把兩者配對並設定時間後，系統才會產生個人答案卷。

```mermaid
flowchart TD
    Draft["題目操作員出題並送審"] --> Review{"題庫管理員審核"}
    Review -->|通過| Pool["可用題庫"]
    Review -->|退回| Fix["依退回原因修正"]
    Fix --> Draft
    Pool --> Practice["個人練習抽題"]
    Pool --> Paper["考試管理員組卷並啟用"]
    Users["受測者帳號"] --> Group["考試管理員建立受測群組"]
    Paper --> Schedule["選試卷、群組與考試時段"]
    Group --> Schedule
    Schedule --> Sheets["建立答案卷並送出通知"]
    Sheets --> Exam["受測者在時段內作答與交卷"]
    Exam --> Scores["計分並更新場次統計"]
    Scores --> Viewer["成績檢閱者查詢與匯出"]
    Scores --> Student["受測者查分，截止後檢討"]
```

#### 出題與審核

1. **題目操作員**進入「新增聽力題」`/operator/listening/question_create` 或「新增閱讀題」`/operator/reading/question_create`。聽力上傳可播放的 MP3，閱讀填題幹。空音檔會在建立草稿前被拒絕，請換用原始錄音再上傳。選題型、難度，填四個選項，送出後在下一頁指定唯一正解。
2. 在「我的題目與送審」`/operator` 檢查草稿並逐題送審。草稿狀態為 `6`，送審後為 `3`。只有建立者可送出自己的草稿或退回題。
3. **題庫管理員**在「審核待審題目」`/question/review` 核對題幹、選項、正解與難度。聽力題請實際播放音檔。通過後狀態為 `1`，可在「查看題庫」`/question` 查到。退回時填原因，狀態改為 `2`，操作員修正後再送。

**批次匯入閱讀題**請到 `/operator/question_multiCreate`，上傳 `.xls` 或 `.xlsx`。[匯入程式](alcpt/question.py)讀取第一張工作表，**第一列是標題**，從第二列開始填資料。下表是可照填的範例。

| 題幹 | 選項 1 | 選項 2 | 選項 3 | 選項 4 | 正解序號 | 題型 | 難度 |
| --- | --- | --- | --- | --- | ---: | ---: | ---: |
| The pilots ___ ready. | is | are | am | be | 2 | 3 | 1 |

正解序號填 1 至 4。題型填 3 文法、4 片語或 5 段落理解。難度填 1 簡單、2 中等或 3 困難。任一列不合規時整批不寫入，請依提示修正後重新上傳。成功後仍要到「我的題目與送審」送審。

#### 組卷與排考

考試管理員先在「管理試卷」`/exam/testpaper/list` 新增試卷並命名，按題型手動選題或自動補題。自動選題可指定難度。各題型需符合 [`QuestionTypeCounts`](alcpt/definitions.py) 的配額。

| 科目 | 題型與編號 | 配額 |
| --- | --- | ---: |
| 聽力 | 1 問答 | 40 |
| 聽力 | 2 簡短會話 | 20 |
| 閱讀 | 3 文法 | 15 |
| 閱讀 | 4 片語 | 15 |
| 閱讀 | 5 段落理解（練習頁稱「閱讀理解」） | 10 |
| **合計** | **聽力 60 題、閱讀 40 題** | **100** |

1. **啟用試卷**　各題型數量正確、每題已通過且四個選項中只有一個正解，才能設為有效。要重新選題，先將未使用的試卷設為無效。已用於排考的試卷無法再修改。
2. **設定受測群組**　在 `/exam/testee_group` 新增群組，勾選具受測者權限的帳號並儲存。編輯只更新當頁變更，跨頁加入成員時請逐頁儲存。打開群組確認名單至少有一人。
3. **安排考試**　在 `/exam` 新增場次，輸入未重複的考試名稱，選擇有效試卷、群組、未來的開始時間和作答分鐘數。網站採臺北時間，系統會依當下成員建立名單、為每人打亂題序並發送站內通知。
4. **核對場次**　在考試清單查看場次，請一名受測者確認「參加考試」已列出該場。之後修改群組不會同步改動已排定的名單。如需換人，請在開考前編輯該場、重新指定群組並核對名單。已開始的場次不得修改或刪除。

> 每位受測者第一次按「開始」時，系統才保存當下的題幹、選項與正解。為了讓同場考生使用相同內容，請在排考前確認題目與[聽力音檔](#檢查聽力音檔)，排考後至整場結束前避免更換題目內容、正解或錄音。

#### 檢閱與匯出成績

成績檢閱者進入「查詢與匯出成績」`/viewer`。此處只列排定的鑑測，個人練習由受測者自行查閱。場次統計將 90 分以上列為 A、80–89 分為 B、70–79 分為 C、60–69 分為 D、未滿 60 分為 F。未交卷者另計。

| 要取得的資料 | 如何操作 | 匯出範圍 |
| --- | --- | --- |
| 多場考試摘要 | 依考試名稱或開考日期篩選，可按平均分數、開考時間或人數排序，再選 Excel 或 PDF | 所有符合條件的場次，包含其他分頁 |
| 單場名冊與成績 | 進入該場明細，核對分數分布、合格人數及未交卷人數，再選 Excel 或 PDF | 僅該場受測者。已交卷的 0 分與未交卷分開顯示 |
| 學生個人紀錄 | 在單場明細點學生列右側的箭頭，核對學籍及本場成績 | 個人檢視頁，下載整場資料請回上一層 |

### 帳號與單位

| 系統管理員的工作 | 入口 | 操作與核對方式 |
| --- | --- | --- |
| 維護學籍單位 | `/user/unit_list/` | 建立中隊與系別，查看各單位成員。學生自行註冊時會使用這些選項 |
| 建立單一帳號 | `/user/create` | 填帳號、身分、角色，學生另填學號。建立後將專屬啟用連結個別交給本人，讓本人設定密碼、登入並完成驗證 |
| 查詢與調整權限 | `/user/list` | 查找帳號、檢視個資或修改角色。管理員改動信箱後，使用者須重新驗證 |
| 檢查上線狀態 | `/reg_online_list` | 查看帳號、姓名與連線狀態。系統依登入工作階段是否有效判定，不能據此判斷是否已開始考試 |

**批次建帳**請到 `/user/multiCreate`。[帳號匯入](alcpt/system.py)讀取 `.xls` 或 `.xlsx` 的第一張工作表，最多 500 列、5 MB。**第一列直接填資料，不加標題**。以下欄位名稱只用來說明順序。

| A 帳號 | B 姓名 | C 身分 | D 學號 |
| --- | --- | ---: | --- |
| student01 | 測試學員 | 2 | S0001 |

身分填 1 訪客、2 學生或 3 老師。學生必填不重複的學號，含前導零的欄位請設為文字。上傳時勾選的角色會套用到整批帳號，權限不同請分批。核對預覽後確認匯入，分別交付啟用連結。

### 班級與好友

| 要做什麼 | 在哪裡操作 | 誰可以參與 |
| --- | --- | --- |
| 建立班級、公告與名冊 | `/community/classes/` → 建立班級 → 管理班級 | 系統管理員建班並指定管理者。兩者皆可編輯簡介與公告、維護成員、封存班級 |
| 加入班級與班級聊天室 | 在班級頁輸入 **6 碼班級代碼**，加入後選該班聊天室 | 代碼只交給要邀請的人。聊天室開放給未封存班級的管理者及成員 |
| 加好友與私訊 | `/community/` → 新增好友，依姓名或完整帳號找同班成員，也可輸入 **8 碼好友代碼** | 對方接受邀請後，雙方可在好友清單開啟私訊。未接受前可撤回或婉拒 |
| 建立私人群聊 | 在好友頁填群組名稱，勾選至少兩名好友後開始聊天 | 群組成員可聊天或退出。最後一人離開後群組封存，保留訊息 |
| 調整提醒與導覽 | 好友頁的偏好設定，或 `/community/?guide=1` 重看引導 | 每人可自行設定好友通知與新手引導 |

班級管理者可在「管理班級」貼上既有帳號，每行一個、最多 500 行。先預覽，修正不存在或重複的帳號再確認。**班級處理日常聯絡，受測群組決定排考名單。** 學員已加入班級卻看不到考試時，請考試管理員核對[該場受測名單](#組卷與排考)。

### 公告與寄信

| 功能 | 入口 | 何時使用 |
| --- | --- | --- |
| 首頁公佈欄 | `/` | 閱讀已上架且自己有權查看的公告。未登入可看到公開公告，置頂項目優先顯示 |
| 個人通知中心 | `/proclamation/notification_center` | 查看排考、回報回覆和好友通知，可將自己的通知標為已讀或刪除 |
| 公告管理 | `/proclamation/manage` | 系統管理員填標題與內文，選公開、限登入或指定帳號，可存草稿、置頂、上架及下架 |
| 統一寄送 Email | `/mail/compose/` | 系統管理員要單獨寄信時，選指定帳號或全部使用者，填主旨與內容，預覽後確認，查看寄送結果 |

**上架公告不會自動寄信。** 需要另寄時，在已上架的公告預覽收件人數後再確認。指定帳號的公告只從該名單取信箱，公開或限登入公告則從全站帳號取信箱。寄信會排除未驗證、無效或重複的地址。本機教學的郵件會顯示在終端機 B。

### 問題回報

新站先由系統管理員在「回報分類」`/user/report_category/list` 建立分類並指派負責角色。例如網站操作交給系統管理員、考試時段交給考試管理員、題目疑義交給題庫管理員。

```mermaid
flowchart TD
    General["填寫一般問題回報表單"] --> Report["選分類、填說明並送出"]
    Question["從答案卷回報試題疑義"] --> Report
    Report --> Inbox["依分類分派給負責人"]
    Inbox --> Reply["負責人查核並回覆提報人"]
    Reply --> Resolved{"已解決？"}
    Resolved -->|否| More["提報人補充說明"]
    More --> Inbox
    Resolved -->|是| Done["負責人結案，保留回覆紀錄"]
```

- **提報人**到 `/report` 填寫一般問題，附上發生時間、所在頁面與重現步驟。若是特定試題，請從答案卷回報以附上題目。到 `/report/list` 查進度、看回覆，結案前可再補充。
- **負責人**從所屬角色選單進「處理問題回報」。案件由待處理（1）經回覆進入處理中（2），確認解決後才能結案（3）。
- **題庫管理員**另至 `/question` 篩選被回報的題目。題目被回報後為狀態 `4`，暫停參與新抽題。儲存修正會新增一題可使用的版本，原題標為已處理（`5`），供舊答案卷查閱。案件結案本身不會修改題庫或重算舊成績。

## 系統架構

專案以一個 Django 5.2 網站提供上述功能。`Online_Exam` 管理設定與網址，`alcpt` 處理帳號、測驗與社群資料，Jinja2 產生頁面。開發時啟動網站與測試信箱即可，備份排程及外部服務依部署需求設定。

```mermaid
flowchart TD
    Browser["瀏覽器"] <-->|頁面、資料與報表| Web["Django 路由與權限檢查"]
    Browser -->|CSS、JavaScript、圖片| Static["靜態檔案服務"]
    Web <--> Logic["alcpt 功能模組"]
    Jobs["Gunicorn 背景工作或排程"] -->|結算逾時答案卷| Logic
    Logic <--> Files["本機 media 或 S3 相容儲存"]
    Logic --> Mail["SMTP 或 Gmail API"]
    Logic <--> Data[("SQLite、MySQL 或 TiDB")]
    Data -->|另設排程| Backup["資料庫備份檔"]
```

| 元件 | 負責內容 | 主要設定或程式 |
| --- | --- | --- |
| 路由與存取控制 | 解析中英文網址，檢查登入、MFA、信箱與功能權限，管理工作階段 | [urls.py](Online_Exam/urls.py)、[middleware.py](alcpt/middleware.py)、[decorators.py](alcpt/decorators.py) |
| 資料庫與快取 | 保存帳號、題庫、試卷、答題紀錄、公告和訊息。`alcpt_cache` 存放限流等暫時資料 | [models.py](alcpt/models.py)、[遷移檔](alcpt/migrations/)、[settings.py](Online_Exam/settings.py) |
| 練習與排考 | 共用題庫與試卷。個人練習依題量選題，模擬鑑測綁定有效試卷、名單及起訖時間 | [practicemanager.py](alcpt/managerfuncs/practicemanager.py)、[exam.py](alcpt/exam.py)、[group.py](alcpt/group.py) |
| 作答、結算與成績 | 首次開始時保存題目版本，逐題儲存答案。交卷或逾時後計分、更新統計與成就 | [testee.py](alcpt/testee.py)、[attempts.py](alcpt/attempts.py)、[settlement.py](alcpt/settlement.py)、[testmanager.py](alcpt/managerfuncs/testmanager.py) |
| 頁面與圖表 | Jinja2 組合版面與選單，JavaScript 處理作答、倒數及聊天更新，Plotly 繪製統計圖 | [templates](templates/)、[static](static/)、[jinja2.py](alcpt/jinja2.py) |
| 上傳檔與郵件 | 頭像、封面、成就圖與聽力音檔由檔案儲存服務提供。驗證、重設密碼與站務郵件由寄信服務處理 | [settings.py](Online_Exam/settings.py)、[email.py](alcpt/email.py)、[proclamation.py](alcpt/proclamation.py) |
| 登入限制與異動歷程 | 啟用 Axes 後限制同一帳號與來源 IP 的失敗登入。啟用歷史紀錄後追蹤帳號部分欄位、題目、選項及答案卷，批次更新或直接 SQL 可能不留歷程 | [部署開關與限制](docs/116-1-rollout.md) |
| 維運與錯誤監控 | 排程備份資料庫、清理過期信任裝置。設定 `SENTRY_DSN` 後才啟用例外回報 | [cron.py](alcpt/cron.py)、[monitoring.py](Online_Exam/monitoring.py)、[正式站維護](#正式站維護) |

### 答案卷與題目版本

一場測驗（`Exam`）使用一份試卷（`TestPaper`）。每位受測者有自己的答案卷（`AnswerSheet`），每題對應一筆 `Answer`。模擬鑑測在排考時建立答案卷，個人練習在第一次開始時才建立。兩者都在**每位受測者首次開始作答**時保存題目版本。

```mermaid
flowchart TD
    Practice["個人練習首次開始"] --> Sheet["建立個人答案卷與題序"]
    Schedule["排定鑑測並確定名單"] --> Sheet
    Sheet --> First["首次進入作答"]
    First --> Capture["保存題目版本 ExamAttempt"]
    Capture --> Save["逐題更新 Answer.selected"]
    Resume["續答"] --> Save
    Save --> Grade["交卷或逾時結算"]
    Grade --> Result["保存總分，更新統計與成就"]
    Result --> Review{"檢討時有保存版本？"}
    Review -->|有| Frozen["依作答時的內容顯示"]
    Review -->|舊卷沒有| Legacy["保留原分數，提示改用目前題庫解析"]
```

| 要查的資料 | 保存方式與限制 |
| --- | --- |
| 當時看見哪一題 | [`ExamAttempt`](alcpt/migrations/0032_exam_attempt.py) 與答案卷一對一。`questions` 以 `Answer` 的編號為鍵，保存題號、題型、題幹、音檔相對路徑、選項編號與文字、順序及正解。續答沿用原版本 |
| 選了哪個答案 | `Answer.selected` 保存選項位置，第一個選項為 `1`，未答為 `-1`。選項依 `Choice.id` 排序後保存。自動儲存會帶上次已知的選項 `expected`，若與伺服器衝突且新值也不同，伺服器會回傳 HTTP 409 |
| 如何計分 | [`calculate_score`](alcpt/managerfuncs/testmanager.py) 依保存版本比對，寫入分數、交卷時間與完成狀態。已結算的答案卷再次送出時保留原分數。個人成績、場次統計與成就由 [`grade_locked`](alcpt/testee.py) 更新 |
| 舊卷如何處理 | 升級前已開始的答案卷不會補建版本。沒有版本的答案卷沿用目前題庫。已交卷的原分數不會重算。要保留舊題的可讀性，請另建修正版，避免刪掉舊選項或覆蓋原音檔 |

**音檔需另行保存。** 題目版本只記錄路徑，沒有複製 MP3。搬站時請一併移轉媒體檔，保留原本的相對路徑。收藏與討論仍依題目編號連結，查當次選答請開啟該次成績的答案卷。

## 從網址找程式

接到問題先記下**網址、使用角色、操作步驟、預期結果和實際結果**。從 [`Online_Exam/urls.py`](Online_Exam/urls.py) 找到處理該網址的函式或類別，再查資料表與畫面。`/zh/` 和 `/en-us/` 是語系前綴，搜尋路由時先去掉。兩個語系的首頁都顯示公佈欄。`/` 優先使用本次瀏覽選定的語言，否則依瀏覽器的語言偏好顯示。「關於系統」在 `/zh/about` 和 `/en-us/about`。

| 要改哪裡 | 後端入口 | 畫面或相關檔案 |
| --- | --- | --- |
| 註冊、登入、個資、驗證 | [registration.py](alcpt/registration.py)、[middleware.py](alcpt/middleware.py)、[mfa.py](alcpt/mfa.py)、[email.py](alcpt/email.py) | [registration](templates/registration/)、[email](templates/email/) |
| 首頁、公告、統一寄信 | [views.py](alcpt/views.py)、[proclamation.py](alcpt/proclamation.py) | [proclamation](templates/proclamation/)、[compose.html](templates/email/compose.html) |
| 使用者、單位、問題回報 | [system.py](alcpt/system.py)、[registration.py](alcpt/registration.py) | [user](templates/user/)、[report](templates/report/) |
| 題庫、試卷、排考 | [question.py](alcpt/question.py)、[exam.py](alcpt/exam.py)、[group.py](alcpt/group.py) | [question](templates/question/)、[exam](templates/exam/)、[group](templates/group/) |
| 題量與練習模式 | [PracticeCreateView](alcpt/testee.py)、[practicemanager.py](alcpt/managerfuncs/practicemanager.py) | [select.html](templates/practice/select.html)、[select.js](static/javascript/practice/select.js) |
| 作答、自動儲存與倒數 | [AnsweringView](alcpt/testee.py)、[attempts.py](alcpt/attempts.py) | [answering.html](templates/testee/answering.html)、[answering.js](static/javascript/testee/answering.js)、[清單](templates/testee/exam_list.html) |
| 結算、計分與檢討 | [settlement.py](alcpt/settlement.py)、[testmanager.py](alcpt/managerfuncs/testmanager.py)、[viewer.py](alcpt/viewer.py) | [答案卷](templates/testee/answersheet_content.html)、[教師頁面](templates/viewer/) |
| 啟動、排程與檔案檢查 | [wsgi.py](Online_Exam/wsgi.py)、[gunicorn.conf.py](gunicorn.conf.py)、[cron.py](alcpt/cron.py) | [管理指令](alcpt/management/commands/)、[部署與回復](docs/116-1-rollout.md) |
| 排名、成績統計與匯出 | [score_stats.py](alcpt/score_stats.py)、[score_exports.py](alcpt/score_exports.py) | [個人成績](templates/testee/score_list.html)、[場次明細](templates/viewer/exam_score_detail.html) |
| 收藏、討論、單字與成就 | [testee.py](alcpt/testee.py)、[achievement.py](alcpt/achievement/achievement.py)、[system.py](alcpt/system.py) | [testee](templates/testee/)、[achievement](templates/achievement/) |
| 班級、好友、聊天 | [community.py](alcpt/community.py) | [community.html](templates/community.html)、[friend-chat.js](static/javascript/friend-chat.js) |
| 選單、版面、共用樣式 | [jinja2.py](alcpt/jinja2.py)、[decorators.py](alcpt/decorators.py) | [layout](templates/layout/)、[CSS](static/css/)、[JavaScript](static/javascript/) |

### 為什麼題庫有題目，卻抽不到 10 題？

先重新整理練習頁。兩種模式都要求題目**審核通過、剛好四個選項且只有一個正解**。閱讀題還要有題幹，聽力題要有音檔路徑。抽題時只查路徑欄位，音檔能否播放須[另外檢查](#檢查聽力音檔)。

在 `python manage.py shell` 執行以下唯讀查詢。這裡直接呼叫練習頁使用的 [`availability`](alcpt/managerfuncs/practicemanager.py)，可以看到依科目、難度與題型篩選後的數量。

```python
from alcpt.definitions import ExamType
from alcpt.managerfuncs.practicemanager import availability

reading = availability(ExamType.Reading)
print(reading)
print("簡單文法", reading["levels"]["1"].get("3", 0))
print("可供隨機聽力抽題", availability(ExamType.Listening)["total"])
```

只有 10 題示範題時，閱讀結果應為 `{'levels': {'1': {'3': 10}, '2': {}, '3': {}}, 'total': 10}`。`levels` 外層的 `1 / 2 / 3` 是簡單、中等、困難，內層是[題型編號](#組卷與排考)，缺少的題型代表 0 題。此時單選簡單文法可出 10 題，若再勾片語，就因沒有片語題而無法建立。

若頁面顯示可選但按下建立後失敗，核對題目是否剛被退回或修改。前端 [select.js](static/javascript/practice/select.js) 使用載入頁面時的數量。送出後由 [`create_practice`](alcpt/managerfuncs/practicemanager.py) 重新抽題，自訂模式經 [`random_select`](alcpt/managerfuncs/testmanager.py) 檢查各題型配額，隨機模式看整科的 `total`。

## 更新與測試

### 同步程式碼

舊版專案更新時可能移除先前由 Git 追蹤的帳密檔、資料庫備份和上傳照片。請先確認已在專案以外安全備份，再更新分支。

在專案根目錄啟用 `.venv`，先執行 `git status -sb`。`M` 表示檔案有修改，`??` 表示檔案還沒加入版本控制。先跟移交人確認尚未提交的內容，等工作目錄乾淨後再更新 `116-1`。

```bash
git switch 116-1
git pull --ff-only
python -m pip install -r alcpt-pip-requirement.txt
python manage.py migrate --plan
```

核對計畫和目標資料庫，再執行 `python manage.py migrate`、`python manage.py createcachetable`。用 `python manage.py showmigrations alcpt axes` 查看進度，`[X]` 代表已套用。更新後依[建立資料表與編譯翻譯](#4-建立資料表與編譯翻譯)檢查介面與設定。

> **本版需套用到 `0033_alter_student_grade`。** 已升級的站台若把目標指定為 `0031`，Django 會規劃回退 `0032`，刪除保存作答版本的資料表。升級時用不帶編號的 `migrate --plan` 檢查，看到非預期的回退就先停止。回退程式版本時也要保留新答案卷與題目版本。

| 遷移編號 | 對應功能 |
| --- | --- |
| `0019`–`0022` | MFA、信箱驗證、班級與好友、驗證嘗試紀錄 |
| `0023`–`0025` | 公告對象、寄送紀錄、公告置頂 |
| `0026`–`0027` | 好友聊天、個人封面與學生年級 |
| [`0028`](alcpt/migrations/0028_group_chat.py) | 群組與班級聊天室 |
| [`0029_audit_and_choice_order`](alcpt/migrations/0029_audit_and_choice_order.py) | 建立歷史紀錄表，按選項主鍵排序 |
| [`0029_unique_user_achievement`](alcpt/migrations/0029_unique_user_achievement.py) | 每人每項成就限一筆。重複紀錄合併到最早的一筆，保留最高進度與已解鎖狀態，不調整既有經驗值 |
| [`0030`](alcpt/migrations/0030_choice_order_and_chat_archive.py) | 固定選項順序，保留歷史答案。封存既有的空私人群組，之後最後一人離開也會封存。訊息保留，班級聊天室不受影響 |
| [`0031`](alcpt/migrations/0031_merge_audit_and_chat.py) | 整合稽核和成就、群組兩條遷移路徑，統一選項排序設定 |
| [`0032_exam_attempt`](alcpt/migrations/0032_exam_attempt.py) | 建立 `ExamAttempt` 儲存作答時的題目版本。舊答案卷不會補建版本或重算成績 |
| [`0033_alter_student_grade`](alcpt/migrations/0033_alter_student_grade.py) | 讓 Django 在建立學生且未指定年班時，依臺北當天日期計算民國年。只更新遷移狀態，保留原資料表、既有年班及自行指定的年班 |

已有資料的站台請先備份並驗證還原，再套用尚未執行的遷移。有兩個遷移以 `0029` 開頭，請使用 `python manage.py migrate` 套用所有待執行的遷移，避免單獨指定 `0029`。回退 `0029_unique_user_achievement` 只會移除唯一性限制，無法還原合併前的重複紀錄。

### 修改與驗收

用 `git switch -c fix/reading-practice` 這類分支名稱描述要做的事。先重現問題，再修改。常見變更要一起檢查的地方如下。

- **資料表**　改 [models.py](alcpt/models.py) 後跑 `python manage.py makemigrations alcpt`，閱讀產生的檔案，再跑 `python manage.py migrate`。模型和遷移檔一起提交。只同步別人的更新時，直接套用既有遷移。
- **畫面**　從模板的 `extends`、`include` 追到共用版面。共用腳本和樣式集中在 [static](static/)，用 `python manage.py findstatic javascript/header.js --first` 查實際載入位置。`staticfiles/` 是收集結果，改原始檔才會保留。
- **成績圖表**　個人成績、答案檢討與教師成績明細共用 [本機 Plotly 腳本](alcpt/views.py)。圖表空白時，先在瀏覽器的「網路」面板確認 `/charts/plotly.js` 載入成功。瀏覽器可快取一天。
- **翻譯**　修改 [django.po](alcpt/locale/zh/LC_MESSAGES/django.po) 後跑 `python manage.py compilemessages -l zh --ignore=.venv`。專案也追蹤編譯後的 `django.mo`。用 `/zh/about` 和 `/en-us/about` 分別檢查。
- **權限**　用一般受測者和管理員分別驗證畫面與送出操作。修改考試時，另測截止時間、重複交卷和成績是否只算一次。

### 執行自動測試

在專案根目錄啟用 `.venv`。第一次測試先用 [requirements-dev.txt](requirements-dev.txt) 安裝開發工具。[pytest.ini](pytest.ini) 指定 [Online_Exam.test_settings](Online_Exam/test_settings.py)，使用記憶體 SQLite、測試郵件及記憶體檔案儲存。測試期間不用開網站或測試信箱。

```bash
python -m pip install -r requirements-dev.txt
python -m ruff check alcpt Online_Exam gunicorn.conf.py
python manage.py check --settings=Online_Exam.test_settings
python -m pytest -q -rs
python manage.py makemigrations --check --dry-run --settings=Online_Exam.test_settings
git diff --check
git status --short
```

看 pytest 最後一行的 `passed`、`failed` 和 `skipped`。`-rs` 會列出略過原因。SQLite 會略過需要資料列鎖定的同時交卷測試。要驗證這項行為，請先[切換到本機 MySQL](#切換到本機-mysql)，再用 `python manage.py test alcpt.test_cleanup`。只查信件連結可跑 `python -m pytest -q alcpt/tests.py::EmailTokenTests`。

**前端測試另跑一次。** 在專案根目錄執行以下指令。測試使用 Node.js 內建模組，無須 `npm install`，也不會啟動網站。

```bash
node --test tests/exam-ui.test.cjs
```

**分辨遷移檢查的兩種結果**

- `migrate --plan` 比對目前連線的資料庫與既有遷移檔。已全部執行時會顯示 `No planned migration operations.`。
- `makemigrations --check --dry-run` 比對模型定義與遷移檔。它不會寫入檔案，發現差異會以非零狀態結束。即使前一項已無待執行工作，這項仍可能失敗。
- 目前版本檢查應顯示 `No changes detected`。[`Student.grade`](alcpt/models.py) 使用 `current_roc_year` 作為預設值，跨年無須重啟網站或新增年度遷移。若出現非預期差異，在檢查指令加 `--verbosity 3` 核對模型與已提交的遷移檔。

| 測試檔 | 驗證內容 |
| --- | --- |
| [tests.py](alcpt/tests.py) | 帳號、MFA、信件、社群和公告 |
| [test_exam_workflows.py](alcpt/test_exam_workflows.py) | 題庫、組卷、排考、隨機練習與計分 |
| [test_attempts.py](alcpt/test_attempts.py) | 題量限制、選項儲存衝突、題目版本、舊卷提示、逾時與重複結算 |
| [exam-ui.test.cjs](tests/exam-ui.test.cjs) | 返回清單前等待儲存、失敗時保留選項、快速改選、倒數結束、題型配額與難度選項 |
| [test_project_files.py](alcpt/test_project_files.py) | 靜態檔來源、圖示與手冊、空音檔攔截、內附錄音、缺檔與共用錄音的刪除時機 |
| [test_maintenance.py](alcpt/test_maintenance.py) | 跨年預設值、部署遷移限制、匯入匯出、回報、成就、表單、登入續期與備份 |
| [test_cleanup.py](alcpt/test_cleanup.py) | 選項順序、同時交卷、檢討頁查詢次數、題庫搜尋、群組封存與靜態檔 |
| [test_stability.py](alcpt/test_stability.py) | 登入限制、稽核、檔案讀取和成績排序 |
| [test_localization.py](alcpt/test_localization.py) | 中英文首頁、訪客表單、會員與管理頁面、翻譯及語系切換 |

確認差異後用 `git add 檔名` 逐一加入，再看 `git diff --cached`。提交說明寫清楚重現步驟、修正結果和測過哪些角色。不要把 `.env`、`credentials.csv`、匯出的 SQL、備份、個人照片、學生名冊或成績一起提交。

## 切換到本機 MySQL

修改資料表、查詢、多人同時作答或準備部署時，在 MySQL 再驗一次。SQLite 適合單機練習，無法驗證 MySQL 的資料列鎖定與舊資料表相容性。**切換資料庫後，原本的 SQLite 帳號和示範題會留在 `db.sqlite3`。**

1. 停止開發伺服器。已有本機 MySQL 8 以上版本可直接使用。若尚未安裝，依平台選一組指令。

   | 平台 | 安裝與啟動 | 進入 MySQL 管理介面 |
   | --- | --- | --- |
   | macOS | `brew install mysql`，再執行 `brew services start mysql` | `mysql -h 127.0.0.1 -u root -p` |
   | Ubuntu／WSL | `sudo apt install -y mysql-server`，再執行 `sudo service mysql start` | `sudo mysql` |

2. 確認是自己的本機伺服器，把下方密碼換成自行產生的值，在 `mysql>` 執行。`test_alcptdev` 供 Django 建立及移除測試資料庫。

   ```sql
   CREATE DATABASE alcptdev CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
   CREATE USER 'alcptdev'@'127.0.0.1' IDENTIFIED BY '請換成本機專用密碼';
   GRANT ALL PRIVILEGES ON alcptdev.* TO 'alcptdev'@'127.0.0.1';
   GRANT ALL PRIVILEGES ON `test\_alcptdev`.* TO 'alcptdev'@'127.0.0.1';
   ```

3. 在 `mysql>` 按 `Ctrl+D` 回到終端機。把 `.env` 原有的 `DB_ENGINE`、`DB_NAME` 改成下方內容，補齊其餘欄位，填入上一步的密碼。

   ```ini
   DB_ENGINE=mysql.connector.django
   DB_NAME=alcptdev
   DB_USER=alcptdev
   DB_PASSWORD=請換成本機專用密碼
   DB_HOST=127.0.0.1
   DB_PORT=3306
   ```

4. 回到專案根目錄執行以下指令，通過後再啟動網站並建立本機帳號。

   ```bash
   python manage.py migrate
   python manage.py createcachetable
   python manage.py check --database default
   python manage.py test alcpt
   ```

> **需要舊題庫時**，向移交人索取可供開發的去識別化資料和相符的聽力音檔。[檔案整理紀錄](docs/project-files.md) 中的 `.local/database/` 與 `.local/archives/` 為本機保留資料，重新下載專案不會取得。歷史檔 `Dump20241223.sql` 同時包含 `mysql` 系統庫與 `alcpt`，不要把整份檔案直接灌進現用伺服器。還原演練請用獨立環境，先核對資料庫名稱、備份日期和遷移紀錄，再套用後續遷移。空白建站不需要這個檔案。

## 疑難排解

| 現象 | 先做什麼 |
| --- | --- |
| 找不到 `manage.py` 或 `django` | 用 `pwd`、`ls manage.py` 核對位置，再跑 `source .venv/bin/activate` 和 `python -m pip check`。不要直接沿用另一台電腦的 `.venv` |
| 出現 `No module named 'axes'` 或 `simple_history` | 在啟用的虛擬環境重新執行 `python -m pip install -r alcpt-pip-requirement.txt`，再核對資料庫遷移 |
| `mysqlclient` 安裝失敗 | 執行 `pkg-config --modversion mysqlclient`。macOS 重新執行安裝段的 `export`，Ubuntu 確認有 `libmysqlclient-dev`、`python3-dev` 和 `build-essential`，再安裝套件 |
| 找不到 `msgfmt` | 確認已安裝 `gettext`。macOS 在同一個視窗執行 `export PATH="$(brew --prefix gettext)/bin:$PATH"` |
| `8000` 已被占用 | 改用 `python manage.py runserver 8080`，同步改 `SITE_URL=http://127.0.0.1:8080` 並重啟。虛擬機使用者先在虛擬機內開瀏覽器 |
| 被轉去 HTTPS、登入後又被登出、CSRF 錯誤 | 對照本機 `.env` 的 HTTPS、Cookie 和主機設定，確認沒有重複欄位，重啟後固定使用同一網址。也檢查同一帳號是否已在別處登入 |
| `/health` 正常，首頁卻出錯 | 核對資料庫目標和 `python manage.py showmigrations alcpt`。若有未套用的遷移，在確認過的開發庫執行 `migrate`。缺 `alcpt_cache` 再跑 `createcachetable` |
| MySQL 連線失敗、拒絕登入或無法建測試庫 | 先用 `mysql -h 127.0.0.1 -u alcptdev -p alcptdev` 測試連線，再核對 `DB_PORT`、密碼與 `test_alcptdev` 的權限 |
| `DB_SSL_CA requires DB_ENGINE=mysql.connector.django.` | SQLite 本機環境請移除 `DB_SSL_CA`，也要檢查終端機繼承的值。TiDB 請核對引擎及主機上可讀的 CA 檔案 |
| `Unexpected migration plan. Review before deploying.` | 啟動計畫超出 `prepare_attempts` 允許的 `0032`、`0033` 正向遷移。先檢查 `showmigrations alcpt axes` 和完整的 `migrate --plan`，按[升級步驟](#每次更新)處理 |
| `makemigrations --check` 提議修改 `Student.grade` | 先確認 [models.py](alcpt/models.py) 和 [0033 遷移](alcpt/migrations/0033_alter_student_grade.py) 來自同一版。兩處都要傳入 `current_roc_year` 函式本身。見[遷移檢查](#執行自動測試) |
| 卡在信箱驗證，終端機沒收到信 | 確認 B 還在執行，`EMAIL_HOST` 是 `127.0.0.1`，連接埠為 `8025`，TLS 關閉。本機不要設定 `RENDER` 或 Gmail API 憑證。驗證頁會拒絕 `console`、`dummy` 與 `locmem` 寄信模式 |
| MFA 驗證失敗 | 檢查手機時間是否自動同步，等下一組碼。預設在 15 分鐘計數期間內失敗 5 次會暫停驗證。已綁定者也可使用未用過的備用碼 |
| 學生註冊無法選系別或中隊 | 用本機管理員進「單位管理」建立資料。只要試作答，可先用訪客 |
| 看不到功能或出現 403 | 核對登入帳號、[角色與權限](#角色與操作流程)。排考、審題和查分各有獨立權限 |
| 有題目但建不出練習 | 檢查題型、難度、審核狀態與唯一正解，參考[可用題數查詢](#為什麼題庫有題目卻抽不到-10-題) |
| 選了答案卻沒看到「已儲存」 | 查看[儲存狀態](#儲存與續答)，確認連線、登入狀態及是否重複開啟作答頁。更新後若整頁沒有儲存提示，檢查 `javascript/testee/answering.js` 是否為同一版 |
| 過了截止時間仍是未交卷 | 確認本人有開始作答。先從清單查看能否結算，再查[排程條件](#逾時結算與排程)，舊卷與未開始者會被背景工作略過 |
| 看得到成績卻無法檢討 | 模擬鑑測要等整場截止。另請確認已交卷且開啟的是自己的成績列 |
| 回報頁沒有分類 | 請系統管理員先[建立分類並設定負責角色](#問題回報) |
| 樣式不更新、圖示或手冊下載失敗 | 用 `python manage.py findstatic logo/favicon.ico document/ALCPT-Operation-Manual.pdf --first` 確認來源。部署時重跑 `collectstatic`，檢查 `/favicon.ico` 與 `/download_OM_pdf` |
| 聽力沒有聲音，或 Render 無法上傳圖片與錄音 | [檢查聽力音檔](#檢查聽力音檔)及 R2 設定。`collectstatic` 只處理靜態檔，無法恢復上傳資料 |

## 正式站維護

Render、TiDB 與 Cloudflare R2 的建置指令、服務啟動與開關順序見[部署與回復](docs/116-1-rollout.md)。舊版 Git 曾追蹤部分備份和上傳檔，更新前請先將要保留的檔案另存到專案以外的受限位置。

| 環境 | 如何啟動 | 關閉作答頁後的逾時處理 |
| --- | --- | --- |
| 本機開發 | `python manage.py runserver` | 沒有定期結算工作。可從清單結算，或在確認過的測試庫手動執行 `settle_due` |
| Render | 在專案根目錄執行 `python -m gunicorn Online_Exam.wsgi:application --bind 0.0.0.0:$PORT`，載入 [gunicorn.conf.py](gunicorn.conf.py) | 啟動程序的環境變數須為小寫 `RENDER=true`。各工作程序啟動背景執行緒，約每 30 秒檢查一次 |
| 自架 nginx／uWSGI 或一般 Gunicorn | 依主機設定 WSGI，設定範例見本節下方 | 若希望自動結算，另排定 `python manage.py settle_due`。現有的備份及清理排程不含這個指令 |

### 每次更新

1. 跟負責人確認部署平台、實際分支、目前的 commit、排考時段和可維護時間。先在測試環境以相同資料庫引擎演練。
2. **先備份資料庫與上傳檔**，記下備份位置、上一個可用版本與還原方式。若遷移會改資料，先在獨立資料庫確認備份能還原。
3. 部署指定版本、安裝 [套件清單](alcpt-pip-requirement.txt)，在部署環境檢查設定和遷移計畫。

   ```bash
   python manage.py check --deploy
   python manage.py showmigrations alcpt axes
   python manage.py migrate --plan
   ```

4. 確認部署警告已經處理，遷移內容符合預期後，套用更新並收集靜態檔。

   ```bash
   python manage.py migrate
   python manage.py createcachetable
   python manage.py collectstatic --noinput
   python manage.py showmigrations alcpt axes
   python manage.py check
   ```

5. 確認兩個 `0029`、`0030`、`0031`、`0032_exam_attempt`、`0033_alter_student_grade` 及 `axes` 均為 `[X]`。核對登入限制及異動歷程開關，再依平台流程重啟服務。用正式網域依序驗收 `/health`、首頁、登入、驗證、公告、靜態檔和聽力音檔，再以指定測試帳號檢查練習與成績。
6. 若驗收失敗，記下錯誤、時間與版本，先停止後續發布。確認前一版能讀取目前的資料表後再回退程式。若資料結構不相容，依演練過的還原步驟處理，避免覆蓋更新後新增的作答紀錄。

### 逾時結算與排程

作答頁會向伺服器校對剩餘時間，逾時嘗試交卷。**關閉分頁後，只有伺服器端的排程能主動結算**，受測者也可回清單觸發結算。排程的判斷如下。

```mermaid
flowchart TD
    Scan["執行 settle_due"] --> Due{"已開始且到期？"}
    Due -->|否| Skip["略過，保留現況"]
    Due -->|是| Active{"未完成且尚無分數？"}
    Active -->|否| Skip
    Active -->|是| Data{"有使用者和題目版本？"}
    Data -->|否| Skip
    Data -->|是| Lock["鎖定場次與答案卷"]
    Lock --> Valid{"仍符合條件且有題目？"}
    Valid -->|否| Skip
    Valid -->|是| Grade["按已存答案計分並更新統計"]
```

沒有時限、未開始、沒有保存題目版本的舊卷及已計分的答案卷都會略過。「有題目」指答案卷已有 `Answer` 紀錄，即使每題都留白，已開始的限時卷到期仍會結算為 0 分。

| 指令 | 執行時機與資料影響 |
| --- | --- |
| [`python manage.py prepare_attempts`](alcpt/management/commands/prepare_attempts.py) | **可能寫入資料庫。** Render 的 Gunicorn 啟動時只允許依序補上 `0032`、`0033`，或單獨補上 `0033`。兩者已套用就直接通過。遇到其他前置遷移或回退計畫會停止。`Attempt schema ready` 僅確認這兩項，空站與跨版升級仍要先執行完整遷移 |
| [`python manage.py settle_due`](alcpt/management/commands/settle_due.py) | **會寫入成績。** 執行一次就結束，輸出 `Settled N sheets`。會掃描目前資料庫的所有合格答案卷，無單一考生篩選。已計分的答案卷不會再計分。若有 `Deferred settlement failed`，用日誌中的答案卷編號查明原因，其他答案卷仍會繼續處理 |

- **Render**　[啟動程式](gunicorn.conf.py) 在 Django 載入前直接讀取 `RENDER`。請在服務的程序環境設定小寫 `true`，僅在專案 `.env` 寫入或改寫成 `True` 可能無法啟動完整流程。從日誌確認 `Attempt schema ready` 及 `Versioned attempt settlement enabled (30s)`。若服務休眠或停止，背景工作也會暫停。
- **自架排程**　可在一台主機每分鐘執行一次。例如專案放在 `/srv/ALCPT116`，排程可填 `* * * * * cd /srv/ALCPT116 && .venv/bin/python manage.py settle_due`。先替換實際路徑，確認工作帳號、環境變數、資料庫與網站相同，並保留執行日誌。
- **測試方法**　在隔離的測試站建立 1 分鐘練習，至少選 1 題並等到「已儲存」後關閉頁面。過期後等下一輪排程，或手動執行一次 `settle_due`。核對成績，再執行一次確認同一份卷不會重計。若只有這一份待結算，兩次應依序顯示 `Settled 1 sheets`、`Settled 0 sheets`。

### 檢查聽力音檔

1. 確認目前資料庫與媒體儲存指向同一個站台。本機的 `Question.q_file` 若為 `question_files/example.mp3`，應對應 `media/question_files/example.mp3`。使用 R2 時保留相同物件路徑。
2. 在專案根目錄執行 [`python manage.py check_question_audio`](alcpt/management/commands/check_question_audio.py)。這是**唯讀檢查**，會查詢所有聽力題（題型 1、2，含未通過審核的題目），每個不同路徑只查一次檔案大小。連線至 R2 時會產生讀取請求。
3. 指令會列出缺少路徑、路徑無效、找不到檔案或空檔的題號，並以非零狀態結束。若遇到服務或權限錯誤會停止，先核對設定。空站的「共 0 題，核對 0 個檔案路徑」表示目前沒有聽力題。
4. 依題號和路徑從已核對的原始備份補回檔案，再跑一次並實際播放。檔案大小無法判斷能否解碼或是否符合題意，多題也可能共用同一錄音。新上傳的錄音需另行備份，`git pull` 和 `collectstatic` 都不會補齊。

**內附錄音與正式題庫要分開驗收。** 本版收錄 357 個非空 MP3，包含從歷史版本核對復原的 [question_174.mp3](media/question_files/question_174.mp3)。兩份本機題庫匯出各引用 355 個不同路徑，均有對應檔案。原本的 `question_544.mp3` 和 `question_546.mp3` 從加入時就是空檔，這兩份匯出均未引用，已從專案移出。詳見[檔案檢查](docs/project-files.md)。

若其他題庫引用上述兩個路徑，請從該題庫的原始錄音備份復原並核對題意，再讓學員使用。上線前仍要在目標環境執行 `check_question_audio`，確認站台實際讀取的檔案。

### 部署設定與備份

<details>
<summary>部署環境變數與檔案位置</summary>

正式值由部署環境管理。欄位範例見 [.env.example](.env.example)，實際讀取方式與預設值見 [settings.py](Online_Exam/settings.py)。設定變更後重啟服務，核對工作程序與排程都讀到新值。

| 用途 | 交接時要核對的值 |
| --- | --- |
| 網站 | `DJANGO_DEBUG=False`、獨立的 `DJANGO_SECRET_KEY`、`DJANGO_ALLOWED_HOSTS` 填網域並以逗號分隔。Render 會加入 `RENDER_EXTERNAL_HOSTNAME`。`SITE_URL` 填含 `https://` 的正式網址，留空時會取 `RENDER_EXTERNAL_URL`，再退回本機網址 |
| 資料庫與快取 | `DB_ENGINE`、`DB_NAME`、`DB_USER`、`DB_PASSWORD`、`DB_HOST`、`DB_PORT`。TiDB 使用 `mysql.connector.django`，`DB_SSL_CA` 指向部署主機實際可讀的 CA 檔案，程式會檢查憑證與主機名稱。本機 SQLite 留空。`CACHE_TABLE` 預設為 `alcpt_cache` |
| HTTPS 與登入 | 核對 `DJANGO_SESSION_COOKIE_SECURE`、`DJANGO_CSRF_COOKIE_SECURE`、`DJANGO_SECURE_SSL_REDIRECT` 與 `DJANGO_SECURE_HSTS_SECONDS`。確認反向代理的 HTTPS 轉送設定，避免重導迴圈。`DJANGO_SESSION_COOKIE_AGE` 預設 1800 秒。`DJANGO_SESSION_SAVE_EVERY_REQUEST=True` 時，一般操作會續期，聊天輪詢、自動已讀與頭像載入不會續期 |
| MFA | `MFA_SETUP_TIMEOUT_SECONDS` 和 `MFA_CHALLENGE_TIMEOUT_SECONDS` 預設各 600 秒，`MFA_MAX_VERIFY_ATTEMPTS` 預設 5，`MFA_VERIFY_LOCKOUT_SECONDS` 預設 900 秒 |
| 登入限制與異動歷程 | `ALCPT_AXES_ENABLED` 與 `ALCPT_AUDIT_ENABLED` 在 Render 預設關閉，其他環境預設開啟。先完成資料表遷移再啟用。歷史紀錄開關不影響 `ExamAttempt` 保存題目版本 |
| 上傳檔 | 本機預設存 `media/`。S3 相容儲存須備齊 `MEDIA_S3_BUCKET`、`MEDIA_S3_ENDPOINT`、`MEDIA_S3_ACCESS_KEY`、`MEDIA_S3_SECRET_KEY`。端點與儲存桶分開填，R2 可用 `MEDIA_S3_REGION=auto`。四項齊全時預設啟用，也可用 `MEDIA_S3_ENABLED` 控制 |
| Render 上傳限制 | 未啟用持久儲存時，網站會擋下聽力錄音、頭像、封面及成就圖片上傳，音檔檢查指令也會停止。啟用後需另行搬移原檔，部署後實測舊檔讀取與新檔上傳 |
| 靜態檔 | `static/` 和各 app 的靜態檔收集至 `staticfiles/`，可由 WhiteNoise 或 nginx 提供 |
| 成績 PDF | [匯出程式](alcpt/score_exports.py) 使用 `reportlab`。可將 `PDF_CJK_FONT` 設為主機上可讀、允許嵌入的繁體中文 TrueType 字型檔路徑。找不到本機字型時會使用 `MSung-Light`，顯示效果取決於閱讀器。上線前下載含中文姓名的範本檢查 |

</details>

<details>
<summary>寄信服務、公告與統一寄信</summary>

- **Gmail API**　設定 `RENDER=true` 或填入任一 Gmail API 欄位就會啟用。須備齊 `GMAIL_CLIENT_ID`、`GMAIL_CLIENT_SECRET`、`GMAIL_REFRESH_TOKEN`，並確認授權帳號與 [settings.py](Online_Exam/settings.py) 中的 `GMAIL_SENDER` 相符。
- **SMTP**　未啟用 Gmail API 時，設定 `EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend`、`EMAIL_HOST`、`EMAIL_PORT`、`EMAIL_USE_TLS`、`EMAIL_HOST_USER`、`EMAIL_HOST_PASSWORD`。驗證信與重設密碼信共用 [send_account_mail](alcpt/email.py)。部署後用測試帳號分別確認兩封信都能收到，並核對連結網域和 `SITE_URL`。
- **公告管理**　新增公告預設限登入者閱讀，發布不會自動寄信。上架後可預覽收件人數，確認後以密件副本分批寄出，每批最多 50 個地址。已有寄送紀錄的公告會阻止重送。
- **統一寄送 Email**　`/mail/compose/` 可指定帳號或選擇全部使用者。系統排除未驗證、無效和重複地址，再逐封寄送。預覽後的確認期限為 10 分鐘，頁面也有「直接寄出信件」。確認對象後才送出。
- **中途失敗**　先比對[寄送紀錄與服務端回應](alcpt/proclamation.py)。郵件服務接受後仍可能退信，若結果不明先查服務端日誌，避免重複寄送。

</details>

<details>
<summary>自架 nginx、uWSGI 與備份排程</summary>

- [ALCPT_uwsgi.ini](ALCPT_uwsgi.ini) 使用 `Online_Exam.wsgi`。確認 `chdir` 指向專案根目錄，`home` 指向虛擬環境的絕對路徑。uWSGI 需在自架環境另行安裝。
- **nginx**　依主機修改 [ALCPT_nginx.conf](ALCPT_nginx.conf) 的 `listen`（範本為 8000）、`server_name`、`uwsgi_params` 和兩端 socket 路徑。核對 `/static/` 指向收集後的 `staticfiles/`，`/media/` 依實際儲存方式設定。確認 socket 存取權限後執行 `sudo nginx -t`，通過再重新載入。
- **備份位置**　確認 `CRON_LOG_PATH` 的上層目錄和 `DBBACKUP_LOCATION` 存在且可寫。MySQL 主機的排程環境須找得到 `mysqldump`，還原環境須有 `mysql`。先用 `python manage.py dbbackup` 手動備份，到隔離環境核對目標為空的測試庫，再用 `python manage.py dbrestore --input-filename 檔名` 演練還原並核對筆數。上傳檔另行備份。
- **排程**　[cron.py](alcpt/cron.py) 預設每小時第 5 分鐘備份（`DBBACKUP_CRON="5 * * * *"`），每天 03:15 清理過期 MFA 信任裝置，以主機時區為準。同一主機會鎖定同一工作，避免重疊。只在一台排程主機執行 `python manage.py crontab add`，更新排程後重新執行，再用 `python manage.py crontab show` 核對。開發機不需要安裝排程。
- **通知與保留**　填入 `DBBACKUP_ALERT_EMAIL` 才會在備份失敗時寄信。定期檢查紀錄、最新備份時間與剩餘空間。預設 `DBBACKUP_AUTO_CLEAN=False`，不會自動刪除舊檔。確認保留政策後才開啟，`DBBACKUP_CLEANUP_KEEP` 預設保留最近 168 份。

</details>

## 交接清單

交接時請原維護人員和接手者一起核對。把實際值記在團隊內部交接紀錄，密碼、金鑰與備用碼透過團隊指定的保管方式移交。

### 先比對兩台電腦的版本

雙方各自在專案根目錄啟用 `.venv`，執行以下指令。即使分支名稱相同，也要核對最新提交編號、未提交檔案與最後一個標記 `[X]` 的遷移。

```bash
git status -sb
git log -1 --oneline
python manage.py showmigrations alcpt axes
```

如果舊電腦能用、新電腦卻出錯，先確認交接版本是否包含下列功能，再逐項比對相關檔案。只有舊電腦上出現的 `??` 檔案不會隨 `git clone` 下載。

| 交接的功能 | 容易漏掉的檔案 | 漏掉時可能看到的現象 |
| --- | --- | --- |
| 學生年班與部署 | `alcpt/migrations/0033_alter_student_grade.py`、`alcpt/models.py`、`alcpt/management/commands/prepare_attempts.py` | 預設年班未隨臺北日期更新，或啟動時找不到遷移 |
| 作答版本與續答 | `alcpt/migrations/0032_exam_attempt.py`、`alcpt/attempts.py`、`static/javascript/testee/answering.js` | 按開始後缺資料表、沒有儲存提示，或續答與檢討內容不一致 |
| 逾時結算 | `gunicorn.conf.py`、`alcpt/settlement.py`、`alcpt/management/commands/settle_due.py` | 關閉作答頁後，限時測驗已到期卻遲遲沒有成績 |
| 可用題數 | `templates/practice/select.html`、`static/javascript/practice/select.js`、`alcpt/managerfuncs/practicemanager.py` | 頁面能選的題數與後端實際抽到的題數不符 |
| 群組與班級聊天室 | `alcpt/migrations/0028_group_chat.py` | 程式有 `ChatRoom`，但資料庫缺少聊天室資料表 |
| 強制信箱驗證 | `templates/registration/verify_required.html` | 新帳號完成 MFA 後出現 `TemplateNotFound` |
| 個人圖片裁切 | `static/javascript/profile-crop.js`、`static/css/registration/image-crop.css` | 編輯個人資料時裁切視窗沒反應或版面異常 |

### 雙方一起驗收

- [ ] **版本**　記下交接日期、負責人、Git 分支、提交編號、正式站實際版本與最後套用的遷移。確認這次要移交的新檔案和遷移已加入版本控制，接手者能從乾淨的目錄啟動。
- [ ] **權限**　接手者用自己的帳號確認能存取程式庫、部署平台、網域、資料庫、寄信服務與檔案儲存。確認管理權移交後，依團隊流程調整離任者權限。
- [ ] **資料**　記錄題庫與音檔來源、最近成功備份時間、備份存放位置、還原演練結果和出錯時的聯絡人。
- [ ] **使用驗收**　接手者獨立完成註冊、MFA、信箱驗證和 10 題閱讀練習。再用測試環境示範送審、組卷、排考、交卷、查分與匯出。
- [ ] **資料驗收**　測試自動儲存、續答、關閉頁面後逾時結算、舊答案卷提示及音檔播放。記錄 `check_question_audio` 檢查題數與異常項目，確認如何追蹤結算日誌。
- [ ] **待辦**　列出下一場考試時間、尚未合併的修改、已知問題、重現步驟與下個負責人。若實作與文件有差異，同步更新這份 README。

<details>
<summary>可複製到團隊內部文件的交接紀錄表</summary>

| 項目 | 本次交接紀錄 |
| --- | --- |
| 日期、移交人、接手者 | |
| 開發分支、提交編號、最後一筆遷移 | |
| 正式站版本、部署平台、操作手冊位置 | |
| 已移交權限、尚待開通項目及聯絡人 | |
| 資料庫與音檔備份位置、最近還原演練日期 | |
| 測試結果、下一場考試時間 | |
| 未完成工作、重現步驟、負責人 | |

</details>

## 歷屆文件

- [網站提供下載的操作手冊 PDF](static/document/ALCPT-Operation-Manual.pdf) · [舊版手冊 PDF](docs/archive/ALCPT-Operation-Manual.pdf) · [歷屆系統文件](static/document/) · [GitHub Wiki](https://github.com/i-MaxYuan/ALCPT/wiki)
- [116-1 部署與回復](docs/116-1-rollout.md) · [檔案整理與歷史音檔檢查](docs/project-files.md)
- [116 版功能與更改需求](修改內容新增補包/ALCPT116功能與更改需求整合報告.md) · [架構摘要](修改內容新增補包/ALCPT116視覺化摘要.md)
- [資安風險報告](修改內容新增補包/ALCPT116資安風險報告.md) · [Email 系統修復計畫](修改內容新增補包/ALCPT116Email系統修復計畫.md)

歷屆報告保留了當時的問題與設計背景。判斷某項功能是否已完成，請對照目前分支、[測試](alcpt/tests.py)和正式站的部署版本。
