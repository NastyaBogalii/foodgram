[![Python](https://img.shields.io/badge/-Python_3.9-464646??style=flat-square&logo=Python)](https://www.python.org/downloads/)
[![Django](https://img.shields.io/badge/-Django-464646??style=flat-square&logo=Django)](https://www.djangoproject.com/)
[![Django](https://img.shields.io/badge/-Django_rest_framework_3.2.16-464646??style=flat-square&logo=Django)](https://www.django-rest-framework.org)
[![Nginx](https://img.shields.io/badge/-Nginx-464646??style=flat-square&logo=Nginx)](https://nginx.org/ru/)
[![Gunicorn](https://img.shields.io/badge/-gunicorn-464646??style=flat-square&logo=gunicorn)](https://gunicorn.org/)
[![CI/CD](https://img.shields.io/badge/-CI/CD-464646??style=flat-square&logo=CI/CD)](https://resources.github.com/ci-cd/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-316192?style=flat-square&logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![React](https://img.shields.io/badge/React-20232A?style=flat-square&logo=react&logoColor=61DAFB)](https://reactjs.org/)


# Foodgram

## Описание проекта
«Фудграм» — это сайт, на котором пользователи могут публиковать рецепты, добавлять чужие рецепты в избранное и подписываться на публикации других авторов. Пользователям сайта также доступен сервис «Список покупок». Он позволит создавать список продуктов, которые нужно купить для приготовления выбранных блюд.

## <a name="Технологии">Технологии</a>

В проекте применяется 
- **Django REST Framework**, 
- **Python 3**,
- **PostgreSQL**,
- **Docker**, 
- **Nginx**,
- **Gunicorn**,
- **Git**, 
- Аутентификация реализована с помощью **токена**.

## Основные ссылки
- [Документация](https://foodgramproject.myftp.biz/api/docs)
- [Админ зона](https://foodgramproject.myftp.biz/admin)
- [Адрес сайта Foodgram](https://foodgramproject.myftp.biz/)


## Запуск проекта

### Локальный запуск проекта

1. Клонировать репозиторий:
      ```python
      git clone https://github.com/NastyaBogalii/foodgram.git
      ```


2. Перейти в папку с проектом:

   ```python
   cd foodgram
   ```

- В дальнейшем вариации Python:
   ```python
   python (Windows)
   python3 (linux, macOS)
   ```

3. Установить виртуальное окружение для проекта:

   ```python
   python -m venv venv
   ```

4. Активировать виртуальное окружение для проекта:

   ```python
   # для OS Lunix и MacOS
   source venv/bin/activate

   # для OS Windows
   source venv/Scripts/activate
   ```

5. Установить зависимости:

   ```python
   cd backend
   python -m pip install --upgrade pip
   pip install -r requirements.txt
   ```

6. Выполнить миграции на уровне проекта:

   ```python
   python manage.py migrate
   ```

7. Создайте суперпользователя

   ```python
   python manage.py createsuperuser
   ```

8. Импортировать базу данных:

   ```python
   python3 manage.py load_data
   ```

9. Запустить сервер:
   
   ```python
   python manage.py runserver 8080
   ```

### Запуск проекта на удалённом сервере

1. Подключитесь к удаленному серверу

    ```bash
    ssh -i путь_до_файла_с_SSH_ключом/название_файла_с_SSH_ключом имя_пользователя@ip_адрес_сервера 
    ```

2. Создайте на сервере директорию foodgram через терминал

    ```bash
    mkdir foodgram
    ```

3. Установка docker compose на сервер:

    ```bash
    sudo apt update
    sudo apt install curl
    curl -fSL https://get.docker.com -o get-docker.sh
    sudo sh ./get-docker.sh
    sudo apt-get install docker-compose-plugin
    ```

4. В директорию foodgram/ скопируйте файлы docker-compose.production.yml и .env:

    ```bash
    scp -i path_to_SSH/SSH_name docker-compose.production.yml username@server_ip:/home/username/foodgram/docker-compose.production.yml
    * ath_to_SSH — путь к файлу с SSH-ключом;
    * SSH_name — имя файла с SSH-ключом (без расширения);
    * username — ваше имя пользователя на сервере;
    * server_ip — IP вашего сервера.
    ```

    - Пример файла .env
    ```bash
    POSTGRES_USER=User
    POSTGRES_PASSWORD=password
    POSTGRES_DB=django
    DB_HOST=db
    DB_PORT=5432
    ALLOWED_HOSTS='localhost, 127.0.0.1, backend'
    SECRET_KEY='secret_key'
    ```

5. Запустите docker compose в режиме демона:

    ```bash
    sudo docker compose -f docker-compose.production.yml up -d
    ```

6. Выполните миграции, соберите статические файлы бэкенда и скопируйте их в /backend_static/static/:

    ```bash
    sudo docker compose -f docker-compose.production.yml exec backend python manage.py migrate
    sudo docker compose -f docker-compose.production.yml exec backend python manage.py collectstatic
    sudo docker compose -f docker-compose.production.yml exec backend cp -r /app/collected_static/. /backend_static/static/
    ```

7. На сервере в редакторе nano откройте конфиг Nginx:

    ```bash
    sudo nano /etc/nginx/sites-enabled/default
    ```

8. Измените настройки location в секции server:

    ```bash
    location / {
        proxy_set_header Host $http_host;
        proxy_pass http://127.0.0.1:8080;
    }
    ```

9. Проверьте работоспособность конфига Nginx:

    ```bash
    sudo nginx -t
    ```
    Если ответ в терминале такой, значит, ошибок нет:
    ```bash
    nginx: the configuration file /etc/nginx/nginx.conf syntax is ok
    nginx: configuration file /etc/nginx/nginx.conf test is successful
    ```

10. Перезапускаем Nginx
    ```bash
    sudo service nginx reload
    ```

11. Создаём суперпользователя
   ```python
   docker-compose exec backend python manage.py createsuperuser
   ```

12. Загружаем ингредиенты и теги в базу данных:
   ```python
   docker-compose exec backend python manage.py loaddata ingredients.json
   docker-compose exec backend python manage.py loaddata tags.json
   ```

## Автор

* **ФИО:** Богалий Анастасия Валентиновна
* **Email:** djessika1213@gmail.com
* **GitHub:** [Анастасия Богалий](https://github.com/NastyaBogalii)





