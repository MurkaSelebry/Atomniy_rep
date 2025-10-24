# Настройка квантового API

## Проблема с авторизацией 401 Unauthorized

Если вы получаете ошибку `401 Unauthorized` при обращении к квантовому API, это означает, что учетные данные неверные или отсутствуют.

## Способы настройки учетных данных

### 1. Через переменные окружения (рекомендуется)

Создайте файл `.env` в корне проекта:
```bash
QUANTUM_API_USERNAME=ваш_логин
QUANTUM_API_PASSWORD=ваш_пароль
```

Затем запустите с Docker Compose:
```bash
docker-compose up --build
```

### 2. Через application.yaml

Отредактируйте `src/main/resources/application.yaml`:
```yaml
quantum:
  api:
    base-url: https://mireatom.mirea.ru/dagestanskie-uchenye/circuit/api
    username: ваш_логин
    password: ваш_пароль
```

### 3. Через переменные окружения Docker

При запуске контейнера:
```bash
docker run -e QUANTUM_API_USERNAME=ваш_логин -e QUANTUM_API_PASSWORD=ваш_пароль your-image
```

## Отладка

После настройки учетных данных в логах должны появиться сообщения:
```
Quantum API Auth - Username: ваш_логин
Quantum API Auth - Password length: 8
Quantum API Auth - Authorization header set
Quantum API Request - URL: https://mireatom.mirea.ru/dagestanskie-uchenye/circuit/api
```

Если видите `Missing credentials, no auth header set`, значит учетные данные не загружены.

## Получение учетных данных

Обратитесь к администратору квантового API для получения правильных учетных данных для доступа к `https://mireatom.mirea.ru/dagestanskie-uchenye/circuit/api`.
