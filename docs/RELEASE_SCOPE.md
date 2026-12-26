# Numervia — zakres pierwszej publikacji

## Uzgodniony zakres i obecny stan

Podstawą pierwszej wersji jest kalkulator kredytu hipotecznego: formularz, walidacja, obliczenia Python Decimal, porównanie scenariuszy, wykres i harmonogram. Newsy i filmy są przygotowywanymi dodatkami; inne kalkulatory i Finance Operations pozostają poza tym wdrożeniem.

Użytkownik wybrał zachowanie dodatków w projekcie. Następnie uzgodniono kontynuowanie przygotowań bez czekania na odpowiedzi dostawców, z produkcyjnymi newsami wyłączonymi do potwierdzenia warunków. To nie jest zgoda na publikowanie treści w niepotwierdzonym zakresie ani na automatyczne wdrożenie.

| Funkcja | Gotowe lokalnie | Pozostaje przed publicznym uruchomieniem |
| --- | --- | --- |
| Kalkulator | Silnik Decimal, FastAPI/Mangum, React, walidacja i testy | Końcowe QA i zatwierdzone wdrożenie |
| Newsy | Trwały stan plikowy i S3, ETag, rezerwacje prób, metadane świeżości, handler i harmonogram CDK | Wyjaśnić prawa Free do cache do 24 h, zdjęć i publicznego widoku; do tego czasu nie włączać produkcyjnych newsów |
| Filmy | Trwały stan i S3, budżet prób, handler i harmonogram; lokalny licznik live 100/1/80; parametr YouTube w SSM | Przygotować stan S3 bez resetu liczników, końcowo sprawdzić budżet i odtwarzanie; świadomie uruchomić zadanie po wdrożeniu |
| TradingView | Zewnętrzne widgety i branding zachowane; wcześniejsze lokalne QA | Końcowy telefon, awarie zewnętrznych skryptów i kontrola publicznego osadzenia |

## Zasady danych

- Odwiedziny strony odczytują stan; nie uruchamiają wywołań dostawców.
- Zadania działają sekwencyjnie co 6 h UTC; rezerwacja próby jest zapisywana przed HTTP.
- Snapshoty mają maksymalny wiek 24 h, po którym API ich nie serwuje. Nie jest to bezterminowe archiwum.
- Lokalny podgląd prawdziwych newsów nie potwierdza praw do publicznej publikacji; nie kopiować pełnych artykułów ani usuwać oznaczeń dostawców.
- Stan i historia prób pozostają poza paczką i Gitem. Przenoszenie do S3 nie może wyzerować budżetów.
- Free Currents nie obejmuje domyślnie tymczasowego cache; ogólne warunki Marketaux nie potwierdzają jednoznacznie całego zakresu. Potwierdzenie pozostaje otwarte: [Currents](https://currentsapi.services/en/product/price), [Marketaux](https://www.marketaux.com/tos).

## Warunki dalszej pracy i publikacji

- [x] Przygotować lokalnie wspólny stan, ograniczone role, zadania i testy restartów, konfliktów oraz błędów.
- [x] Sprawdzić endpointy S3 na atrapach; pełny backend 426 testów i Ruff poprawne.
- [x] Przygotować paczkę trzech Lambd i zweryfikować ją bez sieci; CDK wskazuje lambda-next.
- [ ] Wyjaśnić warunki newsów i przygotować jawny stan UI/API przy ich wyłączeniu, bez przypadkowego pokazania demo jako danych produkcyjnych.
- [ ] Uzgodnić niezależne włączanie zadań, jeśli filmy mają ruszyć przed newsami. Obecny `EnableContentRefresh` steruje oboma harmonogramami; pozostaje `false`.
- [ ] Zamknąć QA, kontrolę sekretów, IAM, koszty i sprawdzenie istniejącego alarmu budżetowego.
- [ ] Uzyskać wyraźne polecenie bootstrap/deploy i sprawdzić publiczną aplikację.

Aktualne checkboxy: [AWS_ROADMAP.md](AWS_ROADMAP.md). Budowanie i ograniczenia: [DEPLOYMENT.md](DEPLOYMENT.md). Nie uruchomiono stosu aplikacji w AWS; parametr SSM YouTube utworzono osobno.
