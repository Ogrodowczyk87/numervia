# Numervia — paczka Lambda i przygotowanie wdrożenia

## Stan

- [x] Przygotować lokalne definicje CDK dla eu-west-1 (Ireland).
- [x] Utworzyć osobno parametr YouTube w Parameter Store jako Standard SecureString.
- [x] Zarejestrować numervia.net i potwierdzić publiczną strefę DNS; domena jeszcze nie kieruje na aplikację.
- [ ] Podłączyć domenę przez ACM/CloudFront/DNS i zaktualizować CORS; szczegóły: [CUSTOM_DOMAIN.md](CUSTOM_DOMAIN.md).
- [x] Przygotować i sprawdzić paczkę ZIP Lambdy przez Docker; Docker służy do budowania, nie jest metodą wdrożenia kontenera.
- [ ] Dokończyć stan produkcyjny S3, QA, przegląd uprawnień i kosztów.
- [ ] Wykonać osobno zatwierdzone bootstrap i deploy. Stos aplikacji nie jest wdrożony.
- [ ] Włączać produkcyjne newsy dopiero po wyjaśnieniu warunków dostawców. Kontynuować pozostałe przygotowania bez ich uruchamiania.

## Wymagania lokalne

- Git, środowisko Python 3.14 w `backend/.venv`, Node i zależności `infra`.
- Działający Docker Desktop: `docker info --format '{{.ServerVersion}}'`.
- Internet do pobrania obrazu i bibliotek. Nie przekazywać kontenerowi `.env`, kluczy API ani poświadczeń AWS.
- Polecenia budowania uruchamiać z głównego katalogu repozytorium. Skrypt sam ustala ścieżki na podstawie swojego położenia.

## Jedna komenda budowania

```sh
backend/.venv/bin/python -m ruff check backend/scripts
backend/.venv/bin/python backend/scripts/build_lambda.py
```

Skrypt wykonuje kolejno:

1. Tworzy nowy katalog roboczy w ignorowanym `backend/build`.
2. Instaluje wersje z `backend/requirements-lambda.lock.txt` w obrazie `public.ecr.aws/lambda/python:3.14`, platforma `linux/amd64`.
3. Kopiuje aktualną zawartość śledzonych przez Git plików `.py` z `backend/app`. Nowe moduły muszą być dodane do indeksu przed budowaniem; commit nie jest wymagany. `.env`, stan lokalny, testy i nieśledzone duplikaty nie są kopiowane.
4. Uruchamia `verify_lambda.py` w kontenerze z `--network none` i paczką tylko do odczytu. Sprawdza import wszystkich trzech handlerów i wywołanie health przez Mangum.
5. Po poprawnej weryfikacji zastępuje `backend/build/lambda-next`. Błąd instalacji lub weryfikacji zachowuje poprzednią paczkę; błąd końcowej zamiany uruchamia próbę przywrócenia poprzedniego katalogu.

Oczekiwane komunikaty:

```text
BackendApi: import OK
NewsRefresh: import OK
VideoRefresh: import OK
Health endpoint: HTTP 200
Lambda package check passed
Verified package ready: backend/build/lambda-next
```

Nie jest to pełny test integracji AWS ani test działania dostawców. Odczyt S3, SSM, role i harmonogramy wymagają późniejszego sprawdzenia po zatwierdzonym wdrożeniu. Nie uruchamiać równocześnie kilku procesów budowania tej samej paczki.

Wersje bibliotek są zapisane w lockfile, lecz tag obrazu Docker może się zmienić. To powtarzalna procedura, nie gwarancja identycznych bajtowo artefaktów. Nie kopiuje lokalnej macOS `.venv` do Lambdy.

`copy_lambda_app.py` pozostaje pomocniczą komendą do samego kopiowania; nie instaluje bibliotek i nie weryfikuje paczki. Zalecana ścieżka to pełny `build_lambda.py`.

## Sprawdzenie aplikacji i CDK

Z katalogu `backend`, przy aktywnej `.venv`:

```sh
python -m ruff check app tests scripts
python -m pytest -q
```

Z katalogu `infra`:

```sh
node node_modules/typescript/bin/tsc &&
node --test tests/content-refresh.test.cjs &&
npx --no-install cdk synth --no-lookups
```

Bezpośrednie uruchomienie kompilatora omija problem lokalnego skrótu `npx tsc`. Nie instalować osobnego pakietu `tsc`.

`backend-api.ts` i `content-refresh.ts` wskazują `backend/build/lambda-next`. CDK lokalnie przygotowuje artefakt ZIP dla trzech funkcji z różnymi handlerami. Synth nie wysyła paczki do AWS i nie tworzy zasobów. Informacja o nieustawionych feature flags CDK nie jest błędem kompilacji; przegląd flag pozostaje częścią przygotowania infrastruktury.

## Parametry i stan przed uruchomieniem

- [x] YouTube: `/numervia/providers/youtube`, Standard SecureString, domyślne `alias/aws/ssm`, eu-west-1. Zapisano tylko klucz; nie włączono pobierania filmów.
- [x] Utworzyć lokalny `.local/videos-live.json` z potwierdzonym budżetem 100/1/80 i historią prób. Nie usuwać go ani nie resetować, by odnowić limit.
- [ ] Przed pierwszym uruchomieniem zweryfikować aktualną historię i przygotować stan w S3 bez nadpisywania istniejących liczników. Lokalny plik nie jest automatycznie przesyłany przez skrypt budowania.
- [ ] Przygotować konfigurację newsów po wyjaśnieniu praw do cache i publicznego widoku. Kod zachowany; brak odpowiedzi dostawcy nie oznacza zgody.
- [ ] Przygotować osobny, uzgodniony sposób włączenia samych filmów, jeżeli newsy pozostaną wyłączone. Obecny parametr `EnableContentRefresh` steruje obydwoma harmonogramami — nie ustawiać go na `true` bez gotowości obu zadań.

Parametry SSM nie są częścią paczki, a CDK zapisuje wyłącznie ich nazwy. `VITE_*` jest publiczne; nie umieszczać tam sekretów. Szczegóły: [CONTENT_REFRESH.md](CONTENT_REFRESH.md).

## Późniejsza publikacja — nadal do wykonania

- [ ] Zamknąć wymagane punkty [roadmapy](AWS_ROADMAP.md) i uzyskać polecenie wdrożenia.
- [ ] Przejrzeć pełny szablon, zakres IAM, koszty, Billing i istniejący alarm budżetowy.
- [ ] Wykonać bootstrap/deploy dopiero po zatwierdzeniu. Push na GitHub nie uruchamia wdrożenia; pipeline CI/CD nie jest skonfigurowany.
- [ ] Zbudować frontend z rzeczywistym originem API i opublikować go w prywatnym S3 obsługiwanym przez CloudFront.
- [ ] Przy uploadzie ustawić `Cache-Control: no-cache` dla `index.html`, a `public, max-age=31536000, immutable` tylko dla assets z hashem w nazwie. Sama polityka cache CDK nie ustawia metadanych obiektów S3.
- [ ] Sprawdzić publiczne HTTPS, CORS, podstrony, kalkulator, widok mobilny i dopuszczone dodatki; potwierdzić nagłówki odpowiedzi.
- [ ] Zapisać adres publiczny, sposób aktualizacji frontendu, inwalidacji CloudFront i powrotu do poprzedniej wersji. Tych procedur nie zweryfikowano na wdrożeniu.
