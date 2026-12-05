# Plan: AI Tools Tracker (Django) for thoufai.com

## Context
Single-user Django app to record AI tools to write blog posts about. Each submission = one DB row. The form autosaves a draft as the user types; draft is restored on reopen and cleared on successful save. Working dir `/config/AI-Tools-Research-for-Thouf-Ai.com` is empty (git repo only). No system Python exists; `uv` is at `/config/.local/bin/uv`.

## Decisions (from user)
- venv via `uv venv` (.venv, managed Python 3.12), deps via `uv pip`
- Pages: entry form + read-only list page; Django admin for edit/delete/export
- Draft storage: browser localStorage (no server model)
- No login for form; project package `config`, app `tools`, plus `core` for shared layout/base template
- Tailwind via CDN, SQLite, Django ORM, Django templates

## Structure
```
manage.py, requirements.txt, plan.md, README.md, .gitignore, .venv/
config/            settings.py, urls.py, wsgi/asgi
core/              templates/base.html (Tailwind CDN, nav), home redirect
tools/             models.py, forms.py, views.py, urls.py, admin.py, tests.py
  templates/tools/ tool_form.html, tool_list.html
  static/tools/    draft.js  (autosave logic)
```

## Model `AITool` (tools/models.py)
- `id` auto PK; **NO** shown as row number (auto id, displayed as "NO")
- name (CharField, required), features (TextField, blank), manual_vs_ai (TextField, blank, label "Manual Vs AI Tool")
- website (URLField, required), price_tier (CharField, blank; choices Free/Freemium/Low/Mid/Premium + custom value)
- affiliate_pay_rate, time_frame (CharField, blank), blog_post (CharField, blank; URL or status)
- affiliate_application (Yes/No choices, default No), created_at (auto)

## Behaviour
- **Website normalization:** `clean_website` in ModelForm prepends `https://` when no scheme, then validates.
- **Price Tier:** `<input list=datalist>` with the 5 presets, so a custom value can be typed (stored as plain text).
- **Affiliate Application:** radio/select Yes/No, default No.
- **Draft autosave (draft.js):** debounce `input`/`change` events → serialize fields to `localStorage["aitool_draft"]`; on load restore values; clear on successful save (view sets a flash flag / redirect to `?saved=1`, JS clears key) and via a "Clear draft" button. Small "Draft saved" indicator.
- **Views:** `/` form (GET/POST, redirect after save with success message), `/tools/` list table (NO, Name, Website, Price, Pay rate, Time frame, Blog post, Affiliate application).
- **Admin:** `AITool` registered with list_display, search, filters (price_tier, affiliate_application), editable fields; superuser created by `createsuperuser` (user runs it / prompted).

## Build steps (step by step, confirm after each)
1. Create `.venv` with uv, install Django, write `requirements.txt`, `.gitignore`
2. `django-admin startproject config .`; startapp `core`, `tools`; settings (INSTALLED_APPS, static, TIME_ZONE)
3. Write `plan.md` in repo root (this plan) + project structure
4. Model + migration + admin
5. Form (website normalization) + views + URLs
6. Templates with Tailwind CDN; base layout
7. Draft autosave JS
8. Tests (website normalization, required fields, default No, save creates row, list view)
9. README with run instructions

## Verification
- `uv run python manage.py check`, `makemigrations --check`, `manage.py test`
- `runserver`; submit form via browser/curl: missing `https://` gets added, required errors shown, row appears in list and `/admin/`
- Manually confirm draft: type, reload → fields restored; save → reopen → empty
- Nothing committed unless user asks
