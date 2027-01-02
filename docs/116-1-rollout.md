# 116-1 部署與回復

本版需套用到 `alcpt.0033_alter_student_grade`。`0032` 保存作答時的題目與選項，`0033` 調整新學生的預設年班。升級前先備份資料庫、聽力音檔與圖片，核對 R2 的原始路徑。Git 停止追蹤舊備份、憑證檔和使用者圖片，不會自動將舊檔傳到 R2。更新舊工作目錄前，先將要保留的檔案備份到版本庫外，另行確認舊憑證已撤銷。

> **避免將已升級的資料庫指定回 `0031`。** 回退 `0032` 會移除保存題目版本的資料表。回復服務前，先分開判斷程式與資料庫需要採取的動作。

## 本機檢查

使用乾淨的虛擬環境，在專案根目錄執行下列指令。測試使用 SQLite 記憶體資料庫及模擬郵件。

```sh
python -m pip install -r requirements-dev.txt
python -m ruff check alcpt Online_Exam gunicorn.conf.py
python -m pytest -q -rs
node --test tests/exam-ui.test.cjs
python manage.py makemigrations --check --dry-run --settings=Online_Exam.test_settings
```

前端測試需要支援 `node --test` 的 Node.js。最後的遷移檢查應顯示 `No changes detected`。如有其他結果，請參考[測試結果判讀](../README.md#執行自動測試)，核對模型與遷移檔是否為同一版。

## Render 與 TiDB

檔案目錄、歷史備份與失效音檔見[專案檔案檢查](project-files.md)。正式站的密碼與金鑰請填在 Render Environment。[環境變數範例](../.env.example) 只列出欄位與示例。

| 項目 | 本專案的設定 |
| --- | --- |
| Render 建置指令 | `python -m pip install -r alcpt-pip-requirement.txt && python manage.py collectstatic --noinput` |
| Render 啟動指令 | `python -m gunicorn Online_Exam.wsgi:application --bind 0.0.0.0:$PORT` |
| 健康檢查 | `/health` 只確認網站有回應。另行檢查資料庫、寄信及上傳檔 |
| 網址 | 自訂網域請設 `DJANGO_ALLOWED_HOSTS` 與 HTTPS 的 `SITE_URL`。Render 提供的主機名稱會加入允許清單，未指定 `SITE_URL` 時使用 `RENDER_EXTERNAL_URL` |
| TiDB | 指定 `DB_ENGINE=mysql.connector.django`，依連線資訊填入 `DB_HOST`、`DB_PORT`、`DB_USER`、`DB_PASSWORD`、`DB_NAME`。將 `DB_SSL_CA` 設為服務內實際存在的 CA 檔案路徑，以驗證憑證及主機名稱 |
| Cloudflare R2 | 設定 `MEDIA_S3_ENABLED=True`、`MEDIA_S3_BUCKET`、`MEDIA_S3_ENDPOINT`、`MEDIA_S3_ACCESS_KEY`、`MEDIA_S3_SECRET_KEY` 和 `MEDIA_S3_REGION=auto`。使用 R2 提供的 S3 端點，儲存桶名稱另填。既有檔案要保留資料庫中的相對路徑 |

上述建置指令不會遷移資料庫。空站與跨版升級都要先完成下節的完整遷移。啟動時請確認工作目錄含有 `manage.py` 和 [gunicorn.conf.py](../gunicorn.conf.py)，並在 Gunicorn 啟動前於程序環境提供小寫 `RENDER=true`。

Render 上的上傳功能需要 R2。啟用後，可執行 `python manage.py check_question_audio`，依資料庫中的聽力題檢查物件大小。每個不同路徑最多查一次，會產生儲存服務的讀取請求。指令不變更檔案或資料表。遇到權限或連線錯誤會停止，請先查明原因。

平台說明見 [Render 的 Django 部署](https://render.com/docs/deploy-django)、[Render 環境變數](https://render.com/docs/environment-variables)、[R2 的 S3 介面](https://developers.cloudflare.com/r2/api/s3/api/) 與 [TiDB 的 Connector/Python 設定](https://docs.pingcap.com/tidbcloud/dev-guide-sample-application-python-mysql-connector/)。

### 遷移既有資料庫

`0031_merge_audit_and_chat` 整合兩條遷移路徑，兩個 `0029` 都要保留。`0032_exam_attempt` 接在 `0031` 後方，既有答案卷不會回填題目版本或重算成績。較早的遷移可能會合併同一人重複的成就紀錄、封存無成員的私人群組及新增歷史紀錄表。封存保留訊息，回退遷移無法拆回已合併的成就。先在備份副本演練還原和升級，完成資料庫遷移再讓新版本接收流量。

使用 alcpt-pip-requirement.txt 安裝正式依賴。Render 平台設定 RENDER=true 時，兩項需新增資料表的功能預設關閉。首次上線時保持 ALCPT_AXES_ENABLED 和 ALCPT_AUDIT_ENABLED 為 false。使用已設定正式 TiDB 連線的環境，先確認目標與待執行的變更。若計畫出現非預期的回退或其他應用程式變更，先停下查明原因。

```sh
python manage.py showmigrations alcpt axes
python manage.py migrate --plan
```

確認計畫後執行。若有 TiDB 驅動相容性錯誤，先核對已建立資料表及遷移紀錄，避免直接重跑或跳過遷移。

```sh
python manage.py migrate
python manage.py createcachetable
python manage.py collectstatic --noinput
python manage.py showmigrations alcpt axes
python manage.py check
```

確認兩支 `0029`、`0030`、`0031`、`0032_exam_attempt`、`0033_alter_student_grade` 和 `axes` 的遷移均標示 `[X]`。`0033` 僅更新 Django 的遷移狀態，保留學生資料表和既有年班。新建學生且未填年班時，系統會依臺北日期計算當下的民國年。確認後再將下列項目填入 Render Environment 並重新部署。

```ini
ALCPT_AXES_ENABLED=true
ALCPT_AUDIT_ENABLED=true
```

同一帳號與來源 IP 連續失敗 5 次，暫停 15 分鐘。未額外信任代理轉送的 IP。歷史紀錄從啟用後的模型儲存開始，涵蓋帳號權限及驗證狀態、題目、選項、答案卷。批次更新和直接 SQL 不經一般 save 訊號，沒有完整異動歷程。未保存密碼、MFA 密鑰或信箱地址。限制歷史表的讀取權限，因其含題目和成績。

如需錯誤監控，在 Render 設定 SENTRY_DSN，留空時不啟用。只傳例外類型及程式位置，關閉追蹤和日誌。驗證信沿用現有 Gmail API 設定，批次寄信仍同步處理。寄送中止時先核對已寄件資料再重寄。

### 驗收與回復

1. **確認服務啟動。** Gunicorn 啟動時執行 [prepare_attempts](../alcpt/management/commands/prepare_attempts.py)。從 `0031` 可依序套用 `0032`、`0033`，從 `0032` 僅補 `0033`，已套用則直接通過。其他前置遷移或回退計畫會使啟動停止，請回頭核對完整計畫。檢查日誌中的 `Attempt schema ready` 和每個工作程序的 `Versioned attempt settlement enabled (30s)`。
2. **驗證使用流程。** 用測試帳號驗證登入、MFA、信箱連結、同分成績和頭貼。確認 R2 物件於重新部署後仍可讀取。另在測試站完成一次「選答 → 已儲存 → 離開 → 續答 → 交卷」，再用一份限時練習測試[背景結算](../README.md#逾時結算與排程)。未開始的卷、沒有版本的舊卷與已計分的卷都會被背景工作略過。
3. **遇到異常。** 記錄版本、時間、影響範圍與錯誤，暫停後續發布。`ALCPT_AXES_ENABLED`、`ALCPT_AUDIT_ENABLED` 和 `SENTRY_DSN` 分別控制登入限制、異動歷程和錯誤監控，無法關閉題目版本或逾時結算。回退程式前先驗證舊版能讀取目前資料，並確認進行中的作答與新增成績已妥善保留。涉及資料還原時使用已演練過的備份，重新核對資料庫與媒體檔。
