# ALCPT 線上英語文能力測驗系統

空軍英語測驗網站，提供聽力與閱讀練習、模擬鑑測、題庫審核、成績查詢、公告、班級與好友功能。維護分支為 [`116-1`](https://github.com/i-MaxYuan/ALCPT/tree/116-1)，使用 Django 5.2、Jinja2 和 MySQL。

**第一次接手，先完成一份 10 題的閱讀練習。** 下方教學使用本機 SQLite 和測試信箱。準備好手機驗證器，就能從註冊一路做到查成績，無須取得正式帳密、匯入歷屆資料或寄出真信。

| 你現在要做什麼 | 從這裡開始 |
| --- | --- |
| 第一次架站 | [安裝工具與專案](#第一次安裝) → [啟動網站](#每天啟動) → [註冊與驗證](#註冊與驗證) → [完成閱讀練習](#完成閱讀練習) |
| 電腦已經裝好 | [每天啟動](#每天啟動) · [疑難排解](#疑難排解) |
| 接手題庫、排考或管理帳號 | [角色與操作流程](#角色與操作流程) |
| 接到修改需求 | [從網址找程式](#從網址找程式) · [更新與測試](#更新與測試) · [切換到本機 MySQL](#切換到本機-mysql) |
| 接管正式站或準備交接 | [正式站維護](#正式站維護) · [交接清單](#交接清單) · [歷屆文件](#歷屆文件) |

> **接手舊電腦時先確認資料庫。** 請先核對 `.env` 和終端機裡的 `DB_HOST`、`DB_NAME`、`SITE_URL`。如果指向正式站，另開一份乾淨的專案練習。不要在正式站執行下方的建帳號、加題或測試指令。

## 第一次安裝

### 1. 準備工具

本機教學使用 Python 3.12 至 3.14。依作業系統選一組指令。即使使用 SQLite，安裝 `mysqlclient` 時仍可能需要 MySQL 開發工具。這一步只裝用戶端，先不用開資料庫伺服器。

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

以下把專案放在家目錄的 `ALCPT116`。已有程式碼就直接進入含有 `manage.py` 的資料夾，略過下載。使用 ZIP 時，從 [116-1 分支](https://github.com/i-MaxYuan/ALCPT/tree/116-1) 選 **Code → Download ZIP**。要參與開發建議用 Git，方便同步和查看歷史。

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

### 4. 建立資料表與編譯翻譯

```bash
python manage.py migrate
python manage.py createcachetable
python manage.py compilemessages -l zh --ignore=.venv
python manage.py check
```

`migrate` 依照 [遷移檔](alcpt/migrations/) 建立資料表。`createcachetable` 另外建立 `alcpt_cache`，忘記密碼等功能會用到。最後應看到 `System check identified no issues`。這時資料庫還沒有帳號與題目。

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

1. 在[註冊頁](http://127.0.0.1:8000/accounts/register/)選 **訪客**，用 `reader01` 和 `reader01@example.test` 等測試資料註冊。新資料庫還沒有中隊和系別，選學生會缺少必填選項。
2. 用支援 TOTP 的驗證器掃描 QR Code，輸入 6 位數動態驗證碼，完成多因子驗證（MFA）。保存一次性備用碼後按「已妥善保存，進入首頁」。
3. **看你現在停在哪個畫面。** 啟用強制驗證的版本會自動帶你到「信箱設定」。如果看到公告首頁，請自行開啟[信箱設定](http://127.0.0.1:8000/email_setting)。兩種情況都按「寄送驗證信到目前信箱」。
4. 在**終端機 B** 找到最新一封信，把含 `email_verification_done/` 的完整純文字網址貼到**剛才登入的同一個瀏覽器**。全程使用 `127.0.0.1`，避免切換到 `localhost` 後遺失登入狀態。
5. 確認能開啟[閱讀練習](http://127.0.0.1:8000/testee/practice/reading)。若在設定或驗證 MFA 時勾選「信任這部私人裝置 30 天」，同一帳號在同一瀏覽器保留 Cookie 的情況下，30 天內再次登入只需通過密碼及圖形驗證。清除 Cookie、更改密碼或移除信任後，登入時需再次完成 MFA。共用電腦請勿勾選。每個動態碼只能成功使用一次。

信箱驗證連結有效 48 小時，重設密碼連結有效 24 小時。同類連結重新申請後，舊連結就會失效。請勿把 QR Code、備用碼或信件連結貼到群組或 Issue。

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

1. 開啟[閱讀練習](http://127.0.0.1:8000/testee/practice/reading)，在「自訂測驗」只勾 **文法**，選 **簡單、10 題**，時間留白，按「建立測驗」。
2. 在[練習清單](http://127.0.0.1:8000/testee/exam/list/4)按「開始」，作答後交卷。單數人名及 He、She 選 `is`，They、We、You 和複數主詞選 `are`。
3. 到[閱讀成績](http://127.0.0.1:8000/testee/4)確認多了一筆紀錄。全答對應為 **100 分**，重整後仍應看得到。

這代表註冊、驗證、選題、作答、計分和成績查詢都跑過一次了。示範題只供本機練習，聽力與正式模擬鑑測另需題庫與音檔。

想混合題型與難度時，在閱讀或[聽力練習](http://127.0.0.1:8000/testee/practice/listening)選「隨機題目測驗」。預設 10 題，可改選 20、30、50 或 100 題。系統只從該科抽題，每份試卷內不重複。時間留白不限時，填入分鐘數則從按「開始」時計時。

## 角色與操作流程

系統用 `User.privilege` 記錄角色，一人可兼任多個角色。註冊選訪客或學生會取得受測者權限，選老師會取得成績檢閱者權限。角色定義見 [`UserType`](alcpt/definitions.py)，選單見 [`ROLE_TASKS`](alcpt/jinja2.py)。

| 角色 | 權限值 | 主要操作與網址 |
| --- | ---: | --- |
| 受測者 `Testee` | 1 | `/testee/exam/list/1` 參加鑑測，`/testee/practice/reading` 閱讀練習 |
| 成績檢閱者 `Viewer` | 2 | `/viewer` 查詢與匯出成績 |
| 題目操作員 `TBOperator` | 4 | `/operator` 新增、修改與送審題目 |
| 題庫管理員 `TBManager` | 8 | `/question/review` 審核，`/question` 查看題庫 |
| 考試管理員 `TestManager` | 16 | `/exam/testpaper/list` 組卷，`/exam/testee_group` 編組，`/exam` 排考 |
| 系統管理員 `SystemManager` | 32 | `/user/list` 管理帳號，`/user/unit_list/` 維護單位，`/proclamation/manage` 管理公告 |

**本機需要管理員時**，在開發資料庫執行 `python manage.py createsuperuser`，依提示輸入新的 `reg_id` 和密碼。從一般登入頁完成 MFA，再到信箱設定輸入另一個測試地址（如 `admin01@example.test`），從終端機 B 取得驗證連結。

這個專案的 [`create_superuser`](alcpt/models.py) 會給六種角色（合計 63）。日常管理請用網站的「系統管理員」選單。保留普通受測者帳號，方便核對不同角色看見的功能。

### 題目怎麼變成一場考試

1. **題目操作員**新增題目與選項，從「我的題目與送審」送出。`Question.state` 會從暫存（6）變成待審（3）。
2. **題庫管理員**核對題幹、答案、難度和聽力音檔。通過（1）的題目才能抽題，退回（2）的題目要修正後再送。
3. **考試管理員**建立試卷並選題。依 [`QuestionTypeCounts`](alcpt/definitions.py)，問答、簡短對話、文法、片語、段落理解依序需 **40、20、15、15、10 題**。數量符合且全部通過審核後才可啟用。
4. 建立有成員的**受測群組**，選擇已啟用的試卷、群組、開始時間與時長。排考會建立每人的答案卷。`/community/` 的社群班級和排考用的受測群組分開管理。
5. **受測者**在考試時間內作答、交卷，**成績檢閱者**核對結果。網站採臺北時間，登入續期不會延後考試截止時間。
6. **下載成績**時，清單頁會依搜尋、日期和排序匯出所有符合條件的公開考試，包含其他分頁。單場明細頁只列該場名單，零分和未交卷會分開顯示。兩頁都提供 Excel（`.xlsx`）和 PDF。

<details>
<summary>批次匯入帳號與閱讀題時，第一列怎麼填？</summary>

- [帳號匯入](alcpt/system.py)支援 `.xls` 和 `.xlsx`，第一列就放資料。依序填帳號、姓名、身分（1 訪客、2 學生、3 老師）、學號（學生必填）。單次最多 500 列、5 MB。選擇角色、核對預覽，再確認匯入，將各自的啟用連結個別交給本人。
- [閱讀題匯入](alcpt/question.py)支援 `.xls` 和 `.xlsx` 的第一張工作表，**第一列放標題**。從第二列開始，依序填題幹、四個選項、正解序號（1–4）、題型（3 文法、4 片語、5 段落理解）、難度（1–3）。有任何一列不合規時，整批都不會寫入。依畫面提示修正該列後重新上傳，成功匯入的題目會存成草稿。

</details>

## 從網址找程式

接到問題先記下**網址、使用角色、操作步驟、預期結果和實際結果**。從 [`Online_Exam/urls.py`](Online_Exam/urls.py) 找到處理該網址的函式或類別，再查資料表與畫面。`/zh/` 和 `/en-us/` 是語系前綴，搜尋路由時先去掉。兩個語系的首頁都顯示公佈欄。`/` 優先使用本次瀏覽選定的語言，否則依瀏覽器的語言偏好顯示。「關於系統」在 `/zh/about` 和 `/en-us/about`。

| 要改哪裡 | 後端入口 | 畫面或相關檔案 |
| --- | --- | --- |
| 註冊、登入、個資、驗證 | [registration.py](alcpt/registration.py)、[middleware.py](alcpt/middleware.py)、[mfa.py](alcpt/mfa.py)、[email.py](alcpt/email.py) | [registration](templates/registration/)、[email](templates/email/) |
| 首頁、公告、統一寄信 | [views.py](alcpt/views.py)、[proclamation.py](alcpt/proclamation.py) | [proclamation](templates/proclamation/)、[compose.html](templates/email/compose.html) |
| 使用者、單位、問題回報 | [system.py](alcpt/system.py)、[registration.py](alcpt/registration.py) | [user](templates/user/)、[report](templates/report/) |
| 題庫、試卷、排考 | [question.py](alcpt/question.py)、[exam.py](alcpt/exam.py)、[group.py](alcpt/group.py) | [question](templates/question/)、[exam](templates/exam/)、[group](templates/group/) |
| 練習、作答、計分、成績 | [testee.py](alcpt/testee.py)、[managerfuncs](alcpt/managerfuncs/)、[viewer.py](alcpt/viewer.py) | [practice](templates/practice/)、[testee](templates/testee/)、[viewer](templates/viewer/) |
| 班級、好友、聊天 | [community.py](alcpt/community.py) | [community.html](templates/community.html)、[friend-chat.js](static/javascript/friend-chat.js) |
| 選單、版面、共用樣式 | [jinja2.py](alcpt/jinja2.py)、[decorators.py](alcpt/decorators.py) | [layout](templates/layout/)、[CSS](static/css/)、[JavaScript](static/javascript/) |

### 為什麼題庫有題目，卻抽不到 10 題？

從 `/testee/practice/reading` 找到 [`PracticeCreateView.post`](alcpt/testee.py)，接著看 [`create_practice`](alcpt/managerfuncs/practicemanager.py) 如何分配各題型數量，最後看 [`random_select`](alcpt/managerfuncs/testmanager.py) 如何篩選。只勾文法、選簡單時，可在 `python manage.py shell` 執行以下查詢。

```python
from alcpt.models import Question
print(Question.objects.filter(state=1, q_type=3, difficulty=1).count())
```

少於 10 題就先檢查審核狀態、題型與難度。自訂測驗勾選多個題型時，每種題型都要有足夠的題目。隨機題目測驗則由 [`_random_question_ids`](alcpt/managerfuncs/practicemanager.py) 合併該科各題型抽題，只採用審核通過、有四個選項且只有一個正解的題目。閱讀題需有題幹，聽力題需有音檔路徑。改計分時請一併核對 [`calculate_score`](alcpt/managerfuncs/testmanager.py) 和 [`AnswerSheet`、`Answer`](alcpt/models.py)。

作答、批改和檢討都依 `Choice.id` 由小到大顯示選項。`Answer.selected` 記錄的是位置，從 1 開始，未作答為 `-1`。已有人作答的題目若刪除或重建選項，舊答案可能對到另一個選項。需要調整選項時，請另建新題並保留原題。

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

核對計畫和目標資料庫，再執行 `python manage.py migrate`、`python manage.py createcachetable`。用 `python manage.py showmigrations alcpt` 查看進度，`[X]` 代表已套用。以手上版本的遷移檔為準，不用逐號指定。

| 遷移編號 | 對應功能 |
| --- | --- |
| `0019`–`0022` | MFA、信箱驗證、班級與好友、驗證嘗試紀錄 |
| `0023`–`0025` | 公告對象、寄送紀錄、公告置頂 |
| `0026`–`0027` | 好友聊天、個人封面與學生年級 |
| `0028`（有群聊的版本） | 群組與班級聊天室 |
| [`0029_audit_and_choice_order`](alcpt/migrations/0029_audit_and_choice_order.py) | 建立歷史紀錄表，按選項主鍵排序 |
| [`0029_unique_user_achievement`](alcpt/migrations/0029_unique_user_achievement.py) | 每人每項成就限一筆。重複紀錄合併到最早的一筆，保留最高進度與已解鎖狀態，不調整既有經驗值 |
| [`0030`](alcpt/migrations/0030_choice_order_and_chat_archive.py) | 固定選項順序，保留歷史答案。封存既有的空私人群組，之後最後一人離開也會封存。訊息保留，班級聊天室不受影響 |
| [`0031`](alcpt/migrations/0031_merge_audit_and_chat.py) | 整合稽核和成就、群組兩條遷移路徑，統一選項排序設定 |

已有資料的站台請先備份並驗證還原，再套用尚未執行的遷移。有兩個遷移以 `0029` 開頭，請使用 `python manage.py migrate` 套用所有待執行的遷移，避免單獨指定 `0029`。回退 `0029_unique_user_achievement` 只會移除唯一性限制，無法還原合併前的重複紀錄。

### 修改與驗收

用 `git switch -c fix/reading-practice` 這類分支名稱描述要做的事。先重現問題，再修改。常見變更要一起檢查的地方如下。

- **資料表**　改 [models.py](alcpt/models.py) 後跑 `python manage.py makemigrations alcpt`，閱讀產生的檔案，再跑 `python manage.py migrate`。模型和遷移檔一起提交。只同步別人的更新時，直接套用既有遷移。
- **畫面**　從模板的 `extends`、`include` 追到共用版面。共用腳本和樣式集中在 [static](static/)，用 `python manage.py findstatic javascript/header.js --first` 查實際載入位置。`staticfiles/` 是收集結果，改原始檔才會保留。
- **成績圖表**　個人成績、答案檢討與教師成績明細共用 [本機 Plotly 腳本](alcpt/views.py)。圖表空白時，先在瀏覽器的「網路」面板確認 `/charts/plotly.js` 載入成功。瀏覽器可快取一天。
- **翻譯**　修改 [django.po](alcpt/locale/zh/LC_MESSAGES/django.po) 後跑 `python manage.py compilemessages -l zh --ignore=.venv`。專案也追蹤編譯後的 `django.mo`。用 `/zh/about` 和 `/en-us/about` 分別檢查。
- **權限**　用一般受測者和管理員分別驗證畫面與送出操作。修改考試時，另測截止時間、重複交卷和成績是否只算一次。

提交前在本機跑以下檢查。帳號、社群和公告測試在 [tests.py](alcpt/tests.py)，排考、題庫與計分在 [test_exam_workflows.py](alcpt/test_exam_workflows.py)，匯入匯出、回報、成就、表單、登入續期與備份在 [test_maintenance.py](alcpt/test_maintenance.py)。[test_cleanup.py](alcpt/test_cleanup.py) 涵蓋選項順序、重送與同時交卷、檢討頁查詢次數、題庫搜尋、群組封存和靜態檔。SQLite 會略過需要資料列鎖定的同時交卷測試，請用本機 MySQL 執行 `python manage.py test alcpt.test_cleanup` 驗證。[test_stability.py](alcpt/test_stability.py) 檢查登入限制、稽核、檔案讀取和成績排序。只查信件連結時可先跑 `python manage.py test alcpt.tests.EmailTokenTests`。

```bash
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test alcpt
git diff --check
git status --short
```

測試結果看最後的 `OK` 或 `FAILED`。確認差異後用 `git add 檔名` 逐一加入，再看 `git diff --cached`。提交說明寫清楚重現步驟、修正結果和測過哪些角色。不要把 `.env`、`credentials.csv`、匯出的 SQL、備份、個人照片、學生名冊或成績一起提交。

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

> **需要舊題庫時**，向移交人索取可供開發的去識別化資料和相符的聽力音檔。歷史檔 `Dump20241223.sql` 同時包含 `mysql` 系統庫與 `alcpt`，不要把整份檔案直接灌進現用伺服器。還原演練請用獨立環境，先核對資料庫名稱、備份日期和遷移紀錄，再套用後續遷移。空白建站不需要這個檔案。

## 疑難排解

| 現象 | 先做什麼 |
| --- | --- |
| 找不到 `manage.py` 或 `django` | 用 `pwd`、`ls manage.py` 核對位置，再跑 `source .venv/bin/activate` 和 `python -m pip check`。不要直接沿用另一台電腦的 `.venv` |
| `mysqlclient` 安裝失敗 | 執行 `pkg-config --modversion mysqlclient`。macOS 重新執行安裝段的 `export`，Ubuntu 確認有 `libmysqlclient-dev`、`python3-dev` 和 `build-essential`，再安裝套件 |
| 找不到 `msgfmt` | 確認已安裝 `gettext`。macOS 在同一個視窗執行 `export PATH="$(brew --prefix gettext)/bin:$PATH"` |
| `8000` 已被占用 | 改用 `python manage.py runserver 8080`，同步改 `SITE_URL=http://127.0.0.1:8080` 並重啟。虛擬機使用者先在虛擬機內開瀏覽器 |
| 被轉去 HTTPS、登入後又被登出、CSRF 錯誤 | 對照本機 `.env` 的 HTTPS、Cookie 和主機設定，確認沒有重複欄位，重啟後固定使用同一網址。也檢查同一帳號是否已在別處登入 |
| `/health` 正常，首頁卻出錯 | 核對資料庫目標和 `python manage.py showmigrations alcpt`。若有未套用的遷移，在確認過的開發庫執行 `migrate`。缺 `alcpt_cache` 再跑 `createcachetable` |
| MySQL 連線失敗、拒絕登入或無法建測試庫 | 先用 `mysql -h 127.0.0.1 -u alcptdev -p alcptdev` 測試連線，再核對 `DB_PORT`、密碼與 `test_alcptdev` 的權限 |
| 卡在信箱驗證，終端機沒收到信 | 確認 B 還在執行，`EMAIL_HOST` 是 `127.0.0.1`，連接埠為 `8025`，TLS 關閉。本機不要設定 `RENDER` 或 Gmail API 憑證。驗證頁會拒絕 `console`、`dummy` 與 `locmem` 寄信模式 |
| MFA 驗證失敗 | 檢查手機時間是否自動同步，等下一組碼。預設在 15 分鐘計數期間內失敗 5 次會暫停驗證。已綁定者也可使用未用過的備用碼 |
| 學生註冊無法選系別或中隊 | 用本機管理員進「單位管理」建立資料。只要試作答，可先用訪客 |
| 樣式不更新、聽力沒有聲音 | 用 `findstatic` 查 CSS／JS 來源並重新整理。聽力要比對 `Question.q_file` 和 `media/question_files/` 或物件儲存，`collectstatic` 不處理上傳檔 |

## 正式站維護

Render 與 TiDB 的更新步驟見[部署與回復](docs/116-1-rollout.md)。切換程式版本前，確認 `alcpt` 的 `0031` 和 `axes` 的資料表已套用，並核對登入限制及稽核開關。舊版 Git 曾追蹤部分備份和上傳檔，更新前請先將要保留的檔案另存到專案以外的受限位置。

### 每次更新

1. 跟負責人確認部署平台、實際分支、目前的 commit、排考時段和可維護時間。先在測試環境以相同資料庫引擎演練。
2. **先備份資料庫與上傳檔**，記下備份位置、上一個可用版本與還原方式。若遷移會改資料，先在獨立資料庫確認備份能還原。
3. 部署指定版本、安裝 [套件清單](alcpt-pip-requirement.txt)，在部署環境檢查設定和遷移計畫。

   ```bash
   python manage.py check --deploy
   python manage.py migrate --plan
   ```

4. 確認部署警告已經處理，遷移內容符合預期後，套用更新並收集靜態檔。

   ```bash
   python manage.py migrate
   python manage.py createcachetable
   python manage.py collectstatic --noinput
   ```

5. 依平台流程重啟服務。用正式網域依序驗收 `/health`、首頁、登入、驗證、公告、靜態檔和聽力音檔，再以指定測試帳號檢查練習與成績。
6. 若驗收失敗，記下錯誤、時間與版本，先停止後續發布。確認前一版能讀取目前的資料表後再回退程式。若資料結構不相容，依演練過的還原步驟處理，避免覆蓋更新後新增的作答紀錄。

<details>
<summary>部署環境變數與檔案位置</summary>

正式值由部署環境管理。設定來源看 [settings.py](Online_Exam/settings.py)，[.env.example](.env.example) 未列出所有雲端選項。

| 用途 | 交接時要核對的值 |
| --- | --- |
| 網站 | `DJANGO_DEBUG=False`、獨立的 `DJANGO_SECRET_KEY`、`DJANGO_ALLOWED_HOSTS` 填網域並以逗號分隔。`SITE_URL` 填含 `https://` 的正式網址，留空時會取 `RENDER_EXTERNAL_URL`，再退回本機網址 |
| 資料庫與快取 | `DB_ENGINE`、`DB_NAME`、`DB_USER`、`DB_PASSWORD`、`DB_HOST`、`DB_PORT`。`CACHE_TABLE` 預設為 `alcpt_cache` |
| HTTPS 與登入 | 核對 `DJANGO_SESSION_COOKIE_SECURE`、`DJANGO_CSRF_COOKIE_SECURE`、`DJANGO_SECURE_SSL_REDIRECT` 與 `DJANGO_SECURE_HSTS_SECONDS`。確認反向代理的 HTTPS 轉送設定，避免重導迴圈。`DJANGO_SESSION_COOKIE_AGE` 預設 1800 秒。`DJANGO_SESSION_SAVE_EVERY_REQUEST=True` 時，一般操作會續期，聊天輪詢、自動已讀與頭像載入不會續期 |
| MFA | `MFA_SETUP_TIMEOUT_SECONDS` 和 `MFA_CHALLENGE_TIMEOUT_SECONDS` 預設各 600 秒，`MFA_MAX_VERIFY_ATTEMPTS` 預設 5，`MFA_VERIFY_LOCKOUT_SECONDS` 預設 900 秒 |
| 上傳檔 | 預設存 `media/`。若使用 Render，確認重新部署後仍能讀到原有頭像與音檔。S3 相容儲存須備齊 `MEDIA_S3_BUCKET`、`MEDIA_S3_ENDPOINT`、`MEDIA_S3_ACCESS_KEY`、`MEDIA_S3_SECRET_KEY`，另可設 `MEDIA_S3_REGION`。四項齊全時預設啟用，也可用 `MEDIA_S3_ENABLED` 控制 |
| 靜態檔 | `static/` 和各 app 的靜態檔收集至 `staticfiles/`，可由 WhiteNoise 或 nginx 提供 |
| 成績 PDF | [匯出程式](alcpt/score_exports.py) 使用 `reportlab`。可將 `PDF_CJK_FONT` 設為主機上可讀、允許嵌入的繁體中文 TrueType 字型檔路徑。找不到本機字型時會使用 `MSung-Light`，顯示效果取決於閱讀器。上線前下載含中文姓名的範本檢查 |

</details>

<details>
<summary>寄信服務、公告與統一寄信</summary>

- **Gmail API**　設定 `RENDER=True` 或填入任一 Gmail API 欄位就會啟用。須備齊 `GMAIL_CLIENT_ID`、`GMAIL_CLIENT_SECRET`、`GMAIL_REFRESH_TOKEN`，並確認授權帳號與 [settings.py](Online_Exam/settings.py) 中的 `GMAIL_SENDER` 相符。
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
python manage.py showmigrations alcpt
```

如果舊電腦能用、新電腦卻出錯，先確認交接版本是否包含下列功能，再逐項比對相關檔案。只有舊電腦上出現的 `??` 檔案不會隨 `git clone` 下載。

| 交接的功能 | 容易漏掉的檔案 | 漏掉時可能看到的現象 |
| --- | --- | --- |
| 群組與班級聊天室 | `alcpt/migrations/0028_group_chat.py` | 程式有 `ChatRoom`，但資料庫缺少聊天室資料表 |
| 強制信箱驗證 | `templates/registration/verify_required.html` | 新帳號完成 MFA 後出現 `TemplateNotFound` |
| 個人圖片裁切 | `static/javascript/profile-crop.js`、`static/css/registration/image-crop.css` | 編輯個人資料時裁切視窗沒反應或版面異常 |

### 雙方一起驗收

- [ ] **版本**　記下交接日期、負責人、Git 分支、提交編號、正式站實際版本與最後套用的遷移。確認這次要移交的新檔案和遷移已加入版本控制，接手者能從乾淨的目錄啟動。
- [ ] **權限**　接手者用自己的帳號確認能存取程式庫、部署平台、網域、資料庫、寄信服務與檔案儲存。確認管理權移交後，依團隊流程調整離任者權限。
- [ ] **資料**　記錄題庫與音檔來源、最近成功備份時間、備份存放位置、還原演練結果和出錯時的聯絡人。
- [ ] **驗收**　接手者獨立完成註冊、MFA、信箱驗證和 10 題閱讀練習。再用測試環境示範送審、組卷、排考、交卷與查分。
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

- [系統操作手冊 PDF](static/document/ALCPT-Operation-Manual.pdf) · [歷屆系統文件](static/document/) · [GitHub Wiki](https://github.com/i-MaxYuan/ALCPT/wiki)
- [116 版功能與更改需求](修改內容新增補包/ALCPT116功能與更改需求整合報告.md) · [架構摘要](修改內容新增補包/ALCPT116視覺化摘要.md)
- [資安風險報告](修改內容新增補包/ALCPT116資安風險報告.md) · [Email 系統修復計畫](修改內容新增補包/ALCPT116Email系統修復計畫.md)

歷屆報告保留了當時的問題與設計背景。判斷某項功能是否已完成，請對照目前分支、[測試](alcpt/tests.py)和正式站的部署版本。
