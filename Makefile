.PHONY: up down logs migrate revision key

up:            ## поднять БД + сервер + веб (миграции применяются автоматически)
	docker compose up -d --build

down:
	docker compose down

logs:
	docker compose logs -f server web

migrate:       ## применить миграции вручную внутри контейнера
	docker compose exec server alembic upgrade head

revision:      ## make revision m="описание" - автогенерация миграции после правки моделей
	docker compose exec server alembic revision --autogenerate -m "$(m)"

key:           ## сгенерировать FERNET_KEY
	@python3 -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
