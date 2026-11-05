# ЛР №3, варіант 9 — Облік часу опрацювання повідомлень

Сервіс обліку тривалості перевірки повідомлень про події безпеки.
- **Категорії** (`categories`): джерело повідомлення — `siem`, `helpdesk`, `monitoring`.
- **Записи** (`records`): `value` — тривалість у **хвилинах** (`float`, >= 0, без верхньої межі, без inf/NaN);
  `status` — `new` / `in_progress` / `done`.
- Довідковий поріг: 15.0 хв (у логіці API не використовується).

## Запуск (з кореня репозиторію)
```bash
pip install -r requirements.txt
python -m labs.lab03.seed
uvicorn labs.lab03.main:app --reload --host 127.0.0.1 --port 8000
```
Swagger UI: http://127.0.0.1:8000/docs

## Приклади
```bash
curl -i "http://127.0.0.1:8000/ping"
curl -i "http://127.0.0.1:8000/records?category_id=1&status=new&min_value=5&limit=5"
curl -i -X POST "http://127.0.0.1:8000/records" -H "Content-Type: application/json" \
  -d '{"code":"V09-TEST","title":"Тестове вимірювання","category_id":1,"value":7.5,"status":"new"}'
# відкат пакета (V09-01 вже є в базі) -> 409, V09-ROLLBACK не збережено
curl -i -X POST "http://127.0.0.1:8000/records/bulk" -H "Content-Type: application/json" \
  -d '[{"code":"V09-ROLLBACK","title":"Перший елемент","category_id":1,"value":4.0,"status":"new"},{"code":"V09-01","title":"Дублікат коду","category_id":2,"value":5.0,"status":"new"}]'
```
