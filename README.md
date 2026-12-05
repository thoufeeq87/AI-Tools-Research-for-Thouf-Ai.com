# AI Tools Tracker (thoufai.com)

Django app to record AI tools for blog posts. Form autosaves a draft in the browser (localStorage); the draft is restored on reopen and cleared when the entry is saved.

## Run
```bash
uv venv --python 3.12 .venv        # once
uv pip install --python .venv/bin/python -r requirements.txt
.venv/bin/python manage.py migrate
.venv/bin/python manage.py createsuperuser
.venv/bin/python manage.py runserver
```
- Form: http://127.0.0.1:8000/  · List: /tools/  · Admin: /admin/
- Tests: `.venv/bin/python manage.py test`

See `plan.md` for the project plan.
