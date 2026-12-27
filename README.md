# ooops-practice-11 — CI/CD с GitHub Actions и ArgoCD

Практическая работа №11: cloud-native HTTP-приложение, unit-тесты, Docker-образ,
CI с lint/test/build, публикация образа в Docker Hub и автоматическое развёртывание
в minikube через ArgoCD.

## Содержимое репозитория

| Путь | Описание |
| --- | --- |
| [`server/application.py`](server/application.py) | HTTP-сервер и тестируемый класс |
| [`server/test_application.py`](server/test_application.py) | Unit-тесты pytest |
| [`server/Dockerfile`](server/Dockerfile) | Образ приложения с непривилегированным пользователем |
| [`server/index.html`](server/index.html) | Страница, на которой проверяется выпуск новой версии |
| [`.github/workflows/cicd.yml`](.github/workflows/cicd.yml) | CI: pylint, pytest, сборка и интеграционный тест |
| [`.github/workflows/release.yml`](.github/workflows/release.yml) | CD: push в Docker Hub и обновление ветки `release` |
| [`.github/workflows/devops_course_pipeline.yml`](.github/workflows/devops_course_pipeline.yml) | Тестовый workflow GitHub Actions |
| [`server-k8s-manifests/`](server-k8s-manifests/) | Namespace, Deployment и LoadBalancer Service |
| [`argocd/application.yml`](argocd/application.yml) | Приложение ArgoCD, отслеживающее ветку `release` |
| [`screenshots/`](screenshots/) | Скриншоты выполнения работы |

## 1. Локальная проверка приложения

Из корня проекта:

```bash
python3 -m pip install --target /tmp/devops11-test-deps -r requirements.txt
PYTHONPATH=/tmp/devops11-test-deps \
  python3 -m pylint --disable=too-few-public-methods server/application.py
PYTHONPATH=/tmp/devops11-test-deps \
  python3 -m pytest -v
rm -rf /tmp/devops11-test-deps
```

> **Скриншот `01-local-tests.png`:** pylint без ошибок и два успешных
> теста pytest.

![Локальные проверки](screenshots/01-local-tests.png)

Проверка Docker-образа:

```bash
docker build -t devops-psu:local ./server
docker run -d --name devops-psu-local -p 18000:8000 devops-psu:local
curl http://127.0.0.1:18000
docker rm -f devops-psu-local
```

В ответе должен отображаться HTML со строкой `Hello, v1`.

## 2. GitHub и Docker Hub

Создайте на GitHub **публичный** репозиторий `ooops-practice-11` без README.
На Docker Hub создайте публичный репозиторий `devops-psu` и access token с правом
записи. В манифесте указан Docker Hub-пользователь `speicherleck`; если ваш логин
другой, замените его:

```bash
sed -i 's/speicherleck\/devops-psu/ВАШ_ЛОГИН\/devops-psu/g' \
  server-k8s-manifests/devops-psu.yml
```

В GitHub откройте **Settings → Secrets and variables → Actions → New repository secret**
и добавьте:

* `DOCKER_USERNAME` — логин Docker Hub;
* `DOCKER_TOKEN` — access token Docker Hub.

> **Скриншот `02-github-secrets.png`:** список двух Actions Secrets.
> Сам токен на скриншоте должен быть скрыт интерфейсом GitHub.

![Секреты GitHub Actions](screenshots/02-github-secrets.png)

Первый коммит и отправка основной ветки:

```bash
git init -b main
git add .
git commit -m "Initial CI/CD application"
git remote add origin git@github.com:speicherleck/ooops-practice-11.git
git push -u origin main
```

Push в `main` запускает `Publish Docker image`: образ отправляется в Docker Hub,
а workflow записывает timestamp в Deployment и публикует манифесты в ветку `release`.

> **Скриншот `03-initial-release.png`:** успешные запуски начальных workflows
> в Actions. После их завершения в репозитории появляется ветка `release`.

![Первый релиз](screenshots/03-initial-release.png)

> **Скриншот `04-dockerhub-image.png`:** репозиторий `devops-psu`
> на Docker Hub с тегами `latest` и SHA коммита.

![Образ в Docker Hub](screenshots/04-dockerhub-image.png)

При ошибке авторизации проверьте имена Secrets и права Docker Hub token.

## 3. CI в ветке dev и Pull Request

Создайте ветку `dev` и подготовьте вторую версию страницы:

```bash
git checkout -b dev
sed -i 's/Hello, v1/Hello, v2/' server/index.html
git add server/index.html
git commit -m "Prepare version 2"
git push -u origin dev
```

Push запускает workflow `LINT-TEST-BUILD-CHECK` с тремя jobs:
`lint`, `unit-tests`, затем зависимый `build-test`.

> **Скриншот `05-dev-ci.png`:** все три CI jobs успешны; на странице
> `build-test` виден ответ curl с `Hello, v2`.

![CI в dev](screenshots/05-dev-ci.png)

Откройте Pull Request из `dev` в `main`. Дождитесь зелёных проверок, но merge пока
можно не выполнять — сначала подключите ArgoCD, чтобы увидеть всю цепочку доставки.

> **Скриншот `06-pull-request.png`:** Pull Request `dev → main`
> с описанием изменения и успешными проверками.

![Pull Request](screenshots/06-pull-request.png)

Дополнительно в **Settings → Branches** можно защитить `main`: разрешить изменения
только через Pull Request и требовать прохождение проверок.

## 4. Установка ArgoCD

Освободите кластер от ресурсов предыдущей работы и запустите minikube:

```bash
helm uninstall promgra 2>/dev/null || true
kubectl delete -k ../ooops-practice-10/flask-redis-kustomize/overlays/dev || true
kubectl delete -k ../ooops-practice-10/flask-redis-kustomize/overlays/prod || true
kubectl delete pvc prometheus-data grafana-data 2>/dev/null || true
minikube start --driver=docker --cpus=2 --memory=3072mb
```

Установите ArgoCD:

```bash
kubectl create namespace argocd
kubectl apply -n argocd -f https://raw.githubusercontent.com/argoproj/argo-cd/stable/manifests/install.yaml
kubectl wait --for=condition=Available deployments --all -n argocd --timeout=300s
kubectl get pods -n argocd
```

> **Скриншот `07-argocd-pods.png`:** все поды ArgoCD в `Running`
> и Ready.

![Установка ArgoCD](screenshots/07-argocd-pods.png)

Получите начальный пароль администратора:

```bash
kubectl -n argocd get secret argocd-initial-admin-secret \
  --template='{{.data.password}}' | base64 -d; echo
```

Опубликуйте ArgoCD через LoadBalancer:

```bash
kubectl patch svc argocd-server -n argocd \
  -p '{"spec":{"type":"LoadBalancer","externalIPs":["192.168.122.95"]}}'
minikube tunnel --bind-address 192.168.122.95
```

Последнюю команду оставьте работать в отдельном терминале. С хоста откройте
`https://192.168.122.95`, подтвердите исключение для самоподписанного сертификата
и войдите как `admin`.

> **Скриншот `08-argocd-login.png`:** стартовая страница ArgoCD
> после успешного входа.

![Вход в ArgoCD](screenshots/08-argocd-login.png)

## 5. Подключение приложения к ArgoCD

В [`argocd/application.yml`](argocd/application.yml) уже указаны публичный GitHub
репозиторий, ветка `release`, каталог `server-k8s-manifests` и автоматическая
синхронизация. Примените манифест:

```bash
kubectl apply -f argocd/application.yml
kubectl get applications -n argocd
kubectl get pods,svc -n devops-psu
```

ArgoCD скачивает манифесты из GitHub, создаёт namespace и запускает приложение.
В WebUI приложение должно перейти в `Synced` и `Healthy`.

> **Скриншот `09-argocd-application.png`:** карточка и дерево ресурсов
> `devops-psu` в ArgoCD со статусами Synced/Healthy.

![Приложение в ArgoCD](screenshots/09-argocd-application.png)

Проверьте первую версию:

```bash
curl http://192.168.122.95:12345
```

С хоста откройте `http://192.168.122.95:12345`.

> **Скриншот `10-app-v1.png`:** страница `Hello, v1` и Service
> `service-devops` с портом 12345.

![Первая версия приложения](screenshots/10-app-v1.png)

## 6. Полная проверка CI/CD

Вернитесь к Pull Request из шага 3 и выполните **Merge** после успешных проверок.
Далее цепочка автоматическая:

1. Push в `main` запускает `release.yml`.
2. GitHub Actions собирает и публикует новый образ в Docker Hub.
3. Workflow обновляет `release-date` в манифесте и отправляет ветку `release`.
4. ArgoCD замечает новый коммит и синхронизирует Deployment.
5. Kubernetes делает Rolling Update на образ с новой страницей.

> **Скриншот `11-release-after-merge.png`:** merged Pull Request
> с успешными проверками; merge в `main` запускает release workflow.

![Релиз после merge](screenshots/11-release-after-merge.png)

Проверка rollout:

```bash
kubectl rollout status deployment/devops-psu -n devops-psu
kubectl get deploy devops-psu -n devops-psu \
  -o jsonpath='{.spec.template.metadata.labels.release-date}{"\n"}'
curl http://192.168.122.95:12345
```

> **Скриншот `12-argocd-synced-v2.png`:** история ArgoCD с двумя
> ревизиями и автоматическим развёртыванием нового релиза.

![ArgoCD после релиза](screenshots/12-argocd-synced-v2.png)

> **Скриншот `13-app-v2.png`:** браузер или curl с `Hello, v2`
> по адресу приложения на порту 12345.

![Вторая версия приложения](screenshots/13-app-v2.png)

## Результат

* push в `dev` запускает lint, unit-тесты и интеграционную проверку Docker-образа;
* merge в `main` публикует образ `latest` и образ с SHA коммита в Docker Hub;
* ветка `release` автоматически получает манифест с новым timestamp;
* ArgoCD отслеживает Git и синхронизирует приложение в Kubernetes;
* изменение `Hello, v1` → `Hello, v2` проходит всю цепочку без ручного `kubectl apply`
  манифестов приложения.

Для очистки стенда:

```bash
kubectl delete -f argocd/application.yml
kubectl delete namespace devops-psu
kubectl delete namespace argocd
```
