# Numervia — źródła newsów i wspólny cache

## Aktualne źródła newsów

Currents Free jest wyłączony: odpowiedź dostawcy potwierdziła brak zgody na wspólny cache w tym planie. Marketaux pozostaje zablokowany do czasu pisemnego potwierdzenia. Jedynym aktywnym źródłem live jest GOV.UK: oficjalne komunikaty HM Treasury oraz ministerstwa mieszkalnictwa. To komunikaty urzędowe, nie pełny zamiennik wiadomości prasowych ani notowania giełdowe.

Zapisujemy tylko nagłówek, link i datę publikacji/aktualizacji wpisu Atom. Bez treści artykułów i logotypów. Opcjonalne zdjęcia prowadzące z Content API: [NEWS_IMAGES.md](NEWS_IMAGES.md). Karty zawierają źródło, link oryginalny i atrybucję Open Government Licence v3.0. Warunki GOV.UK wprost dopuszczają używanie feedów i cache: [GOV.UK terms](https://www.gov.uk/help/terms-conditions). Wyjątki licencji, w tym materiały osób trzecich, nie są objęte tym wdrożeniem.

Dwa stałe feedy:
- https://www.gov.uk/government/organisations/hm-treasury.atom
- https://www.gov.uk/government/organisations/ministry-of-housing-communities-local-government.atom

Harmonogram pozostaje co 6 godzin: 8 żądań feedów oraz maksymalnie 24 odczyty metadanych zdjęć dziennie. Lokalny limit ochronny 40 prób w ostatnich 24 godzinach (ostrzeżenie przy 32) jest limitem Numervii, nie deklarowanym limitem GOV.UK. Każda próba nadal wymaga trwałej rezerwacji przed HTTP. Dane są świeże przez 6 godzin i 5 minut, serwowane najwyżej przez 24 godziny. Odczyty publicznego API nie pobierają feedów.

Stare liczniki i blokady pozostają czytelne. API nigdy nie serwuje Currents ani Marketaux live; nie ma takiego fallbacku przy awarii GOV.UK. Czyszczenie usuwa wyłącznie stare snapshoty, bez zerowania historii prób. Publiczne widgety TradingView i filmy YouTube działają niezależnie.

## Uruchomienie lokalne

Z katalogu `backend`, z aktywną `.venv`:

```sh
python -m app.news.cli --path .local/news-live.json purge-disabled
python -m app.news.preview --allow-live
```

Pierwszy podgląd przy braku pliku live wymaga dodatkowo `--confirm-quota-ready`. Nie nadpisuj istniejącego stanu ani jego liczników. Komenda preview wykonuje jawne pobranie dwóch publicznych feedów, bez kluczy API; nie uruchamiaj jej przy każdym wejściu na stronę. Stan pozostaje w ignorowanym `.local/news-live.json`, marker wybiera go dla lokalnego API. Po 24 godzinach potrzebne jest kontrolowane odświeżenie.

Do trybu demo użyj `python -m app.news.cli --help` i polecenia `refresh-demo` dla osobnego pliku demo. Nie zmieniaj stanu live w demo.

## Przed wdrożeniem

- [x] Zablokować Currents i Marketaux live przed HTTP oraz rezerwacją próby.
- [x] Podłączyć GOV.UK do trwałego cache, zadań i kart z atrybucją.
- [x] Usunąć dostęp news-workera do SSM; tylko worker YouTube potrzebuje sekretu.
- [x] Sprawdzić parser, limity, stare liczniki i odrzucanie starych kart.
- [ ] Przebudować paczkę Lambda z nowymi modułami; sam synth nie kopiuje aktualnego backendu.
- [ ] Przygotować zatwierdzony stan live w S3 i sprawdzić odświeżenie po wdrożeniu. Harmonogramy pozostają domyślnie wyłączone.
- [ ] Opcjonalnie wrócić do Marketaux dopiero po otrzymaniu potwierdzenia warunków. Nie jest to warunek publikacji komunikatów GOV.UK.
