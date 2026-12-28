# Numervia — plan pierwszego wdrożenia na AWS

## Decyzja o publikacji

- [x] Wstrzymać deploy na czas decyzji użytkownika o architekturze i akceptowanym ryzyku kosztów. Commit i push zapisują pracę, nie uruchamiają wdrożenia.
- [x] Potwierdzić lokalny wynik przebudowania paczki: trzy handlery importują się, health HTTP 200, lambda-next gotowe. Kontrole: 463 testy backendu, 87 frontendu, 11 infrastruktury TypeScript i 10 infrastruktury Python; lint, build i synth poprawne.
- [x] Odnotować potwierdzenie użytkownika, że limit Concurrent executions w Ireland wzrósł do 1000. Przed przyszłym deployem ponownie odczytać aktualny limit; ustawienia funkcji pozostają 2/1/1/1.
- [ ] Przed wznowieniem publikacji zdecydować o zabezpieczeniu kosztów ruchu CloudFront. Własny CostShutdown i alarmy API nie zapewniają twardego maksymalnego rachunku; klasyczne konto nie ma potwierdzonej dostępności nowego Spend Limit.

## Zmiana źródła newsów — zakres bieżącego zadania

- [x] Wyłączyć Currents Free z powodu niedozwolonego wspólnego cache; blokować stare karty i nowe wywołania.
- [x] Wstrzymać Marketaux do pisemnego potwierdzenia, bez resetowania historii prób.
- [x] Zastąpić źródło feedami GOV.UK HM Treasury i mieszkalnictwa: cache nagłówków, dat i linków, bez zdjęć, z atrybucją OGL.
- [x] Podłączyć opcjonalne zdjęcia prowadzące z GOV.UK Content API, bez Pexels: do 3 odczytów metadanych na sekcję, z trwałymi rezerwacjami i wspólnym limitem 40/24 h. Wpisy bez zdjęcia zachowują placeholder; szczegóły: [NEWS_IMAGES.md](NEWS_IMAGES.md).
- [x] Zachować ETag, S3, trwałe rezerwacje i harmonogram 6 h; usunąć dostęp news-workera do SSM. Sprawdzić testy parsera, migracji i zablokowanych źródeł.
- [x] Przebudować i zweryfikować paczkę Lambda po zmianie źródła newsów i obsługi zdjęć GOV.UK.
- [ ] Przygotować stan produkcyjny S3. Harmonogramy pozostają wyłączone do zatwierdzonego wdrożenia.
- [ ] Opcjonalnie przywrócić Marketaux dopiero po potwierdzeniu warunków. Brak odpowiedzi nie blokuje GOV.UK.

Szczegóły: [NEWS_SOURCES.md](NEWS_SOURCES.md).

## Ochrona przed nadmiernym ruchem API

- [x] Przygotować trzy alarmy UrlRequestCount dla BackendApi: 120/min, 1000/h, 5000/dobę według okresów CloudWatch. Podłączyć istniejące zatrzymanie Numervii, bez automatycznego wznowienia. Testy lokalne poprawne; bez wdrożenia.
- [x] Wyjaśnić ograniczenia: opóźnienia reakcji, dalsze koszty przechowywania/DNS i ruch CloudFront bez wywołań API. Dokumentacja: [API_TRAFFIC_GUARD.md](API_TRAFFIC_GUARD.md).
- [ ] Przed publikacją rozstrzygnąć zabezpieczenie transferu/ruchu frontendu CloudFront; alarmy API nie obejmują pobierania samych plików.
- [ ] Po osobnym poleceniu wdrożyć i zweryfikować metryki, dostarczenie powiadomień, kontrolowane wyłączenie oraz przywracanie. Do tego czasu ochrona pozostaje nieaktywna.

## Główne etapy do odhaczenia

Ukończono lokalnie 5 z 8 głównych etapów: punkty 1, 2, 3, 5 i 6 w uzgodnionym zakresie lokalnym. Pozostają punkty 4, 7 i 8. Punkt 4 jest częściowo wykonany; produkcyjne newsy pozostają wyłączone. Certyfikat ACM dla numervia.net w us-east-1 ma status Issued; konfiguracja CloudFront, Alias A/AAAA, CORS i FrontendUrl jest przygotowana oraz sprawdzona lokalnie. Pozostaje finalny przegląd infrastruktury, uprawnień i kosztów przed wdrożeniem. Kontrolę publicznej wersji po wdrożeniu wykonujemy osobno; lokalne QA jej nie zastępuje. Odhaczenie oznacza przygotowanie i sprawdzenie lokalne, nie uruchomienie zasobów AWS. Szczegółowa lista znajduje się poniżej.

- [x] **1. Dokończyć aktualizowanie stanu w S3.** Gotowe lokalnie: odczyt z ETag, zapis warunkowy, rezerwacje prób, obsługa konfliktów oraz jawna inicjalizacja bez nadpisywania istniejącego stanu. Sprawdzone testami na atrapach; pełny backend: 372 testy i Ruff poprawne. Bez wdrożenia AWS.
- [x] **2. Dodać zadania odświeżające i harmonogramy — GOTOWE LOKALNIE.** Handlery newsów i filmów, odczyt SecureString z SSM, ograniczone role, dwie Lambdy i harmonogramy co 6 h UTC z kontrolą czasu oraz ponowień. Harmonogramy domyślnie wyłączone; bez zasobów AWS i wywołań live. Backend: 411 testów i Ruff; kompilacja, test infrastruktury i synth poprawne. Instrukcja: docs/CONTENT_REFRESH.md. Utworzenie sekretów i stanu live oraz włączenie zadań pozostają częścią przygotowania i wdrożenia.
- [x] **3. Sprawdzić endpoint filmów w trybie S3 — GOTOWE LOKALNIE.** Dwa przypadki poprawnego odczytu (komplet i część kategorii), siedem przypadków błędów stanu/S3 oraz sześć błędów konfiguracji. Potwierdzono odpowiedzi 200/503, brak lokalnego fallbacku, zapisu S3 i wywołań YouTube. Pełny backend: 426 testów i Ruff poprawne; testy na atrapach, bez AWS.
- [ ] **4. Przygotować dane produkcyjne.** Zainicjalizować stan live i licznik YouTube po sprawdzeniu dostępnego limitu, potwierdzić warunki publikowania newsów, przygotować klucz YouTube jako parametr SSM SecureString; GOV.UK nie wymaga klucza i wyłączyć domyślne demo. Wartości sekretów pozostają poza repozytorium.
- [x] W ramach punktu 4 potwierdzić limit Search Queries YouTube: 100/dzień, bieżące wykorzystanie 0; użytkownik potwierdził brak innych wywołań projektu w ostatnich 24 godzinach. Utworzyć i zweryfikować lokalny stan videos-live.json: tryb live, budżet 80, potwierdzony limit, zero prób. Nie pobrano filmów; lokalny plik pozostaje poza Gitem. Stan produkcyjny w S3 nie został utworzony.
- [x] W ramach punktu 4 utworzyć w eu-west-1 parametr /numervia/providers/youtube jako Standard SecureString z alias/aws/ssm. Potwierdzono komunikatem konsoli; wartość pozostaje poza kodem, dokumentacją i Git. Nie uruchomiono Lambdy ani odświeżania.
- [x] W ramach punktu 4 podjąć decyzję o źródłach: GOV.UK dopuszcza feedy/cache (szczegóły powyżej). Historyczny problem planów Free: Currents nie obejmuje domyślnie tymczasowego cache, a ogólne warunki Marketaux nie potwierdzają planowanego zakresu. Nie włączać Currents; Marketaux wymaga osobnego potwierdzenia przed ewentualnym powrotem. Źródła: [Currents](https://currentsapi.services/en/product/price), [Marketaux](https://www.marketaux.com/tos).
- [x] **5. Przebudować paczkę Lambda — GOTOWE LOKALNIE.** build_lambda.py instaluje zależności, kopiuje śledzone pliki Pythona i uruchamia verify_lambda.py bez sieci; dopiero po sprawdzeniu zastępuje backend/build/lambda-next. Trzy handlery importują się, health zwraca 200. CDK wskazuje nową paczkę; Ruff, test infrastruktury, kompilacja i synth poprawne. Instrukcja: docs/DEPLOYMENT.md. Bez wdrożenia i automatycznego deploy po pushu.
- [x] **6. Zamknąć kontrolę jakości — GOTOWE LOKALNIE W UZGODNIONYM ZAKRESIE.** ESLint bez wyłączeń reguł, 86 testów frontendu, TypeScript i build poprawne. Usunięto nieużywane importy; poprawiono stan newsów i podział motywu. Użytkownik potwierdził działanie strony, tła oraz widoku mobilnego. npm audit: 0 zgłoszonych podatności we frontendzie i infra po aktualizacjach bez --force; kompilacja CDK, test infrastruktury i synth poprawne. Dalsze dopracowanie tła odłożone; pomiar wydajności obrazów, konkretny model telefonu i ponowna kontrola widgetów/ResizeObserver nie zostały osobno udokumentowane — sprawdzić przy kontroli publicznej wersji. Informacja jsdom dotyczy wydajności testów; znane ostrzeżenie backendu Starlette/httpx pozostaje osobnym punktem.
- [ ] **7. Przejrzeć finalną infrastrukturę i koszty.** Obsługa numervia.net przygotowana lokalnie: istniejący certyfikat ACM, CloudFront, Alias A/AAAA, CORS i FrontendUrl; kompilacja, test infrastruktury i synth poprawne. Wycena obecnego stacka z bootstrapem i ochroną kosztów została przeliczona: przy 1000 wizyt około 1,01 USD bez odświeżeń lub 1,09 USD z oboma zadaniami, przed podatkiem i bez dostępnych pul. Cel użytkownika: około £3 miesięcznie poza rejestracją domeny. Zaakceptowane progi to ostrzeżenie 5 USD i próba zatrzymania przy 10 USD; pozostaje potwierdzenie zakresu alarmu konta i aktywacja ochrony po wdrożeniu. Plan: docs/CUSTOM_DOMAIN.md.
- [x] W ramach punktu 7 ograniczyć logowanie trzech Lambd do własnych grup oraz przygotować lokalny budżet Project=Numervia: ostrzeżenie po 5 USD, próba wyłączenia po 10 USD (trzy Lambdy, dwa harmonogramy, CloudFront); odrębna funkcja, SNS, ograniczone IAM, ponowienia i kolejka błędów. Testy infrastruktury i funkcji na atrapach poprawne. To nie gwarantuje limitu 20 USD; szczegóły docs/COST_GUARD.md.
- [ ] W ramach punktu 7 aktywować tag kosztowy Project w Billing, potwierdzić subskrypcje e-mail, widoczność kosztów oraz po zatwierdzonym wdrożeniu przetestować wyłączenie i ręczne przywracanie. Nie oznaczać zabezpieczenia jako aktywnego przed tym sprawdzeniem.
- [x] W ramach punktu 7 przeliczyć koszty aktualnej infrastruktury przy małym ruchu, z DNS, czterema Lambdami, CloudFront Function, SNS/SQS i artefaktami bootstrap. Wynik i założenia: docs/COSTS.md. To model, nie maksymalny rachunek.
- [x] Zachować zaakceptowane przez użytkownika progi ochrony 5/10 USD. Opóźnienia Billing i opłaty poza filtrem oznaczają brak gwarantowanego twardego limitu.
- [x] Sprawdzić logowanie AWS CLI profilem numervia i wykonać bootstrap w eu-west-1; sukces potwierdzony przez użytkownika. Domyślna rola wykonawcza CloudFormation ma AdministratorAccess; role Lambd aplikacji pozostają ograniczone. Nie wdrożono stacka aplikacji.
- [x] Użytkownik potwierdził wzrost Concurrent executions do 1000 w Ireland; przed przyszłym deployem zweryfikować odczytem AWS. Rezerwacje funkcji pozostają łącznie 5.
- [ ] **8. Zatwierdzić i wykonać pierwsze wdrożenie.** Po ukończeniu przygotowań uzyskać wyraźne polecenie deploy (bootstrap już ukończono), opublikować frontend z właściwym adresem API oraz sprawdzić publiczną stronę. Harmonogramy włączyć dopiero po przygotowaniu stanu live, sekretów i aktualnej paczki Lambda oraz potwierdzeniu limitów i warunków dostawców.

## Zasady korzystania z planu

- Cel: opublikować kalkulator, newsy i filmy, a następnie aktualizować aplikację pod tym samym adresem.
- Prowadzić wyłącznie listę punktów i ich statusów, bez dziennika realizacji.
- Odhaczać zadania po sprawdzeniu wyniku; zachowywać przy punktach istotne ograniczenia i wyniki weryfikacji.
- Przed pracą przeczytać `AGENTS.md`, `PROJECT_PLAN.md` i sprawdzić stan repozytorium.
- Realizować tylko uzgodnione zadanie. Kod aplikacji użytkownik edytuje sam z pomocą asystenta, chyba że wyraźnie zleci zmianę.
- Tworzenie zasobów AWS, wdrożenie, zmiany uprawnień, usuwanie zasobów, commit i push wymagają wyraźnego polecenia.
- Chronić sekrety; nie korzystać z płatnych zewnętrznych API.
- Bootstrap CDK w Ireland ukończony; stack aplikacji nadal niewdrożony; osobno utworzono parametr YouTube w SSM, zarejestrowano numervia.net z publiczną strefą DNS oraz wydano certyfikat ACM po dodaniu rekordu walidacji DNS. Harmonogramy są domyślnie wyłączone; brak odpowiedzi dostawców nie wstrzymuje lokalnego QA, ale produkcyjne newsy pozostają wyłączone.

### 1. Sprawdzenie obecnej aplikacji — GOTOWE (14 listopada 2026)

- [x] Uruchomić istniejące testy backendu i kontrolę Ruff.

- [x] Uruchomić istniejące testy frontendu, sprawdzanie TypeScript i build; sprawdzić dostępność konfiguracji ESLint.

- [x] Zapisać wyniki i listę problemów wymagających poprawy przed publikacją.

- [x] Skonfigurować i uruchomić ESLint frontendu: eslint.config.js, npm run lint z --max-warnings 0. Usunięto 73 nieużywane importy z 24 plików testów; naprawiono hook newsów i rozdzielono ThemeProvider, ThemeContext oraz useTheme. Lint, 86 testów i build poprawne.

- [ ] Sprawdzić zgodność zależności testowych Starlette/httpx przed usunięciem ostrzeżenia TestClient.

### 2. Sprawdzenie wyglądu i obsługi — GOTOWE LOKALNIE (14 listopada 2026)

- [x] Sprawdzić układ przy szerokościach telefonu i komputera: 320, 375, 768 i 1440 px w Chrome.

- [x] Sprawdzić formularz, wyniki, wykres, tabelę, menu, stany ładowania i błędy.

- [x] Sprawdzić obsługę klawiaturą, widoczny fokus i przewijanie tabeli.

- [x] Przyjąć potwierdzenie użytkownika, że lokalna strona, tło i widok mobilny działają. Nie odnotowano modelu fizycznego telefonu ani osobnego wyniku ponownej kontroli widgetów/ResizeObserver; te szczegóły pozostają do potwierdzenia w publicznej wersji.

- [x] Ocenić rozmiary obrazów z raportu buildu: tło około 1,45 MB, logo około 262 kB. Wzmocnić widoczność tła light mode przez mniejsze krycie nakładki; użytkownik zaakceptował efekt i odłożył dalsze dopracowanie. Nie wykonano osobnego pomiaru czasu pobierania na sieci mobilnej; optymalizacja i pomiar pozostają zadaniem po uruchomieniu wersji próbnej.

- [x] Ocenić ostrzeżenie o rozmiarze paczki z Recharts (LL-047) i zapisać decyzję.

- [x] Poprawić wykryte problemy i zapisać wyniki QA dla LL-048 w [UI_QA.md](UI_QA.md).

### 3. Ustalenie zakresu pierwszej publikacji — GOTOWE (14 listopada 2026)

- [x] Potwierdzić kalkulator hipoteczny jako podstawę pierwszej wersji.

- [x] Sprawdzić gotowość newsów i filmów, w tym limity zapisane w kodzie, cache i zachowanie przy błędach. Wyniki w [RELEASE_SCOPE.md](RELEASE_SCOPE.md); rzeczywiste plany dostawców wymagają weryfikacji przed publikacją dodatków.

- [x] Uzgodnić, czy newsy i filmy publikujemy teraz, czy odkładamy do następnej aktualizacji. Użytkownik wybrał publikację obu dodatków po przygotowaniu wspólnego cache i limitów.

### 4. Przygotowanie aplikacji do AWS — KOD GOTOWY, WARUNKI LIVE OTWARTE

- [x] Przygotować osobny lokalny podgląd z jednorazowo pobranych prawdziwych nagłówków, źródeł i linków; zachować datę pobrania i oznaczenie archiwalnego podglądu. Pobieranie wyłącznie przez trwały licznik prób i po sprawdzeniu dostępnego budżetu. Nie pobierać pełnych artykułów. Czas przechowywania treści i obrazów uzgodnić z warunkami dostawców; nie zakładać bezterminowego cache.

- [ ] Przed publikacją wyłączyć lokalny podgląd archiwalny i zastąpić syntetyczne karty w domyślnym widoku rzeczywistym, kontrolowanie odświeżanym cache. Demo pozostawić wyłącznie jako jawnie wybraną opcję developerską/testową; brak danych live ma pokazywać uczciwy stan niedostępności. Nie wyłączać produkcyjnego limitu wieku 24 h.

- [x] Zaimplementować lokalnie trwały stan newsów, metadane aktualności, budżety prób i kontrolowane odświeżanie według NEWS_CACHE_DESIGN.md, z testami restartów i awarii. Wyniki: [NEWS_LOCAL_CACHE.md](NEWS_LOCAL_CACHE.md).

- [x] Podłączyć endpoint i frontend newsów do trwałego magazynu; pokazać daty, oznaczenie demo i starszych danych oraz usuwać wygasłe karty. Odczyt API nie wywołuje dostawców.

- [x] Przygotować lokalną logikę wspólnego cache i limitów filmów: trwałe rezerwacje każdego wyszukiwania, maksymalny wiek 24 h, odświeżanie oraz testy restartów, współbieżności i awarii. Wyniki: [VIDEO_LOCAL_CACHE.md](VIDEO_LOCAL_CACHE.md).

- [x] Podłączyć endpoint i frontend filmów do trwałego magazynu; pokazać datę i demo, usuwać wygasłe karty oraz odtwarzacz. Odczyt API nie wywołuje YouTube.

- [x] Sprawdzić lokalne zmiany w newsach i filmach: 239 testów backendu, 73 frontendu, Ruff, TypeScript i build poprawne; demo w Chrome przy 320/1440 px sprawdzone.

- [x] Potwierdzić rzeczywisty limit projektu YouTube i koszt search.list: zrzut użytkownika z 14 listopada 2026 pokazuje Search Queries per day = 100, wykorzystanie 9; koszt 1 w koszyku Search Queries zgodnie z dokumentacją. Wybrano budżet Numervii 80 wyszukiwań w ostatnich 24 h przy planie 12/dobę.

- [ ] Zainicjalizować osobny trwały stan live filmów z daily_quota=100, cost_per_search=1 i request_budget=80 po potwierdzeniu odnowienia limitu lub 24 h bez innych wywołań. Nie zerować istniejących rezerwacji; samo potwierdzenie limitu nie potwierdza pustego licznika.

- [x] Potwierdzić plany kont: użytkownik potwierdził Free dla Marketaux i Currents; YouTube potwierdzony zrzutem. Przejrzano aktualne cenniki i warunki publiczne, dodano link atrybucji Currents. Ustalenia: [AWS_APP_PREPARATION.md](AWS_APP_PREPARATION.md).

- [x] Sprawdzić interfejs z danymi demo oraz rzeczywiście załadowanymi widgetami TradingView w Chrome przy 320/375/768/1440 px; brak przewijania poziomego strony.

- [ ] Wyjaśnić zakres publicznego użycia nagłówków, obrazów i cache 24 h w planach newsów przed uruchomieniem danych live. Przegląd publicznych źródeł nie potwierdza dodatkowych praw wydawców ani nieudostępnionych warunków kont.

- [x] Przygotować adapter Mangum uruchamiający FastAPI w Lambda: app.handler.handler, testy payload v2 dla health, walidacji i obliczeń, zgodność z Pythonem 3.14.

- [x] Dodać VITE_API_BASE_URL dla wszystkich klientów API. Proxy Vite pozostaje opcją lokalną; produkcyjny build korzysta ze skonfigurowanego originu backendu.

- [x] Przygotować CORS: ALLOWED_ORIGINS, dokładne originy, bez wildcard i credentials; testy preflight oraz odrzuconych originów. W konfiguracji CDK backendu ustawiono dokładny origin https://numervia.net; działanie publiczne pozostaje do sprawdzenia po wdrożeniu.

- [x] Opisać konfigurację środowiska w .env.example, README i AWS_APP_PREPARATION.md; nie dodano sekretów ani kluczy do frontendu.

- [x] Sprawdzić działanie aplikacji po zmianach: 249 testów backendu, 81 frontendu, Ruff, TypeScript i build poprawne; rzeczywisty przepływ przeglądarka → osobny backend sprawdzony lokalnie.

### 5. Konto AWS i koszty — W TOKU (15 listopada 2026)

- [ ] Sprawdzić plan konta, Free Tier, kredyty i bieżące opłaty. Użytkownik korzysta z IAM bez potwierdzonego dostępu do Billing; sprawdzenie pozostaje dla właściciela konta przed wdrożeniem. Nie zmieniano uprawnień.

- [x] Wybrać region i wstępnie oszacować koszty w `docs/COSTS.md`: Europe (Ireland), eu-west-1. Model 1000 wizyt i 3000 wywołań API/miesiąc: około 0,46 USD przed podatkami, bez dostępnych bezpłatnych pul; założenia wymagają pomiarów.

- [x] Uwzględnić Lambda, S3, CloudFront, logi, transfer oraz zasoby CDK bootstrap w modelu; ponowić wycenę po cdk synth.

- [x] Uwzględnić cache newsów i filmów, dwie funkcje odświeżające i dwa harmonogramy; model obejmuje pełny wybrany zakres.

- [ ] Sprawdzić zakres istniejącego alarmu budżetowego zgłoszonego przez użytkownika: czy obejmuje Numervię, jest aktywny i ma właściwego odbiorcę. Jeśli tak, wykorzystać go; nowy alert tworzyć tylko w razie potrzeby i po wyraźnym poleceniu. Samo istnienie alarmu nie potwierdza jego filtrów ani nie zatrzymuje wydatków.

- [x] Zarejestrować numervia.net i potwierdzić utworzenie publicznej strefy Route 53; potwierdzenie konsoli i e-mail użytkownika. Cena ofertowa 17 USD/rok oraz strefa 0,50 USD/miesiąc, przed podatkami; hosting osobno.

- [ ] Sprawdzić datę wygaśnięcia i auto-renew domeny; nie potwierdzono ustawienia odnowienia.

### 6. Przygotowanie infrastruktury w kodzie — W TOKU (15 listopada 2026)

- [x] Przygotować AWS CDK v2 w infra: package.json i lockfile, tsconfig.json, cdk.json, bin/numervia.ts oraz lib/numervia-stack.ts. Zależności są w infra; usunięto duplikat pakage.json. CDK CLI 2.1148.1 działa.

- [x] Opisać prywatny S3 frontendu: blokada dostępu publicznego, BucketOwnerEnforced, szyfrowanie S3-managed, wymuszenie HTTPS i RemovalPolicy.RETAIN.

- [x] Opisać CloudFront z OAC i podpisywaniem SigV4, odczytem S3 ograniczonym do tej dystrybucji, przekierowaniem na HTTPS, kompresją, PriceClass_100 i index.html jako domyślnym dokumentem.

- [x] Dodać CfnOutput FrontendUrl. Adres zostanie wyliczony przy przyszłym wdrożeniu; nie jest jeszcze działającą stroną.

- [x] Przygotować requirements-lambda.lock.txt i lokalną paczkę backend/build/lambda-next w kontenerze AWS Python 3.14 dla Linux x86_64. Użytkownik potwierdził import handlera i symulację health payload v2: HTTP 200, {"status":"ok"}. Paczka build jest ignorowana przez Git.

- [x] Opisać Lambda API w osobnym infra/lib/backend-api.ts i podłączyć do stacka: Python 3.14, x86_64, app.handler.handler, paczka z fromAsset i dokładny origin https://numervia.net dla CORS w FastAPI.

- [x] Dodać Function URL w osobnym backend-url.ts oraz output BackendUrl. Sprawdzono AuthType NONE, uprawnienia InvokeFunctionUrl z FunctionUrlAuthType NONE i InvokeFunction z InvokedViaFunctionUrl=true, output oraz brak drugiej konfiguracji CORS. Nie wdrożono publicznego API.

- [x] Opisać prywatny ContentStateBucket w osobnym content-state.ts i podłączyć do stacka: blokada dostępu publicznego, szyfrowanie S3-managed, HTTPS, RETAIN.

- [x] Opisać w content-state-access.ts odczyt API: tylko s3:GetObject dla news/state.json i videos/state.json, bez zapisu, usuwania i listowania; sprawdzono lokalny szablon IAM.

- [x] Dodać Boto3 do pyproject.toml i obu plików lock; wersje zgodne z lokalnym środowiskiem, pip check bez konfliktów.

- [x] Dodać content/s3_reader.py: odczyt bajtów, limit 1 MiB, zamknięcie strumienia i wspólny wyjątek błędu. Pierwszy test sprawdza treść, argumenty i zamknięcie strumienia bez AWS.

- [x] Sprawdzić czytnik S3: 7 przypadków obejmuje poprawny odczyt, brak pliku, odmowę dostępu, granicę 1 MiB, deklarowane i faktyczne przekroczenie limitu oraz przerwany odczyt; zamknięcie strumienia i przyczyny błędów sprawdzone bez AWS.

- [x] Zaimplementować adaptery S3NewsStore i S3VideoStore z walidacją modeli oraz 10 przypadkami testowymi: 4 dla newsów i 6 dla filmów. Commit 2a3d132 wysłany na GitHub.

- [x] Dodać osobny plik content/readers.py z protokołami NewsReader i VideoReader; import i Ruff poprawne.

- [x] Uporządkować backend w pakiety content, news i videos; poprawić importy, komendy CLI i ścieżki do dotychczasowego backend/.local. Po zmianie 283 testy backendu i Ruff poprawne.

- [x] Zastosować NewsReader/VideoReader w funkcjach odczytu read_feed/read_videos. Ruff poprawny; użytkownik potwierdził 277 testów backendu bez błędów (jedno ostrzeżenie Starlette/httpx).

- [x] Przygotować konfigurację wyboru magazynu w content/config.py: local albo s3 oraz wymagane ustawienia bucketa i kluczy. Sprawdzono 6 przypadków wyboru trybu i 8 przypadków ustawień S3. Pełna weryfikacja backendu przed pushem: 291 testów i Ruff poprawne; pozostaje znane ostrzeżenie Starlette/httpx.

- [x] Przygotować klienta S3 tworzonego na żądanie i zachowywanego w procesie: timeout połączenia 2 s, odczytu 3 s, jedna próba bez automatycznych ponowień. Test konfiguracji i ponownego użycia klienta oraz testy wyboru local/S3 poprawne; bez stałych kluczy AWS w kodzie.

- [x] Podłączyć wybór local/S3 do endpointu newsów; zachować lokalny podgląd i kontrolowane 503 bez zastępowania danych demo.

- [x] Podłączyć wybór local/S3 do endpointu filmów przez select_video_store i VideoReader; błędy konfiguracji oraz przygotowania klienta zwracają kontrolowane 503. Testy endpointu w trybie S3 ukończone lokalnie; szczegóły poniżej.

- [x] Sprawdzić endpoint newsów z atrapą S3: poprawny odczyt 200 oraz 13 przypadków błędów odczytu i konfiguracji zwracających 503, bez ujawniania szczegółów i lokalnego fallbacku. Pełne testy backendu i Ruff: 310 testów poprawnych; znane ostrzeżenie Starlette/httpx pozostaje.

- [x] Sprawdzić endpoint filmów w trybie S3: 15 przypadków poprawnego odczytu i kontrolowanych błędów 503; Cache-Control: no-store, Retry-After przy błędach odczytu, brak lokalnego fallbacku i połączeń z YouTube. Testy w test_videos_s3_api.py, test_videos_s3_api_errors.py i test_videos_s3_api_config.py. Pełny backend: 426 testów i Ruff poprawne.

- [x] Przekazać bucket, klucze i wybór magazynu S3 do API przez configureContentStateRead w content-state-access.ts i wywołanie w stacku. Po kompilacji i lokalnym synth użytkownik potwierdził: CONTENT_STATE_BACKEND=s3, odwołanie do bucketa obecne, NEWS_STATE_KEY=news/state.json i VIDEOS_STATE_KEY=videos/state.json. Uprawnienia API pozostają ograniczone do odczytu; bez bootstrap i deploy.

- [x] Przygotować content/s3_writer.py: zapis z IfMatch, limit 1 MiB, rozróżnienie konfliktów i awarii, bez ponawiania zapisu. Moduł zapisany i wysłany w commicie 7529f74.

- [x] Zapisać tests/test_s3_writer.py: 10 przypadków poprawnego zapisu, konfliktów, awarii, pustego ETag i granicy rozmiaru przeszło; Ruff poprawny. Testy zapisano i wysłano w commicie ef7af70.

- [x] Dodać S3Object i read_s3_object_with_etag w content/s3_reader.py: dane i ETag z jednego odczytu, limit 1 MiB i zamykanie strumienia; dotychczasowy odczyt zachowany. Ruff, 7 dotychczasowych testów czytnika i 5 jednorazowych sprawdzeń nowej funkcji poprawne. Zmianę zapisano i wysłano w commicie ef7af70.

- [x] Zapisać tests/test_s3_reader_etag.py: 12 przypadków obejmuje poprawny odczyt, brak/pusty/niepoprawny ETag, granicę 1 MiB i przekroczenia rozmiaru, przerwany strumień, timeout, brak obiektu i odmowę dostępu. Testy i Ruff poprawne; bez połączeń z AWS. Testy zapisano i wysłano w commicie 9a0c82c.

- [x] Połączyć odczyt z ETag i zapis warunkowy w magazynach newsów i filmów: walidacja modeli, rezerwacje prób, maksymalnie trzy podejścia przy konfliktach i zatrzymanie przy niepewnym zapisie. Wspólne interfejsy aktualizacji oraz testy zachowania cudzych rezerwacji i przepływu rezerwacja → pobranie → zapis wyniku gotowe dla newsów i filmów. Konflikt zapisu wyniku nie ponawia pobrania od dostawcy.

- [x] Przygotować jawną inicjalizację obu magazynów przez IfNoneMatch="*", bez nadpisywania istniejącego stanu i resetowania przekazanych liczników. Stan filmów live wymaga budżetu i daty potwierdzenia limitu. Testy funkcji tworzenia obiektu i metod initialize obejmują konflikty, walidację, zachowanie rezerwacji i timeout bez ponawiania. Inicjalizacja oraz test odświeżania filmów zapisane i wysłane w commicie bc7bca3. To gotowy kod, nie potwierdzenie utworzenia danych produkcyjnych w AWS.

- [x] Przygotować content/schedule.py oraz news/refresh_job.py i videos/refresh_job.py: kontrola czasu, pomijanie spóźnionych zdarzeń, sekwencyjne odświeżanie od najstarszych danych i użycie trwałych rezerwacji. Testy: 9 przypadków czasu, 7 zadania newsów i 9 zadania filmów, bez połączeń AWS i dostawców. Pełna weryfikacja backendu: 397 testów i Ruff poprawne; znane ostrzeżenie Starlette/httpx pozostaje.

- [x] Przygotować bezpieczny odczyt SecureString przez SSM i osobne handlery Lambda newsów oraz filmów; publiczne API nie ma dostępu do kluczy. Testy konfiguracji, pobierania kluczy, odrzucania spóźnionych zdarzeń i bezpiecznych błędów.

- [x] Opisać w CDK dwie funkcje odświeżające, dostęp do własnego obiektu S3 i dokładnych parametrów SSM oraz harmonogramy UTC: retry 0, wiek 300 s, domyślnie wyłączone. Test infrastruktury i lokalny synth poprawne; wdrożenie osobno zatwierdzane.

- [x] Zapisać backend/scripts/build_lambda.py i verify_lambda.py: czysty katalog roboczy, instalacja bibliotek z lockfile w obrazie AWS Python 3.14 linux/amd64, kopiowanie śledzonych modułów i kontrola bez sieci. Obecna paczka backend/build/lambda-next zawiera Boto3 oraz trzy handlery; health 200. Instrukcja w README i docs/DEPLOYMENT.md. Poprzedni copy_lambda_app.py zachowany jako pomocniczy, nie zastępuje pełnej weryfikacji.

- [x] Ustawić parametry Lambda API: 512 MB, timeout 10 s, reserved concurrency 2 i retencja logów 7 dni, RemovalPolicy.RETAIN. Sprawdzono w lokalnym synth. Funkcje odświeżające opisano osobno: po 512 MB, timeout 150 s, reserved concurrency 1 i retencja logów 7 dni; harmonogramy domyślnie wyłączone.

- [x] Obsłużyć bezpośrednie wejścia na /mortgage-calculator, /market-data i /tech, także z końcowym ukośnikiem, przez osobny plik CloudFront Function. Sprawdzono 12 przypadków tras i zachowanie query string.

- [x] Przygotować politykę cache CloudFront w osobnym infra/lib/frontend-cache.ts i podłączyć ją do dystrybucji: MinTTL=0, DefaultTTL=0, MaxTTL=31536000; Gzip i Brotli włączone. Kompilacja, synth i sprawdzenie powiązania w szablonie przeszły 21 listopada 2026.

- [x] Wykonać kompilację TypeScript i lokalne cdk synth --no-lookups dla aktualnego zakresu frontendu. Wynik zawiera AWS::S3::Bucket, AWS::S3::BucketPolicy, AWS::CloudFront::OriginAccessControl oraz AWS::CloudFront::Distribution. Sprawdzono blokadę publicznego dostępu, Deny bez HTTPS i uprawnienie GetObject tylko dla wskazanej dystrybucji.

- [x] Przygotować lokalnie obsługę numervia.net: import istniejącej strefy i certyfikatu ACM w us-east-1 (Issued, walidacja DNS potwierdzona w konsoli), domena i certyfikat CloudFront, Alias A/AAAA, origin CORS i FrontendUrl https://numervia.net. Osobne moduły frontend-domain, frontend-domain-config i frontend-dns; ustawienia w ignorowanym .env.local. Kompilacja i test infrastruktury poprawne; synth --no-lookups oraz kontrola szablonu potwierdzają domenę, certyfikat, aliasy, CORS i output. Rekordy A/AAAA oraz konfiguracja CloudFront pozostają niewdrożone; istniejący rekord walidacji ACM pozostaje w DNS.

- [x] Przejrzeć zgłoszenia zależności i wykonać npm audit fix bez --force w frontend oraz infra. Użytkownik potwierdził npm audit: 0 podatności w obu katalogach, frontend lint/86 testów/build oraz CDK kompilację/test/synth poprawne po aktualizacji. Jest to wynik audytu na moment sprawdzenia, nie gwarancja braku wszystkich podatności.

- [ ] Po dodaniu certyfikatu, domeny i pozostałych zasobów ponownie wykonać synth, przejrzeć pełny szablon, uprawnienia oraz uaktualnić wycenę.

### 7. Zatwierdzenie wdrożenia

- [ ] Pokazać użytkownikowi zasoby, uprawnienia, szacunek kosztów i dokładne komendy.

- [x] Uwzględnić zasoby CDK bootstrap w aktualnej wycenie: S3 artefaktów w założonym storage, puste ECR bez obrazów; kontrola przyrostu assetów pozostaje otwarta.

- [ ] Uzyskać wyraźne polecenie wykonania wdrożenia.

### 8. Pierwsze wdrożenie

- [ ] Przy publikacji ustawić metadane Cache-Control obiektów S3: index.html = no-cache, pliki assets z nazwami zawierającymi hash = public, max-age=31536000, immutable. Sprawdzić nagłówki odpowiedzi po wdrożeniu; polityka CloudFront sama ich nie ustawia.

- [x] Wykonać zatwierdzony bootstrap w Ireland; użytkownik potwierdził sukces.
- [ ] Wykonać osobno zatwierdzony deploy po rozpatrzeniu limitu Lambdy i zamknięciu wymaganych przygotowań.

- [ ] Opublikować backend i zbudować frontend z produkcyjną konfiguracją API.

- [ ] Wgrać frontend i sprawdzić ustawienia CORS.

- [ ] Zapisać publiczny adres aplikacji w dokumentacji.

### 9. Sprawdzenie publicznej wersji

- [ ] Sprawdzić health endpoint oraz pełne obliczenie kredytu.

- [ ] Sprawdzić publiczną stronę na fizycznym telefonie, wykres, tabelę, odświeżanie i błędy API; zapisać urządzenie oraz wynik kontroli widgetów/ResizeObserver i ładowania obrazów na sieci mobilnej.

- [ ] Sprawdzić HTTPS, CORS i funkcje dodatkowe dopuszczone do publikacji.

- [ ] Sprawdzić logi oraz dostępne dane o naliczanych kosztach; uwzględnić opóźnienie raportów billingowych.

### 10. Proces kolejnych aktualizacji

- [x] Uzupełnić README i docs/DEPLOYMENT.md o lokalne budowanie, weryfikację i synth; instrukcje publikacji i rollback pozostają otwarte poniżej.

- [ ] Opisać proces: zmiana lokalna → sprawdzenie → publikacja → kontrola strony.

- [ ] Opisać aktualizowanie pamięci podręcznej CloudFront oraz powrót do poprzedniej wersji.

- [ ] Automatyzację publikacji pozostawić jako osobno uzgadniane zadanie.
