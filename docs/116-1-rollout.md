# 116-1 部署與回復

本版可從 alcpt 0028、0029_audit_and_choice_order 或 0030_choice_order_and_chat_archive 升級。先備份正式資料庫並確認 R2 有原始圖片。Git 停止追蹤舊備份、憑證檔和使用者圖片，不會自動將舊圖傳到 R2。在其他舊版工作目錄更新分支前，先將要保留的檔案備份到版本庫外。另行確認舊憑證已撤銷。

## 本機檢查

使用乾淨的虛擬環境，在專案根目錄執行下列指令。測試使用 SQLite 記憶體資料庫及模擬郵件。

```sh
python -m pip install -r requirements-dev.txt
ruff check alcpt Online_Exam
python -m pytest -q
python manage.py makemigrations --check --dry-run --settings=Online_Exam.test_settings
```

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

上述建置指令不會遷移資料庫。既有服務若已有建置腳本，請保留原先的遷移與排程步驟。Render 上的上傳功能需要 R2。啟用後，可執行 `python manage.py check_question_audio`，依資料庫中的聽力題檢查物件大小。每個不同路徑最多查一次，會產生儲存服務的讀取請求。指令不變更檔案或資料表。遇到權限或連線錯誤會停止，請先查明原因。

平台說明見 [Render 的 Django 部署](https://render.com/docs/deploy-django)、[Render 環境變數](https://render.com/docs/environment-variables)、[R2 的 S3 介面](https://developers.cloudflare.com/r2/api/s3/api/) 與 [TiDB 的 Connector/Python 設定](https://docs.pingcap.com/tidbcloud/dev-guide-sample-application-python-mysql-connector/)。

### 遷移既有資料庫

`0031_merge_audit_and_chat` 整合兩條遷移路徑。兩個 `0029` 都要保留，指令請使用 `0031` 或完整名稱。未套用的遷移可能會合併同一人重複的成就紀錄、封存無成員的私人群組及新增歷史紀錄表。封存保留訊息，回退遷移無法拆回已合併的成就。先在備份副本演練還原和升級，完成資料庫遷移再讓新版本接收流量。

使用 alcpt-pip-requirement.txt 安裝正式依賴。Render 平台設定 RENDER=true 時，兩項需新增資料表的功能預設關閉。首次上線時保持 ALCPT_AXES_ENABLED 和 ALCPT_AUDIT_ENABLED 為 false。使用已設定正式 TiDB 連線的環境，先確認目標與待執行的變更。若計畫出現非預期的回退或其他應用程式變更，先停下查明原因。

```sh
python manage.py showmigrations alcpt axes
python manage.py migrate alcpt 0031 --plan
python manage.py migrate axes --plan
```

確認計畫後執行。若有 TiDB 驅動相容性錯誤，先核對已建立資料表及遷移紀錄，避免直接重跑或跳過遷移。

```sh
python manage.py migrate alcpt 0031
python manage.py migrate axes
python manage.py createcachetable
python manage.py collectstatic --noinput
python manage.py showmigrations alcpt axes
python manage.py check
```

確認兩支 0029、0030、0031 和 axes 的遷移均已套用，再將下列項目填入 Render Environment 並重新部署。

```ini
ALCPT_AXES_ENABLED=true
ALCPT_AUDIT_ENABLED=true
```

同一帳號與來源 IP 連續失敗 5 次，暫停 15 分鐘。未額外信任代理轉送的 IP。歷史紀錄從啟用後的模型儲存開始，涵蓋帳號權限及驗證狀態、題目、選項、答案卷。批次更新和直接 SQL 不經一般 save 訊號，沒有完整異動歷程。未保存密碼、MFA 密鑰或信箱地址。限制歷史表的讀取權限，因其含題目和成績。

如需錯誤監控，在 Render 設定 SENTRY_DSN，留空時不啟用。只傳例外類型及程式位置，關閉追蹤和日誌。驗證信沿用現有 Gmail API 設定，批次寄信仍同步處理。寄送中止時先核對已寄件資料再重寄。

上線後以測試帳號驗證登入及 MFA、信箱連結、同分成績與頭貼。確認 R2 物件存在並於重新部署後仍可讀取。若新功能出錯，先將兩個開關改回 false 並移除 SENTRY_DSN，再重新部署。保留已建立的歷史資料表。
