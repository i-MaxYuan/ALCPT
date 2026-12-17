# ALCPT116 資安風險報告

> 專案：ALCPT 線上英語文能力測驗系統（分支 `116-1`，Django 5.2.9 ＋ MySQL）
> 報告日期：2026-12-07
> 檢查方式：程式碼静态審計（全部 60 支 .py／107 支模板＋`settings.py`／nginx／uwsgi 設定檔）＋本機實測（`manage.py check`／`manage.py test`）＋版控與目錄盤點。風險類別以 OWASP Top 10 (2021) 對標。
> 限制：未做動態滲透測試；正式機實際 nginx／TLS 終止設定可能與 repo 範本不同；媒體檔 416 個內容未逐一閱讀。「已被 Git 追蹤」≠「內容已外洩」，程式碼確認漏洞存在（「可利用」）≠ 正式環境已遭利用；涉及外部曝險的條目均已標注確認方式。
> 2026-12-07 複核修訂：经第二輪原始碼複核，S4 驗證碼重用路徑不成立已刪除、S5 攻擊條件改寫為 CSRF 式誘騙、S15 匯出欄位更正、S20 授權建議改分階段，並補入 S21（初始密碼＝reg_id，對應整合報告 P0-10）。
> 與《整合報告》的關係：本報告為**資安視角重新分級**，高風險項多對應整合報告既有 P0/P1/P2/P3 編號（末節附對照表），並新增 8 項資安专项检查才浮現的發現（S6、S9 上傳部分、S12-S15、S18-S20 等）。

---

## 一、整體評估

| 嚴重度 | 數量 | 概述 |
|---|---|---|
| 🔴 高 | 6 | 帳號接管（重設密碼無 token）、功能級授權全站缺口（含匿名刪帳號）、答案卷越權讀寫、登入無帳號級限流、帳號恢復流程可被利用/破壞、初始密碼＝reg_id 且首次登入未強制改密（S21） |
| 🟠 中 | 8 | 密碼強度無政策、考試時限純前端、GET 改狀態、儲存型 XSS 與上傳未驗證、敏感資料曝險（版控媒體/dump/帳密、公開名單）、TOTP 明碼、例外訊息外顯、部署層信任邊界 |
| 🟡 低 | 7 | DoS 面、CSV 注入、併發競態、open redirect、SECRET_KEY 長度、依賴治理、DB 帳號權限 |

**結論**：本系統最核心的資安問題不是單點漏洞，而是**「身分＝已登入」被当成了「有權限」**——多數寫入操作只檢查 GET 的權限、POST 完全放行，加上帳號恢復管線（重設連結、Email 驗證碼）採可預測的 base64 而非簽名 token，使「接管任意帳號」在**未認證**狀態下即成立（「破壞」路徑則以 CSRF 式誘騙對已登入者生效，見 S5）。加上**初始密碼＝reg_id 且首次登入不強制改密（S21）**，等於所有管理員建立的帳號在第一道防線就是可猜測憑證。MFA 家族本身實作品質佳（雜湊儲存、secrets 產生、驗證碼一次性、session 輪換正確），但限流在多行程部署下失效、登入端無帳號級鎖，抵銷了對抗暴力的設計立意。

---

## 二、高風險發現（🔴）

### S1｜重設密碼連結無一次性 token → 任意帳號接管（A07 認證失效／A01 授權）
- **證據**：連結＝`SITE_URL + "/accounts/password/reset/" + base64(reg_id)`（`alcpt/email.py:47-59`）；`reset_password` 視角**無需登入、無效期、非一次性**，任何人 POST 新密碼至該 URL 即改密（`alcpt/registration.py:653-681`）。已人工覆核原始碼。
- **影響**：reg_id 為員工/學號制、可枚舉；攻擊者**不需要拿到信**，直接構造 `base64(reg_id)` 即可把任何使用者（含管理員）密碼改掉→完整接管。改密會撤銷信任裝置（`registration.py:677`），對原使用者屬可偵測，但資料 already 可被讀取／成績可被竄改（配合 S2）。
- **攻擊情境**：匿名攻擊者對 reg_id 區間逐一 POST `/accounts/password/reset/<b64>` → 批量接管 → 於 viewer/成績頁竄改或蒐集個資。
- **建議**：改用 `default_token_generator`（uidb64＋簽名、24 小時、比對後失效）；成功重設後以 `login` signal 通知原信箱（一併解整合報告 🚧「新裝置/變更通知」）。

### S2｜功能級授權全站缺口：POST 不驗權、敏感操作可匿名（A01 授權失效）
- **證據**：類別視圖普遍 `@method_decorator(permission_check(...), name='get')`——只守 GET：`exam.py:79,433,498,558`、`question.py:546,697,805`、`group.py:77,136`、`system.py:1375`（ReportReply.post 且引用未定義 `permission`）、`proclamation.py:13,24,42,116-133`、`testee.py:1167`。函式層：**`user_del` 完全無裝飾器**（`system.py:758-789`，匿名 GET 即刪使用者，已覆核）；`ExamScoreDetail` 連 GET 都無權限（`viewer.py:287`）；word_library 四 view、LeaderBoard、`/email_setting` 無登入檢查。
- **影響**：任何登入者（甚至構造 POST 的匿名者）可建立/刪除考試與試卷、改題、回覆任意回報、刪他人通知、看任何人成績明細；**匿名者可刪除任何帳號（含管理員）→資料毀滅**。
- **建議**：裝飾器統一 `name='dispatch'`；`user_del` 改 POST＋SystemManager；viewer/testee 公開頁補 `login_required`／角色權限。

### S3｜答案卷與作答的越權讀寫（IDOR）（A01）
- **證據**：`ViewAnswersheetContent` 只 `AnswerSheet.objects.get(id=answersheet_id)`，从不驗 `answersheet.user == request.user`（`alcpt/testee.py:685-706`）；`AnsweringView.post` 對 `Answer.objects.get(id=answer_id)` 無歸屬檢查（GET 有、POST 沒有，`testee.py:1210-1236`）。
- **影響**：改 URL 即可讀**任何人**的答案卷（含正解、作答、討論串）；跨使用者 POST 可**篡改他人答案**。考試系統的成绩可信度直接受損。
- **建議**：兩處補 owner／`answer_sheet` 歸屬檢查（一行級修正）。

### S4｜登入與 MFA 的暴力破解防護缺口（A07）
- **證據**：(a) MFA 失敗限流用預設 **LocMemCache**（settings 全檔無 `CACHES`）× uwsgi `processes=12`（`ALCPT_uwsgi.ini`）→計數各行程獨立、重啟歸零；(b) IP 直接信任 `HTTP_X_FORWARDED_FOR`（`registration.py:248-251`）且 nginx 範本未設 `proxy_set_header`→每請求換標頭即繞過；(c) **一般登入無帳號級鎖**，僅靠圖形驗證碼。經核對本機安裝的 django-simple-captcha 0.6.3 源碼（`captcha/validators.py`：`captcha_validate` 成功時 `CaptchaStore...delete()`），**驗證碼在驗證成功時即刪除記錄、一次性不可重用**——原報告「一組已解驗證碼可於 5 分鐘窗內重複使用」的攻擊路徑**不成立，已刪除**；剩餘暴露面為「無帳號級鎖，自動化攻擊者以每次嘗試解一碼（OCR）的節奏可持续嘗試」；(d) `forget_password` 無驗證碼/限流（`registration.py:718-731`）。
- **影響**：「失敗 5 次鎖 15 分鐘」在實際部署下可試 5×12 次以上且鎖不住；(d) 可對「reg_id＋email」配對進行列舉與信件轟炸；登入側無帳號鎖，防護完全仰賴驗證碼的 OCR 成本。
- **建議**：MFA 限流改共享快取（Redis）或 DB 計數；只信任受控 proxy 附加的 XFF；**登入端補帳號級限流**（Django 4.2+ `django.contrib.auth.views` 的失敗延遲，或 cache 鎖定）。

### S5｜帳號恢復管線設計弱：可預測、可清除、會 404（A07／A05）
- **證據**：Email 驗證碼＝**base64(email)**（確定性、可逆、無效期、非一次性，`email.py:22-32`）；`/email_verification`（`registration.py:684`，有 `@login_required`）**未限 HTTP 方法**，GET 即把 `user.email` 清空＋`email_is_verified=False`（`registration.py:685-689`）→ **條件修正**：驗證視圖有 `login_required`，故**不是**匿名者可直接清任意人信箱；實際攻擊是**誘使已登入使用者**對該 URL 發出跨站 GET（如 `<img>`），清掉**其自己**的信箱（阻斷其後重設/通知），屬 CSRF 式誘騙；email 在送出驗證信前已寫入（「先驗證後生效」語意不存在）；`urls.py:163,194` regex 缺 `+` `/`→多數信件連結 404（功能＋信任雙輸）。
- **影響**：攻擊者可（i）預測他人驗證碼（base64 可逆）；（ii）以 CSRF 式圖片請求讓**自願登入的受害者**失去信箱，搭配 S1 形成接管後去軌（victim 難以自救）。
- **建議**：`@require_POST`＋隨機簽名 token（同 S1 方案）；驗證通過才套用新 email。

### S21｜初始密碼＝reg_id、首次登入未強制改密（A07 弱憑證／常用憑證）【第二輪補入，對應整合報告 P0-10】
- **證據**：管理員建帳時**直接以 reg_id 作初始密碼**——單筆建立 `User.objects.create_user(reg_id=reg_id, ..., password=reg_id)`（`system.py:285,316`）、Excel 批次匯入同模式 `password=user[0]`（`system.py:455`）。首次登入流程（`complete_login`，`registration.py:136-152`）僅提示「Fist login, please edit your data」導向**編輯個人資料頁**，**沒有強制設定新密碼的步驟**；使用者可永遠維持「密碼＝自己的學號/員工號」。
- **影響**：reg_id 為校內可推格式（學號制）→ 對未自行改密的帳號，攻擊者「知道帳號＝知道密碼」；且因無首次改密要求，弱憑證會**永久存留**。對已登入後的攻擊面見 S2/S3（越權讀成績、改答卷）；搭配 MFA 後攻擊者若先用 reg_id 密碼登入，還能**搶先綁定自己的 TOTP**，讓正規使用者後續登入時才察覺異常。
- **攻擊情境**：批次註冊年度學號 → 逐一试 `密碼=reg_id` 登入（驗證碼每次重取即可，無帳號鎖，見 S4）→ 取得大量帳號存取權。
- **建議**：建帳改隨機一次性啟用憑證（或讓使用者自行設定）；首次登入流程加入「必須設定新密碼」步驟（與既有 MFA 綁定牆併入同一強制流程）；對既有帳號安排一次性重設；並與 S6（`AUTH_PASSWORD_VALIDATORS`）同步上線，避免新密碼仍是弱密碼。

---

## 三、中風險發現（🟠）

### S6｜無密碼強度政策（A07）【資安专项检查新增】
- `settings.py` **無 `AUTH_PASSWORD_VALIDATORS`**；註冊只驗「必填＋兩欄一致」（`registration.py:62-70`）→`123456` 可通過。MFA 已部分抵銷（登入仍需 TOTP），但 MFA 可被停用的過渡期、與 S1 接管後「設定頁內改密碼」仍需 MFA 碼，整體風險降為中。
- **建議**：掛 Django 內建 `MinimumLengthValidator`＋CommonPasswordValidator（零相依）。

### S7｜考試時限與交卷正確性由客户端決定（A05 安全設計錯誤）
- 倒數純 JS（`answering.html:144-192`）；`AnsweringView.post`／`SubmitAnswersheet` 不驗 `exam.finish_time`／`is_finished`（`testee.py:1210-1236,1367-1419`）→可超時作答、可重複提交刷分並重發獎章 signal（並污染題目難度統計，`testmanager.py:134-137`）。對「測驗系統」而言這是**成績公信力**問題。
- **建議**：server 端 deadline＋冪等護欄（`is_finished` 先擋）。

### S8｜GET 改狀態（偽 CSRF 面）（A01）【資安专项检查彙整】
- 多個寫入掛在 GET：`SubmitAnswersheet`/`Settle`（交卷計分，`testee.py:1367,1453`）、`question_submit`（送審，`question.py:526`）、單位刪除（`system.py:914-926`）、`StartExam`（翻 is_started，`testee.py:1062`）、公告明細 GET 標已讀。POST 表單本身 CSRF 完好（全案無 `csrf_exempt`、`CsrfViewMiddleware` 116 已恢復、JS fetch 有帶 `X-CSRFToken`），但 GET 寫入讓「點到連結/預拉取」即觸發狀態變化，且使 S2 的匿名缺口更易被利用（GET 不需构造）。
- **建議**：寫入動作改 POST＋CSRF；至少 `require_POST`。

### S9｜儲存型 XSS 兩條路徑＋無 CSP（A03）
- **路徑一（已確認）**：`{{ report.supplement_note|safe|summary(44) }}` 對使用者輸入開 `|safe`（`templates/registration/report_list.html:45`）——全站 autoescape 下的唯一繞過點，回報補充說明欄可存 HTML/JS。
- **路徑二（上傳未驗證，专项检查新增）**：頭像與獎章圖上傳**無副檔名/MIME/內容校驗**（`registration.py:501`→`update_user` 直接賦存；`system.py:62` trophy 同）；`ImageField` 直接賦值不觸發表單層圖片驗證，副檔名保留→上傳 `.svg`/`.html` 經 nginx `/media` 直出（依副檔名給 `image/svg+xml`/`text/html` content-type）→**同網域儲存型 XSS**（題目音檔反而安全：固定存 `question_{id}.mp3`，`managerfuncs/system.py:8-9`）。全站無 CSP 缓解。
- **建議**：移除 `|safe`；上傳端白名單（jpg/png/gif/webp）＋`(?:ImageField).validate` 或 Pillow 重 Encoding 去活性；nginx media 加 `X-Content-Type-Options: nosniff` 與必要時 `Content-Disposition`；評估 `django-csp`。

### S10｜敏感資料曝險盤點（A02 加密錯誤／A01）
| 曝險物 | 狀態 | 備註 |
|---|---|---|
| `credentials.csv`（GitHub 明碼帳密） | **已進版控歷史**（已確認） | 需**輪替密碼**而非僅移除檔案（整合報告 P3-1） |
| `Dump20241223.sql`＋`backup_files/` 19 份＋media 內 1 份 `.dump` | 已進版控（已確認） | dump 內容含全站使用者資料（姓名/Email/成績），**未逐檔開封驗證**；含未來 TOTP secret 欄（見 S11） |
| `media/photos/` 55 檔（頭像）＋`question_files/` 358 檔 | 已被 Git 追蹤（已確認）；`/media` nginx 直出**無存取限制**（範本如此，正式機待核） | 照片是否個資、題目檔是否應公開**須按內容與部署權限判定**（整合報告 P3-2） |
| `/reg_online_list` 完全公開 | 程式碼已確認 | 匿名可看全站 `reg_id`＋姓名＋上線狀態（`reg_online_list.html:24-31`）→名單外洩＋可偵測管理員在線 |
| `view_report_detail`／`ViewProfile` 等管理頁 | 有權限 ✅ | 無問題，列為已控管 |
- **建議**：版控去留＋歷史清理（或接受並輪替）；`/media` 加 auth_request 或至少 robots／访问日誌；reg_online_list 加登入門檻。

### S11｜TOTP secret 明碼於資料庫，且隨 dump 擴散（A02）
- `mfa_totp_secret = CharField(64)` 明文（`models.py:102`，無加密套件）；任何能讀 DB／備份檔者等於**繞過所有人之 MFA**（搭配 S1 即可完整接管）。每分鐘自動備份（整合報告 P3-4）會讓含 secret 的 dump 以「每分鐘」速度累積。
- **建議**：`simple-crypt`/Fernet 欄位加密（原 🚧 項，建議升級排程）；備份檔存放處納入存取控制清單。

### S12｜例外訊息外顯（A02 資訊洩露）【資安专项检查新增】
- middleware 把非 BaseError 例外轉 302＋`"Internal server error: {repr}"` 以 message 顯示給使用者（`alcpt/middleware.py:71-86`）；專案大量 500 路徑（整合報告列的 TypeError/NameError 群）在 DEBUG=False 下 Django 預設 500 頁不顯堆疊（OK），但自製訊息會帶出**類別/屬性名等結構資訊**。屬低強度洩漏，建議 DEBUG 才顯示 repr。

### S13｜部署層信任邊界（A05）【資安专项检查新增】
- **uwsgi `chmod-socket = 666`**（`ALCPT_uwsgi.ini` 末行）：UNIX socket 全主機可寫→同機任何本地帳號可連線偽造/竊聽請求回應（共享主機時為實質風險）。建議 `660`＋同團。
- **nginx 範本**（`ALCPT_nginx.conf`，正式機以實際為準）：僅 `listen 8000` HTTP、無 TLS/HTTP2 server 區塊、無 `server_tokens off`、無安全 response headers；`/media`、`/static` alias 直出無限制；另第 23 行有一個游離 `<` 字元（直接 nginx -t 會語法錯誤，屬設定範本衛生問題）。
- **HTTPS/SECURE_* 全靠 `.env` 開關**：預設關（整合報告第十二節）→正式機若漏設，Cookie/HSTS 全裸走 HTTP；建議把「正式機 `.env` 必填清單」列入部署檢查表（含 `DJANGO_ALLOWED_HOSTS`，漏設會全站 400 屬可用性風險）。

---

## 四、低風險發現（🟡）

| # | 發現 | 證據 | 建議 |
|---|---|---|---|
| S14 | DoS 面：nginx `client_max_body_size 75M`＋匯入 `file.read()` 全量進記憶體的 xlrd 解析、無行數上限（`question.py:699`）；每分鐘備份吃磁碟（P3-4） | 同左 | 匯入限行數/檔案大小檢查；備份降頻 |
| S15 | CSV 公式注入：匯出欄位實為**考試名稱／平均分／人數／起止時間（不含姓名）**（`viewer.py:146-158`），名稱欄若以 `= + - @` 開頭，在 Excel 開啟時會當公式執行；不可信輸入面來自「目前任何登入者可經 POST 建立/編輯考試命名」（P0-4 授權缺口連帶），修補授權後風險隨之收斂 | 同左 | 對 `= + - @` 開頭值加前綴 `'`；名稱欄輸入端限制或由可信角色設定 |
| S16 | 併發競態：備用碼耗用非原子（雙花）、attempt 計數 get/set、註冊 exists→create；TOTP 90 秒內同碼可重放（`mfa.py:81-94`；`registration.py:71-77,270,285`） | 同左 | `select_for_update`／`cache.incr`／記 last_used_step（整合報告 P2-10/11） |
| S17 | Open redirect：`next` 參數未過濾即 redirect（`registration.py:159,197,277`） | 同左 | `url_has_allowed_host_and_scheme()` |
| S18 | SECRET_KEY 強度：本機 `.env` 僅 17 字元（長度已實測）；DEBUG 模式內建 unsafe 開發鑰 | `settings.py:50-54` | 正式機 ≥50 字元隨機值 |
| S19 | 依賴治理：無 `requirements.txt` 慣例檔名／無掃描流程；殭屍依賴（channels、dash 系）擴大 surface（**plotly 本體在用勿刪**）；其餘套件版本皆新（Django 5.2.9/Pillow 12/pandas 3），已知 CVE 曝險低（靜態判斷，未跑掃描） | `alcpt-pip-requirement.txt` | 建立 `pip-audit`/Dependabot；移除殭屍依賴（P3-5） |
| S20 | DB 最小權限：`.env.example` 慣例 `DB_USER=root`（本機 .env 未外顯值，未判定實際）。**建議修正：專案執行期有刪除需求**（`user_del`、公告/試卷刪除等），DDL 屬部署/遷移期，**不可一刀切排除 DELETE** | `.env.example` | **分階段設計**：執行期帳號給 SELECT/INSERT/UPDATE/DELETE（必要 DML，不含 DDL）；部署/遷移期另用具 DDL 的短時帳號；備份用唯讀帳號 |

---

## 五、已落實的良好實務（正面清單，查核通過）

- **無 raw SQL／注入面歸零**：全案無 `.raw()`/`RawSQL`/`connection.cursor`/`.extra()`，查詢全參數化。
- **無命令/反序列化風險**：無 `os.system`/`subprocess`/`pickle`/`eval`/`exec` 使用（實測 grep 零命中）。
- **CSRF 中間件 116 版已恢復**（與 115 版 diff 確認）；全案無 `csrf_exempt`；模板表單與 JS fetch 均有帶 token。
- **密碼與備用碼雜湊正確**：Django PBKDF2（`set_password`/`make_password`）；備用碼 10 字元 32 字母表≈50 bits 熵、`secrets` 產生、信任裝置 selector:token（18B/32B）＋token 存 hash。
- **Session 安全**：登入成功 `cycle_key` 防固定化；cookie httponly、SameSite=Lax（Django 5 預設）、`SESSION_COOKIE_SECURE=not DEBUG`（正式預設開）。
- **圖形驗證碼為一次性**：驗證成功即刪除 CaptchaStore 記錄（本機安裝套件源碼核對），已解碼不可重用（本輪複核確認為正面項目）。
- **全站 MFA 強制牆立意完整**（含 admin、註冊即綁、改密撤裝置、停用重驗）——待 S1-S4 級修正後即為同規模系統中的高標。
- 題目音檔固定副檔名儲存（mp3），上傳路徑中相對最安全的一條。

---

## 六、與《整合報告》編號對照

| 資安編號 | 整合報告對應 |
|---|---|
| S1 | P0-1、2.2#21-22 |
| S2 | P0-4（含 user_del、ExamScoreDetail、word_library） |
| S3 | P0-5 |
| S4 | P0-7（MFA 限流部分）＋新增（登入無帳號級鎖、forget 無限流）；**「captcha hashkey 重用」經複核不成立已刪除** |
| S5 | P0-8、P2-9、2.2#21（攻擊條件已修正為 CSRF 式誘騙） |
| S6 | 新增（本報告首見） |
| S7 | P0-6、P1-2 |
| S8 | 新增彙整（question_submit GET、單位刪除 GET=P2-15 等） |
| S9 | P2-6（路徑一）＋上傳未驗證（新增） |
| S10 | P3-1、P3-2、P2-5 |
| S11 | 🚧 TOTP 加密＋P3-4 連動 |
| S12 | 新增（第十二節例外處理保留意見的資安化） |
| S13 | 新增（P3-7 部分；uwsgi socket/nginx 細節為新發現） |
| S14-S20 | P3-4/P3-5/P3-7、P2-9/P2-10/P2-11 對應＋S15/S18/S20 新增 |
| S21 | **P0-10**（初始密碼＝reg_id、首次登入未強制改密） |

## 七、修復優先序（資安視角）

1. **本週內（阻斷接管與毀滅）**：S1 token 化 → S2 `dispatch`＋`user_del` → S3 IDOR → S5 require_POST＋隨機碼。皆為小範圍修改，合併約 1-2 天＋測試。
2. **下個部署前**：S4（Redis 限流/XFF/**登入帳號級鎖**）、S6（密碼驗證器）、**S21（隨機初始憑證＋首次強制改密，與 S6 同步）**、S7（server 端交卷護欄）、S13（正式機 env 檢查表＋socket 660＋nginx 修正）。
3. **排入近期迭代**：S8（GET→POST）、S9（去 `|safe`＋上傳白名單＋nosniff）、S10（版控清理＋**輪替 credentials 密碼**）、S11（secret 欄位加密）。
4. **常態治理**：S14-S20＋依賴掃描、備份存放存取控制、每季重跑本清單。

> 建議本報告與《整合報告》第十五節併用：整合報告負責「全部要改什麼」，本報告負責「從攻擊者角度先改什麼」。
