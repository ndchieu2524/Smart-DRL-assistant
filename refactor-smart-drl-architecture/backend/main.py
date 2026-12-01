"""Smart DRL — pure REST API. Run: uvicorn main:app --port 8000 --reload."""
from __future__ import annotations
import os
import json
import math
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Literal

from fastapi import FastAPI, HTTPException, Request, Response, UploadFile, File, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, ConfigDict, field_validator
os.environ.setdefault('SMART_DRL_DB', str(Path(__file__).resolve().parent / 'data' / 'smart_drl_mvp.db'))
from drl import auth, config, database, optimization_problem as op, score_estimate, ui_common

app = FastAPI(title='Smart DRL — HCMUS', version='3.0.0', description='Pure REST API for student training score management.')
app.add_middleware(CORSMiddleware, allow_origins=os.getenv('CORS_ORIGINS', 'http://localhost:5173,http://localhost:3000').split(','), allow_credentials=True, allow_methods=['*'], allow_headers=['*'])

class StrictModel(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)

class Profile(StrictModel):
    student_id: str = Field(min_length=1, max_length=30)
    semester: str = Field(min_length=1, max_length=50)
    full_name: str = ''
    faculty: str = ''
    current_total_score: float | None = Field(default=None, ge=0, le=100)
    target_score: float = Field(default=90, ge=0, le=100)
    score_type: str = 'SELF_DECLARED'

class TimetableRow(StrictModel):
    course_code: str = Field(min_length=1)
    course_name: str = ''
    day_of_week: Literal['Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday']
    start_time: str = Field(pattern=r'^\d{2}:\d{2}$')
    end_time: str = Field(pattern=r'^\d{2}:\d{2}$')
    room: str = ''
    campus: str = ''

class ProgressRow(StrictModel):
    criterion_code: str = Field(min_length=1)
    name: str = ''
    max_score: float | None = Field(default=None, ge=0, le=100)
    current_score: float | None = Field(default=None, ge=0, le=100)

class SyncPayload(StrictModel):
    sync_source: str = Field(min_length=1)
    student_profile: Profile
    drl_progress: list[ProgressRow]
    timetable: list[TimetableRow]
    schema_version: str = '1.0'
    synced_at: str | None = None
    is_demo: bool = False
    extraction_meta: dict[str, Any] | None = None

class SyncRequest(StrictModel):
    payload: SyncPayload

class ActivityUpdate(StrictModel):
    label: str | None = None
    status: str | None = None
    note: str | None = None
    done: bool | None = None
    updates: dict[str, Any] | None = None

class ScheduleEntry(StrictModel):
    course_name: str = Field(min_length=1)
    day_of_week: str
    start_time: str
    end_time: str
    course_code: str = 'PERSONAL'
    event_type: str = 'personal'
    room: str = ''
    campus: str = ''
    notes: str = ''

class CostParams(StrictModel):
    lambda_time: float = config.COST_PARAMS_DEFAULT['lambda_time']
    lambda_distance: float = config.COST_PARAMS_DEFAULT['lambda_distance']
    lambda_difficulty: float = config.COST_PARAMS_DEFAULT['lambda_difficulty']
    buffer_minutes: int = config.COST_PARAMS_DEFAULT['buffer_minutes']
    time_budget_minutes: float = config.COST_PARAMS_DEFAULT['time_budget_minutes']
    effort_budget: float = config.COST_PARAMS_DEFAULT['effort_budget']
    home_campus: str = config.COST_PARAMS_DEFAULT['home_campus']

class OptimizeRequest(StrictModel):
    student_id: str | None = None
    semester: str | None = None
    include_past: bool = False
    params: CostParams = Field(default_factory=CostParams)

class IngestRequest(StrictModel):
    text: str = Field(min_length=20, max_length=100000)
    url: str = ''
    provider: str = 'LOCAL'
    api_key: str = ''
    model: str = ''

class AuthRequest(StrictModel):
    username: str = Field(min_length=1)
    password: str = Field(min_length=1)
    display_name: str = ''
    email: str = ''

class OkResponse(BaseModel):
    ok: bool = True

class DashboardResponse(BaseModel):
    stats: dict[str, Any]
    profile: dict[str, Any]
    activities: list[dict[str, Any]]
    criteria: list[dict[str, Any]]
    schedule: list[dict[str, Any]]
    sources: list[dict[str, Any]]
    progress_rows: list[dict[str, Any]]
    audit: list[dict[str, Any]]
    summary: str
    totals: dict[str, Any]

class SyncResponse(BaseModel):
    ok: bool
    result: dict[str, Any]

def clean(o):
    import numpy as np
    import pandas as pd
    if isinstance(o, (pd.DataFrame,)): return o.to_dict('records')
    if isinstance(o, (pd.Series, np.ndarray)): return o.tolist()
    if isinstance(o, dict): return {str(k): clean(v) for k,v in o.items()}
    if isinstance(o, (list, tuple, set)): return [clean(v) for v in o]
    if isinstance(o, np.integer): return int(o)
    if isinstance(o, np.floating): return float(o) if math.isfinite(float(o)) else None
    if isinstance(o, float) and not math.isfinite(o): return None
    if isinstance(o, (datetime, date)): return o.isoformat()
    if o is None or isinstance(o, (str, int, float, bool)): return o
    return str(o)

def current():
    p = database.latest_profile() or {}
    return str(p.get('student_id') or 'UNKNOWN'), str(p.get('semester') or '—')

@app.get('/api/v1/health')
def health(): return {'status': 'ok', 'version': '3.0.0'}

@app.get('/api/v1/dashboard', response_model=DashboardResponse)
def dashboard():
    from drl import progress_predict as pp
    p = pp.predict_progress()
    return clean({'stats': database.dashboard_stats(), 'profile': database.latest_profile() or {}, 'activities': activities(limit=400)['items'], 'criteria': database.get_criteria().to_dict('records'), 'schedule': database.get_schedule(current()[0]).to_dict('records'), 'sources': database.get_sources().to_dict('records'), 'summary': pp.summarize(p), 'progress_rows': p.get('rows', []), 'totals': p.get('totals', {}), 'audit': database.recent_audit(8).to_dict('records')})

@app.get('/api/v1/profile')
def get_profile(): return {'profile': database.latest_profile() or {}, 'score_type_labels': config.SCORE_TYPE_LABELS}

@app.put('/api/v1/profile')
def save_profile(p: Profile):
    old = database.latest_profile() or {}
    data = p.model_dump(); data['has_detailed_criteria'] = old.get('has_detailed_criteria', False)
    database.upsert_profile(data)
    return {'profile': database.latest_profile() or {}}

@app.post('/api/v1/sync', response_model=SyncResponse)
def sync(req: SyncRequest):
    p = req.payload.model_dump(exclude_none=True)
    ok, errors = ui_common.validate_sync_payload(p)
    if not ok: raise HTTPException(422, detail=errors)
    return {'ok': True, 'result': clean(ui_common.apply_sync_payload(p))}

@app.get('/api/v1/activities')
def activities(label: str = '', q: str = '', limit: int = Query(default=400, ge=1, le=1000)):
    df = database.get_activities(); rows = df.to_dict('records') if not df.empty else []
    done = database.get_completed_activities(); ids = set(done['activity_id'].tolist()) if not done.empty else set()
    rows = [dict(r, done=r['id'] in ids, url=r.get('post_url')) for r in rows if (not label or r.get('relevance_label') == label) and (not q or q.lower() in str(r.get('title', '')).lower())]
    return {'items': clean(rows[:limit]), 'total': len(rows)}

@app.patch('/api/v1/activities/{id}')
def update_activity(id: int, req: ActivityUpdate):
    if database.get_activity(id) is None: raise HTTPException(404, 'Không tìm thấy hoạt động')
    if req.done is True: database.mark_activity_done(id)
    elif req.done is False: database.unmark_activity_done(id)
    if req.updates: database.update_activity(id, req.updates)
    if req.status or req.label or req.note:
        cur = database.get_activity(id) or {}
        database.set_verification_status(id, req.status or cur.get('verification_status', config.VERIFY_NONE), req.label, req.note)
    return {'ok': True}

@app.post('/api/v1/activities/merge')
def merge(): return {'ok': True, 'result': clean(database.merge_duplicates())}

@app.post('/api/v1/activities/purge')
def purge(): return {'ok': True, 'result': clean(database.purge_expired_real_activities())}

@app.get('/api/v1/schedule')
def schedule():
    sid, _ = current(); return {'student_id': sid, 'items': clean(database.get_schedule(sid))}

@app.post('/api/v1/schedule', status_code=201)
def add_schedule(req: ScheduleEntry):
    sid, sem = current(); return {'ok': True, 'id': database.add_schedule_entry(sid, sem, req.model_dump())}

@app.delete('/api/v1/schedule/{id}')
def delete_schedule(id: int): database.delete_schedule_entry(id); return {'ok': True}

@app.get('/api/v1/criteria')
def criteria(): return {'items': clean(database.get_criteria())}

@app.post('/api/v1/criteria/framework')
def framework(): return {'ok': True, 'loaded': database.ensure_rule_framework()}

@app.get('/api/v1/crawler/sources')
def sources(): return {'sources': clean(database.get_sources()), 'stats': database.dashboard_stats(), 'duplicates': database.count_duplicates()}

@app.post('/api/v1/crawler/health')
def crawler_health():
    from drl import crawler
    return {'items': clean(crawler.health_check())}

@app.post('/api/v1/crawler/run')
def crawl():
    from drl import crawler
    records, status = crawler.crawl_to_records(max_pages=2, per_page=50)
    saved = crawler.save_crawled_posts(records) if records else {}
    return {'status': clean(status), 'saved': clean(saved), 'n_records': len(records)}

@app.post('/api/v1/ingest', status_code=201)
def ingest(req: IngestRequest):
    from drl import ai_engine
    catalog = list(database.get_criteria_dict().values())
    report = ai_engine.analyze_post_with_ai(req.text, url=req.url, criteria_catalog=catalog, provider=req.provider, api_key=req.api_key, model=req.model)
    source = database.ensure_default_source(); post = database.insert_source_post(source_id=source, raw_text=req.text, url=req.url or config.OSA_FACEBOOK_URL, fetch_method='MANUAL_PASTE', relevance_label=report['relevance_label'])
    a = report['activity']; aid = database.insert_activity({**a, 'source_post_id': post, 'description': req.text, **score_estimate.estimate_fields(a), 'relevance_label': report['relevance_label'], 'verification_status': report['drl_assessment'].get('status', config.VERIFY_NONE)})
    return {'ok': True, 'post_id': post, 'activity_id': aid, 'report': clean(report)}

@app.get('/api/v1/roadmap/optimize')
def problem(): return op.PROBLEM_DEFINITION

@app.post('/api/v1/roadmap/optimize')
def optimize(req: OptimizeRequest):
    r = op.solve_optimization(student_id=req.student_id, semester=req.semester, params=req.params.model_dump(), include_past=req.include_past)
    if 'error' in r: raise HTTPException(400, r['error'])
    result = clean(r)
    result['route'] = result.get('route_activities', [])
    summary = result.get('cost_summary', {})
    result['cost_summary'] = {**summary, 'total_gross_score': summary.get('gross_total_score', 0), 'total_net_value': summary.get('gross_net_value', 0), 'n_selected': len(result['route']), 'total_time_minutes': summary.get('gross_time_cost', 0)}
    return result

@app.post('/api/v1/ml/evaluate')
def ml():
    from drl import ml_benchmark
    r = ml_benchmark.run_benchmark()
    metrics_ml = dict(r.metrics_ml); metrics_baseline = dict(r.metrics_baseline)
    for metrics in (metrics_ml, metrics_baseline):
        for key in ('precision', 'recall', 'f1'): metrics[key] = metrics[key + '_macro']
    features = []
    for values in r.top_features.values():
        for name, score in values:
            if name.startswith('word_tfidf:') and name not in [f[0] for f in features]: features.append([name.replace('word_tfidf:', ''), round(float(score), 4)])
    return clean({'labels': r.labels, 'n_train': r.n_train, 'n_test': r.n_test, 'metrics_ml': metrics_ml, 'metrics_baseline': metrics_baseline, 'report_ml': r.report_ml, 'report_baseline': r.report_baseline, 'confusion_ml': r.confusion_ml, 'confusion_baseline': r.confusion_baseline, 'cv_scores': r.cv_scores or [], 'top_features': sorted(features, key=lambda x: x[1], reverse=True)[:5]})

@app.post('/api/v1/ocr')
async def ocr(file: UploadFile = File(...)):
    import io, time, pytesseract
    from PIL import Image, ImageOps
    raw = await file.read()
    if len(raw) > 8*1024*1024: raise HTTPException(413, 'Ảnh quá lớn (tối đa 8MB)')
    try: img = ImageOps.exif_transpose(Image.open(io.BytesIO(raw))).convert('RGB')
    except Exception: raise HTTPException(400, 'File không phải ảnh hợp lệ')
    t = time.time(); return {'text': pytesseract.image_to_string(img, lang='vie+eng').strip(), 'ms': int((time.time()-t)*1000), 'engine': 'Tesseract 5 (vie+eng)'}

@app.post('/api/v1/auth/register', status_code=201)
def register(req: AuthRequest, response: Response):
    try: user = auth.create_user(req.username, req.password, req.display_name, req.email)
    except ValueError as e: raise HTTPException(400, str(e))
    response.set_cookie('drl_session', auth.create_session(user['id']), httponly=True, samesite='lax', max_age=auth.SESSION_DAYS*86400)
    return {'user': user}

@app.post('/api/v1/auth/login')
def login(req: AuthRequest, response: Response):
    try: user = auth.authenticate(req.username, req.password)
    except ValueError as e: raise HTTPException(401, str(e))
    response.set_cookie('drl_session', auth.create_session(user['id']), httponly=True, samesite='lax', max_age=auth.SESSION_DAYS*86400)
    return {'user': user}

@app.get('/api/v1/auth/me')
def me(request: Request): return {'user': auth.user_by_token(request.cookies.get('drl_session'))}

@app.post('/api/v1/auth/logout')
def logout(request: Request, response: Response):
    auth.revoke_token(request.cookies.get('drl_session')); response.delete_cookie('drl_session'); return {'ok': True}

def require_user(request: Request):
    user = auth.user_by_token(request.cookies.get('drl_session'))
    if not user: raise HTTPException(401, 'Cần đăng nhập.')
    return user

@app.put('/api/v1/auth/profile')
def auth_profile(request: Request, body: dict[str, Any]):
    user = require_user(request)
    try: return {'user': auth.update_profile(user['id'], body.get('display_name'), body.get('email'), body.get('avatar_color'))}
    except ValueError as e: raise HTTPException(400, str(e))

@app.post('/api/v1/auth/password')
def password(request: Request, body: dict[str, Any]):
    user = require_user(request)
    try: auth.change_password(user['id'], body.get('old_password', ''), body.get('new_password', ''))
    except ValueError as e: raise HTTPException(400, str(e))
    return {'ok': True}

@app.post('/api/v1/auth/set-password')
def set_password(request: Request, body: dict[str, Any]):
    user = require_user(request)
    try: auth.set_password(user['id'], body.get('password', ''))
    except ValueError as e: raise HTTPException(400, str(e))
    return {'ok': True}

@app.post('/api/v1/auth/unlink-google')
def unlink_google(request: Request):
    user = require_user(request)
    try: auth.unlink_google(user['id'])
    except ValueError as e: raise HTTPException(400, str(e))
    return {'user': auth.user_by_id(user['id'])}

@app.post('/api/v1/auth/delete')
def delete_account(request: Request, response: Response, body: dict[str, Any]):
    user = require_user(request)
    try: auth.delete_account(user['id'], body.get('password'))
    except ValueError as e: raise HTTPException(400, str(e))
    auth.revoke_token(request.cookies.get('drl_session')); response.delete_cookie('drl_session')
    return {'ok': True}

@app.get('/api/v1/auth/config')
def auth_config():
    client_id = auth.get_setting('google_client_id') or os.getenv('GOOGLE_CLIENT_ID', '')
    return {'google_client_id': client_id, 'google_ready': bool(client_id)}

@app.post('/api/v1/auth/google-config')
def google_config(body: dict[str, Any]):
    cid = str(body.get('client_id', '')).strip(); auth.set_setting('google_client_id', cid)
    return {'google_ready': bool(cid)}

@app.post('/api/v1/auth/google')
def google_login(request: Request, response: Response, body: dict[str, Any]):
    import requests
    client_id = auth.get_setting('google_client_id') or os.getenv('GOOGLE_CLIENT_ID', '')
    if not client_id: raise HTTPException(400, 'Chưa cấu hình Google Client ID.')
    credential = body.get('credential', '')
    if not credential: raise HTTPException(400, 'Thiếu credential từ Google.')
    try:
        r = requests.get('https://oauth2.googleapis.com/tokeninfo', params={'id_token': credential}, timeout=10); info = r.json()
    except Exception: raise HTTPException(502, 'Không xác minh được Google.')
    if r.status_code != 200 or 'sub' not in info or info.get('aud') != client_id: raise HTTPException(400, 'Token Google không hợp lệ.')
    current_user = auth.user_by_token(request.cookies.get('drl_session'))
    if current_user:
        try: auth.link_google(current_user['id'], info['sub'], info.get('email',''), info.get('name',''), info.get('picture',''))
        except ValueError as e: raise HTTPException(400, str(e))
        return {'user': auth.user_by_id(current_user['id']), 'linked': True}
    user = auth.login_or_register_google(info['sub'], info.get('email',''), info.get('name',''), info.get('picture',''))
    response.set_cookie('drl_session', auth.create_session(user['id']), httponly=True, samesite='lax', max_age=auth.SESSION_DAYS*86400)
    return {'user': user, 'linked': False}

@app.patch('/api/v1/schedule/{id}')
def update_schedule(id: int, body: dict[str, Any]):
    database.update_schedule_entry(id, body); return {'ok': True}

@app.get('/api/v1/schedule/week')
def schedule_week(offset: int = 0):
    sid, _ = current(); start = date.today() - timedelta(days=date.today().weekday()) + timedelta(weeks=offset)
    return {'week_start': start.isoformat(), 'items': clean(database.get_schedule(sid))}

@app.get('/api/v1/schedule/month')
def schedule_month(year: int = 2026, month: int = 12):
    if not 1 <= month <= 12 or not 2000 <= year <= 2100: raise HTTPException(400, 'Tháng/năm không hợp lệ.')
    return {'year': year, 'month': month, 'items': clean(database.get_schedule(current()[0]))}

@app.post('/api/v1/predict')
def predict(body: dict[str, Any]): return clean(score_estimate.predict_new_activity(body))

@app.get('/api/v1/settings')
def settings(): return {'google_client_id': auth.get_setting('google_client_id')}

@app.put('/api/v1/settings')
def save_settings(body: dict[str, Any]):
    for key, value in body.items(): auth.set_setting(key, str(value))
    return {'ok': True}

@app.on_event('startup')
def startup(): database.init_db(); auth.init_auth()

if __name__ == '__main__':
    import uvicorn
    uvicorn.run('main:app', host='0.0.0.0', port=8000, reload=True)
