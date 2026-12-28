# Numervia — lokalny cache newsów

## Aktualne źródła newsów

Currents Free jest wyłączony: odpowiedź dostawcy potwierdziła brak zgody na wspólny cache w tym planie. Marketaux pozostaje zablokowany do czasu pisemnego potwierdzenia. Jedynym aktywnym źródłem live jest GOV.UK: oficjalne komunikaty HM Treasury oraz ministerstwa mieszkalnictwa. To komunikaty urzędowe, nie pełny zamiennik wiadomości prasowych ani notowania giełdowe.

Zapisujemy tylko nagłówek, link i datę publikacji/aktualizacji wpisu Atom. Bez treści artykułów i logotypów. Opcjonalne zdjęcia prowadzące z Content API: [NEWS_IMAGES.md](NEWS_IMAGES.md). Karty zawierają źródło, link oryginalny i atrybucję Open Government Licence v3.0. Warunki GOV.UK wprost dopuszczają używanie feedów i cache: [GOV.UK terms](https://www.gov.uk/help/terms-conditions). Wyjątki licencji, w tym materiały osób trzecich, nie są objęte tym wdrożeniem.

Dwa stałe feedy:
- https://www.gov.uk/government/organisations/hm-treasury.atom
- https://www.gov.uk/government/organisations/ministry-of-housing-communities-local-government.atom

Harmonogram pozostaje co 6 godzin: 8 żądań feedów oraz maksymalnie 24 odczyty metadanych zdjęć dziennie. Lokalny limit ochronny 40 prób w ostatnich 24 godzinach (ostrzeżenie przy 32) jest limitem Numervii, nie deklarowanym limitem GOV.UK. Każda próba nadal wymaga trwałej rezerwacji przed HTTP. Dane są świeże przez 6 godzin i 5 minut, serwowane najwyżej przez 24 godziny. Odczyty publicznego API nie pobierają feedów.

Stare liczniki i blokady pozostają czytelne. API nigdy nie serwuje Currents ani Marketaux live; nie ma takiego fallbacku przy awarii GOV.UK. Czyszczenie usuwa wyłącznie stare snapshoty, bez zerowania historii prób. Publiczne widgety TradingView i filmy YouTube działają niezależnie.

Instrukcje uruchamiania i lista przed wdrożeniem: [NEWS_SOURCES.md](NEWS_SOURCES.md). Handlery i uprawnienia: [CONTENT_REFRESH.md](CONTENT_REFRESH.md).

`purge-disabled` czyści niezatwierdzone snapshoty w wybranym pliku, zachowując rezerwacje i blokady. Wybór ścieżki oraz składnię sprawdź przez `python -m app.news.cli --help`. Plików lokalnych nie umieszczamy w Git ani paczce Lambda. Brak lub błędny stan live daje kontrolowany błąd 503; nie pobiera danych na żądanie i nie przełącza się sam na demo.

HTTP 429 respektuje Retry-After, błędy zachowują ostatni poprawny zestaw do jego wygaśnięcia. Brak automatycznych ponowień HTTP i przekierowań. Parser ogranicza wielkość feedu do 1 MiB, odrzuca DTD i przyjmuje tylko linki HTTPS www.gov.uk. Nie zapisuje podsumowań ani plików zdjęć; adresy dopuszczonych zdjęć mogą trafić do snapshotu.
