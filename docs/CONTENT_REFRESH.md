# Zadania odświeżające — przygotowanie lokalne

Kod i szablon CDK są przygotowane lokalnie; stos aplikacji nie został wdrożony.
Utworzono osobno parametr YouTube w SSM (Standard, SecureString, eu-west-1).
Nie uruchomiono zadań odświeżania w AWS ani pobierania filmów. Lokalny podgląd
newsów powstał wcześniej przez osobno wywołane CLI; nie jest publikacją produkcyjną.
Źródłem newsów jest obecnie GOV.UK, bez kluczy API; Currents jest wyłączony, Marketaux wstrzymany. Zasady cache: [NEWS_SOURCES.md](NEWS_SOURCES.md). Harmonogramy produkcyjne nadal są wyłączone.

## Przepływ działania

1. EventBridge Scheduler planuje dwa osobne zadania o 00:00, 06:00, 12:00
   i 18:00 UTC. Przekazuje pierwotny czas terminu w polu `time`.
2. Handler odrzuca zdarzenie poza terminem lub starsze niż pięć minut,
   zanim otworzy klientów AWS. Nie uruchamia HTTP API aplikacji.
3. Tylko handler filmów odczytuje klucz YouTube przez SSM `GetParameter(WithDecryption=True)`.
   Akceptuje wyłącznie `SecureString`. Wartości nie trafiają do odpowiedzi
   ani komunikatów błędów. Klient SDK jest współdzielony, wartości kluczy
   są odczytywane ponownie przy każdym uruchomieniu.
4. Tworzy magazyn S3 i uruchamia istniejący `run_news_job` lub `run_video_job`.
   Wymagany jest wcześniej przygotowany stan `live`; worker nie tworzy go
   automatycznie i nie zeruje liczników. Filmy wymagają potwierdzonego budżetu.
5. Zadanie odświeża najstarsze dane jako pierwsze, pojedynczo. Przed każdym
   wywołaniem dostawcy zapisuje rezerwację próby w S3. Konflikt ETag wymaga
   ponownego odczytu; błąd niepewnego zapisu przerywa operację.
6. Dopiero przekazany callback `fetch` wywołuje istniejącą funkcję `fetch_live`,
   która wykonuje HTTP GET do dostawcy. `fetch` to funkcja przekazana jako
   argument, a nie osobny endpoint GET/POST aplikacji.
7. Wynik wraca do S3. Publiczne API nadal tylko odczytuje zapisane dane.

## Podział plików

- `app/content/credentials.py`: leniwy klient SSM, odczyt i walidacja sekretu.
- `app/content/refresh_runtime.py`: wymagane ustawienia i kontrola czasu.
- `app/news/refresh_handler.py`, `app/videos/refresh_handler.py`: wejścia Lambda,
  połączenie magazynu, sekretów i istniejących zadań; bezpieczny błąd końcowy.
- `infra/lib/content-refresh.ts`: dwie funkcje, logi i uprawnienia.
- `infra/lib/refresh-schedules.ts`: role Scheduler i dwa harmonogramy.
- `infra/lib/numervia-stack.ts`: podłączenie modułu do stosu.

## Konfiguracja kluczy — dopiero przed uruchomieniem AWS

Konfiguracja zakłada standardowe parametry SSM w eu-west-1 typu
`SecureString`, szyfrowane domyślnym kluczem `aws/ssm`:

| Nazwa parametru | Zadanie / status |
| --- | --- |
| `/numervia/providers/youtube` | Filmy — utworzony przez użytkownika |

CDK przechowuje wyłącznie te nazwy. Nie tworzy wartości sekretów i nie odczytuje
ich podczas synth. Nie przekazuj wartości w komendach terminala, Git ani `VITE_*`.
Rola newsów nie ma dostępu do SSM. Rola filmów ma `ssm:GetParameter` wyłącznie do parametru YouTube. Obie mają `s3:GetObject` oraz
`s3:PutObject` tylko do własnego pliku stanu. Publiczne API nie otrzymuje dostępu
SSM ani zapisu S3. Nie ma uprawnień do listowania lub usuwania danych.

Domyślny klucz `aws/ssm` jest współdzielony w koncie: nie zapewnia dodatkowej
izolacji KMS między rolami. Dostęp ograniczamy dokładnymi uprawnieniami SSM;
administrator konta może nadal zarządzać parametrami. Własny klucz KMS wymagałby
osobnej konfiguracji i przeglądu uprawnień.

## Ograniczenia uruchomienia

- Każda Lambda: Python 3.14, x86-64, 512 MB, timeout 150 sekund,
  maksymalnie jedno równoczesne wykonanie, logi przechowywane przez tydzień.
- Scheduler: elastyczne okno wyłączone, zero ponowień, maksymalny wiek 300 sekund.
- Asynchroniczna Lambda: zero ponowień błędów funkcji, wiek zdarzenia 300 sekund.
  Dostarczenie nadal może się powtórzyć, np. przy błędach usługi lub throttlingu;
  trwałe rezerwacje i kontrola czasu nadal są niezbędne.
- Role Scheduler mogą wywołać wyłącznie przypisaną funkcję; zaufanie ogranicza
  konto i grupa harmonogramów.
- `EnableContentRefresh` ma domyślną wartość `false`: harmonogramy są wyłączone.
  Włączenie wymaga ukończenia punktu 4 roadmapy, aktualnej paczki Lambda,
  przeglądu kosztów oraz osobno uzgodnionego wdrożenia.
- Klienci AWS mają ograniczone timeouty i jedną próbę SDK. Nie dodano ponowień
  HTTP dostawców. Nie włączaj logowania treści żądań HTTP ani środowiska.
- Błąd handlera jest celowo ogólny, żeby adres z tokenem lub odpowiedź SDK
  nie trafiły do logów Lambda. Błędy funkcji pozostają widoczne w metrykach AWS;
  wynik zadania zawiera wyłącznie statusy, liczbę prób i ostrzeżenie budżetowe.

## Sprawdzenie lokalne

Z katalogu `backend`, po aktywacji `.venv`:

```sh
python -m ruff check app tests
python -m pytest -q
```

Z katalogu `infra`, z zainstalowanymi zależnościami i istniejącą paczką Lambda:

```sh
node node_modules/typescript/bin/tsc
node --test tests/content-refresh.test.cjs
npx --no-install cdk synth --no-lookups
```

Testy korzystają z atrap AWS i dostawców; synth zapisuje lokalny szablon.
Aktualna paczka to `backend/build/lambda-next`; obie definicje Lambd w CDK wskazują
ten katalog. Budowanie: `backend/.venv/bin/python backend/scripts/build_lambda.py`
z głównego katalogu, z uruchomionym Docker Desktop. Weryfikacja obejmuje import
trzech handlerów i health HTTP 200 bez sieci. Powtarzać po zmianach backendu;
sam synth nie potwierdza aktualności paczki. Szczegóły: [DEPLOYMENT.md](DEPLOYMENT.md).

Źródła: [kontekst Scheduler](https://docs.aws.amazon.com/scheduler/latest/UserGuide/managing-schedule-context-attributes.html),
[ponowienia Lambda](https://docs.aws.amazon.com/lambda/latest/dg/invocation-async-error-handling.html),
[SecureString i KMS](https://docs.aws.amazon.com/systems-manager/latest/userguide/secure-string-parameter-kms-encryption.html).
