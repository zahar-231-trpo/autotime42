# Командная работа с GitHub

## Общий репозиторий

По контексту задачи целевым выглядит существующий репозиторий `zahar-231-trpo/-4`. Он уже содержит историю, поэтому клонируйте его, а не запускайте `git init` поверх клона:

```powershell
git clone https://github.com/zahar-231-trpo/-4.git
Set-Location -LiteralPath .\-4
```

Один раз создайте интеграционную ветку (владелец репозитория выполняет это после клонирования):

```powershell
git switch -c develop
git push -u origin develop
```

Распакуйте содержимое `autotime-stage1.zip` в корень клона с заменой `README.md` и `.gitignore`, затем создайте рабочую ветку:

```powershell
git switch develop
git pull --ff-only origin develop
git switch -c feature/database-kovalenko
git add .
git commit -m "feat: add Flask foundation and booking schema"
git push -u origin feature/database-kovalenko
```

Откройте Pull Request `feature/database-kovalenko` → `develop`.

## Если создаётся новый пустой GitHub-репозиторий

Команды ниже используйте только для пустого репозитория, ещё не клонированного на компьютер:

```powershell
git init -b main
git add .
git commit -m "chore: initialize AutoTime42 project"
git remote add origin https://github.com/<OWNER>/<REPOSITORY>.git
git push -u origin main
git switch -c develop
git push -u origin develop
```

После этого ведите работу в feature-ветках от `develop`, отправляйте PR в `develop`; слияние в `main` делайте после проверки интеграции.

## Автор коммитов

`git config user.name` и `user.email` задают автора коммита. Они сами по себе не переключают аккаунт, которым GitHub принимает `push`: для push нужен отдельный HTTPS Credential Manager вход или SSH-ключ нужного аккаунта. Укажите адрес, подтверждённый в GitHub → Settings → Emails. Не используйте чужой адрес.

Выполняйте блок участника непосредственно перед его коммитом. Настройка локальная для этого репозитория (`--local`):

```powershell
git config --local user.name "Захар Коваленко"
git config --local user.email "<подтверждённый-email-или-noreply-Коваленко>"

git config --local user.name "Артем Отчев"
git config --local user.email "<подтверждённый-email-или-noreply-Отчева>"

git config --local user.name "Вадим Константинов"
git config --local user.email "<подтверждённый-email-или-noreply-Константинова>"
```

Проверить выбранного автора до коммита:

```powershell
git config --local --get user.name
git config --local --get user.email
```

Участник коммитит только в своей ветке. Предлагаемые ветки:

```text
feature/database-kovalenko
feature/admin-panel-otchev
feature/admin-panel-konstantinov
```

## PR первого этапа

**Заголовок:** `feat: add Flask foundation and booking schema`

**Описание:**

```markdown
- Добавлены Flask application factory, Blueprint главной страницы и адаптивный базовый интерфейс.
- Заложены SQLAlchemy-модели клиентов, ролей, СТО, категорий и услуг, графика, записей, отзывов и уведомлений.
- Для PostgreSQL предусмотрена блокировка пересекающихся активных записей по интервалам одного СТО.
- Добавлены конфигурационный пример, зависимости, .gitignore и инструкция запуска.

- [ ] Настроить локальный PostgreSQL и `.env`.
- [ ] Сгенерировать и вручную проверить Alembic-миграцию, включая `btree_gist`.
- [ ] Проверить главную страницу на ширинах 320, 375, 430, 1280, 1440 и 1920 px.
- [ ] Получить review от другого участника.
```


