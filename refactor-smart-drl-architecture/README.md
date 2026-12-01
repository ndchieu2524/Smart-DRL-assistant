# Smart DRL — HCMUS

Tái cấu trúc toàn diện từ `smart-drl-fastapi.zip`: giao diện Ocean SaaS, React SPA, FastAPI thuần REST và PostgreSQL/Drizzle cho bản xem trước.

## Cấu trúc thư mục

```text
├── backend/
│   ├── main.py                 # FastAPI REST API, Pydantic v2, CORS
│   ├── requirements.txt
│   ├── drl/                    # 16 mô-đun nghiệp vụ gốc, giữ nguyên
│   ├── data/original.db        # SQLite gốc: 211 bản ghi, 13 bảng
│   ├── chrome_plugin/          # Chrome Extension gốc
│   ├── tests/                  # Bộ kiểm thử gốc
│   └── docs/                   # Hướng dẫn và bài toán tối ưu gốc
├── frontend/
│   ├── index.html
│   ├── vite.config.ts          # React + Vite, proxy /api → FastAPI
│   └── src/main.tsx
├── src/
│   ├── app/                    # Next.js App Router cho preview
│   │   ├── page.tsx
│   │   ├── globals.css         # Tailwind + Ocean SaaS
│   │   └── api/v1/[...path]/route.ts
│   ├── components/             # 8 tab và UI dùng chung
│   ├── services/api.js         # API client tập trung async/await
│   ├── services/api.d.ts       # Kiểu TypeScript cho API client
│   ├── lib/                    # Store, validation, crawler, benchmark
│   ├── db/schema.ts            # Drizzle schema
│   └── data/
│       ├── archive.json        # Toàn bộ 13 bảng dữ liệu gốc
│       └── initial.json        # Dữ liệu khởi tạo hiển thị ngay
└── README.md
```

## Chạy bản xem trước (Next.js + PostgreSQL)

1. `npm install`
2. Đặt `DATABASE_URL` trong `.env`.
3. `npx drizzle-kit push`
4. `npm run dev`

Ứng dụng tự nạp dữ liệu gốc vào PostgreSQL lần đầu. Dữ liệu không bị ghi đè khi tải lại trang. Bản xem trước sử dụng REST route `/api/v1/*` với Drizzle; không gọi trực tiếp database từ component React.

## Chạy Frontend + Backend tách biệt

### Backend FastAPI

```sh
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

Swagger: `http://localhost:8000/docs`. Cấu hình `CORS_ORIGINS` (phân cách bằng dấu phẩy) cho domain frontend khi triển khai. `SMART_DRL_DB` có thể trỏ đến đường dẫn SQLite tùy chỉnh.

### Frontend React + Vite

```sh
npx vite --config frontend/vite.config.ts
```

Mở `http://localhost:5173`. Vite proxy `/api` tới FastAPI. Frontend dùng chung toàn bộ component React với bản Next.js; không có HTML/Jinja2 trong backend.

Để build SPA: `npx vite build --config frontend/vite.config.ts`.

## REST API

- `GET /api/v1/dashboard`
- `GET /api/v1/profile`, `PUT /api/v1/profile`
- `POST /api/v1/sync`
- `GET /api/v1/activities`, `PATCH /api/v1/activities/{id}`
- `POST /api/v1/activities/merge`, `POST /api/v1/activities/purge`
- `GET /api/v1/schedule`, `POST /api/v1/schedule`, `DELETE /api/v1/schedule/{id}`
- `GET /api/v1/criteria`, `POST /api/v1/criteria/framework`
- `GET /api/v1/crawler/sources`, `POST /api/v1/crawler/health`, `POST /api/v1/crawler/run`
- `POST /api/v1/ingest`, `POST /api/v1/ocr`
- `GET /api/v1/roadmap/optimize`, `POST /api/v1/roadmap/optimize`
- `POST /api/v1/ml/evaluate`
- `GET /api/v1/settings`, `PUT /api/v1/settings`
- `POST /api/v1/auth/register`, `POST /api/v1/auth/login`, `GET /api/v1/auth/me`

## Đồng bộ Chrome Extension

Dán JSON vào ô 90px trên trang Tổng quan hoặc chọn `hcmus_sync.json`. Nút **Xem mẫu** hiển thị payload thực tế từ hồ sơ và lịch hiện tại. Gói hợp lệ gồm `sync_source`, `student_profile`, `drl_progress`, `timetable`. API trả 422 cho dữ liệu không hợp lệ, 404 khi không tìm thấy hoạt động và 201 khi tạo bản ghi mới.

## Dữ liệu và logic được bảo toàn

- 160 bài đăng gốc, 8 hoạt động (bao gồm 3 bản trùng để người dùng gộp), 5 tiêu chí, 7 buổi học, hồ sơ MSSV 25127330, điểm hiện tại 50, mục tiêu 90.
- Toàn bộ mô-đun NLP, tối ưu, dự đoán điểm, crawler, ML, xác thực và database Python được giữ nguyên trong `backend/drl`.
- Điểm dự đoán tách biệt với điểm chính thức; trần từng nhóm 20/20/30/15/15; đánh dấu tham gia cập nhật tiến độ ngay.
- Crawler chỉ đọc nguồn công khai, không đăng nhập hoặc vượt CAPTCHA. Lỗi nguồn không xóa dữ liệu hiện có.
- Toast, skeleton, tìm kiếm, lọc, xuất CSV/JSON, lịch tuần, chi tiết hoạt động, lưu hồ sơ và cài đặt đều hoạt động.

## Đăng nhập bằng Google

Nút **Đăng nhập bằng Google** dùng Google Identity Services: bấm nút sẽ mở trang đăng nhập/chọn tài khoản của Google, sau đó máy chủ xác minh token trước khi tạo phiên.

1. Vào [Google Cloud Console](https://console.cloud.google.com/apis/credentials) → **Credentials** → **Create credentials** → **OAuth client ID** → loại **Web application**.
2. Thêm vào **Authorized JavaScript origins** mọi origin sẽ mở ứng dụng, ví dụ `http://localhost:3000`, `http://localhost:5173` và địa chỉ triển khai.
3. Cấu hình Client ID theo một trong hai cách:
   - Trong ứng dụng: **Cài đặt → Tài khoản & đăng nhập Google**, dán Client ID rồi bấm lưu.
   - Biến môi trường: `GOOGLE_CLIENT_ID=xxxx.apps.googleusercontent.com` (phía máy chủ) hoặc `NEXT_PUBLIC_GOOGLE_CLIENT_ID` cho Next.js.
4. Nếu màn hình OAuth ở chế độ **Testing**, thêm email sinh viên vào **Test users**.

Backend FastAPI (`POST /api/v1/auth/google`) dùng cùng luồng xác minh qua `oauth2.googleapis.com/tokeninfo`, đọc Client ID từ `app_settings` hoặc biến `GOOGLE_CLIENT_ID`.

## Kiểm tra

```sh
npx next typegen
npm exec tsc -- --noEmit --pretty false
npm run build
cd backend && pytest tests -q
```
