# Numervia — aktualna architektura

## Uruchomienie lokalne

React/Vite przekazuje `/api` do FastAPI na porcie 8000. Obliczenia kredytu wykonuje Python z Decimal. Endpointy newsów i filmów odczytują zapisany stan; wejście użytkownika nie uruchamia pobierania od dostawców. Lokalnie używane są pliki `.local`, a podglądy i demo mają ograniczony czas dostępności.

## Definicje AWS — jeszcze niewdrożone

```mermaid
flowchart TD
    Browser[Przeglądarka] --> CF[CloudFront i OAC]
    CF --> UI[Prywatny S3 frontendu]
    Browser --> API[Function URL i BackendApi]
    API --> Mortgage[Obliczenia Decimal]
    API --> State[Prywatny S3 stanu]
    Scheduler[Scheduler co 6 h UTC] --> News[NewsRefresh]
    Scheduler --> Videos[VideoRefresh]
    News --> Providers[Marketaux i Currents]
    Videos --> YouTube[YouTube API]
    News --> State
    Videos --> State
    News --> SSM[SSM SecureString]
    Videos --> SSM
```

| Funkcja | Handler | Uprawnienia do danych | Pamięć / timeout / współbieżność |
| --- | --- | --- | --- |
| BackendApi | `app.handler.handler` | Odczyt dwóch plików stanu S3, bez kluczy dostawców | 512 MB / 10 s / 2 |
| NewsRefresh | `app.news.refresh_handler.handler` | Odczyt i zapis news/state.json, odczyt dwóch parametrów dostawców | 512 MB / 150 s / 1 |
| VideoRefresh | `app.videos.refresh_handler.handler` | Odczyt i zapis videos/state.json, odczyt parametru YouTube | 512 MB / 150 s / 1 |

- Harmonogramy: 00:00, 06:00, 12:00 i 18:00 UTC, domyślnie wyłączone.
- `EnableContentRefresh` włącza oba harmonogramy jednocześnie. Oddzielne włączanie dodatków wymaga osobnej zmiany; nie zakładać, że zostało wdrożone.
- Stan S3: rezerwacje przed HTTP, warunkowe zapisy z ETag, inicjalizacja IfNoneMatch bez nadpisania istniejącego stanu i liczników. Zapis niepewny przerywa odświeżanie.
- Termin ważności snapshotu: maksymalnie 24 h. To limit produktu, nie zapewnienie praw do publikacji treści.
- CORS obsługuje FastAPI, z dokładnym originem CloudFront. Publiczny Function URL nie ma uwierzytelniania; CORS nie jest kontrolą dostępu dla klientów poza przeglądarką.
- Prywatne buckety S3: blokada publicznego dostępu, wymagane HTTPS, szyfrowanie S3-managed i zachowanie danych przy usunięciu stosu.

## Stan faktyczny

- [x] Kod, testy adapterów i szablon CDK sprawdzone lokalnie.
- [x] Parametr YouTube utworzony osobno w SSM, region eu-west-1; żadna wartość sekretu nie jest dokumentowana.
- [x] Zarejestrować numervia.net i potwierdzić strefę Route 53. Nie powiązano jeszcze domeny z CloudFront.
- [ ] Zrealizować [plan domeny](CUSTOM_DOMAIN.md): ACM us-east-1, alias CloudFront, rekordy A/AAAA w istniejącej strefie i nowy origin CORS. Obecne definicje CDK nadal korzystają z adresu CloudFront.
- [x] Lokalny licznik live filmów utworzony bez zapytań do YouTube.
- [ ] Utworzyć stan w S3 i wdrożyć aplikację po osobnym zatwierdzeniu. W AWS nie uruchomiono stosu aplikacji ani jego harmonogramów.
- [ ] Potwierdzić warunki produkcyjnych newsów; do tego czasu pozostają wyłączone.

## Budowanie i przyszłe aktualizacje

Docker służy tylko do instalacji bibliotek Linux x86-64 i kontroli paczki. CDK używa paczki ZIP z `backend/build/lambda-next`; nie wdrażamy kontenera do Lambdy. `build_lambda.py` nie publikuje na AWS, a GitHub push nie uruchamia CI/CD. Szczegóły w [DEPLOYMENT.md](DEPLOYMENT.md) i [CONTENT_REFRESH.md](CONTENT_REFRESH.md).
