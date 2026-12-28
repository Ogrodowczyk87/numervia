# Numervia — koszty małego wdrożenia AWS

Data sprawdzenia: **27 grudnia 2026**. Region: **eu-west-1 (Ireland)**, CloudFront pay-as-you-go z PriceClass_100. Cel użytkownika: **około £3 miesięcznie poza już opłaconą rejestracją domeny**, z uwzględnieniem podatku i kursu przy ocenie rachunku. To cel kosztowy, nie gwarantowany limit.

## Aktualizacja ochrony ruchu — 28 grudnia 2026

Obecny szablon dodaje trzy standardowe alarmy CloudWatch dla publicznego API. Katalog Ireland: 0,10 USD/alarm-miesiąc, nominalnie +0,30 USD/miesiąc bez odejmowania bezpłatnej puli, plus użycie istniejącego SNS i funkcji wyłączającej przy zdarzeniach. Poprzedni model poniżej nie zawiera tej nowej pozycji: przy 1000 wizyt daje teraz orientacyjnie 1,31 USD zamiast 1,01 USD bez odświeżeń (1,39 USD zamiast 1,09 USD z nimi, przy pozostałych dawnych założeniach). Dodatkowe odczyty metadanych GOV.UK i zapisy rezerwacji zdjęć wymagają uwzględnienia przy uruchamianiu harmonogramów; pozostają wyłączone. To nie jest limit rachunku ani gwarancja ochrony przed ruchem do samego CloudFront.

Szczegóły: [API_TRAFFIC_GUARD.md](API_TRAFFIC_GUARD.md). Przed publikacją pozostaje decyzja o ochronie transferu frontendu. Nie wdrożono alarmów ani aplikacji.

## Wniosek

Przy 1000 wizyt miesięcznie model obecnego stacka daje **około 1,01 USD przed podatkiem** z wyłączonymi zadaniami odświeżającymi albo **1,09 USD** z oboma zadaniami uruchamianymi co 6 godzin. Wliczono istniejącą strefę DNS Numervii, artefakty bootstrap, logi i nową ochronę kosztów. Model celowo nie odejmuje kredytów ani dostępnych bezpłatnych wolumenów.

To małe wydatki przy przyjętych założeniach, ale nie maksymalny rachunek: rzeczywisty ruch, czas funkcji, boty, transfer, liczba publikacji i inne usługi mogą go zwiększyć. Nie wykonano jeszcze wdrożenia aplikacji ani pomiarów produkcyjnych. Nie obiecujemy kosztu dokładnie 0 USD ani £3 przy dowolnym ruchu. Nie przeliczamy USD na GBP bez rzeczywistego kursu i warunków konta.

## Co już istnieje

- Domena numervia.net: rejestracja 17 USD potwierdzona w Billing; koszt roczny, nie miesięczny. Odnowienie i auto-renew sprawdzić osobno. Rejestracja jest wyłączona z celu miesięcznego użytkownika, ale nie z całego rachunku konta.
- Istniejąca publiczna strefa Route 53 Standard: nominalnie 0,50 USD/miesiąc za tę strefę. Zapytania Alias A/AAAA do CloudFront są bez dodatkowej opłaty; inne typy zapytań mogą kosztować.
- Certyfikat ACM dla CloudFront: wydany, bez dodatkowej opłaty za publiczny certyfikat używany w zintegrowanej usłudze.
- Jeden parametr SSM Standard SecureString, klucz AWS-managed alias/aws/ssm.
- Bootstrap CDK w Ireland: użytkownik potwierdził sukces. Bucket artefaktów, ECR i role zostały utworzone; aplikacji jeszcze nie wdrożono. Puste ECR nie jest działającym serwerem. Model obejmuje storage artefaktów S3, bez obrazów kontenerowych ECR.
- Zwiększenie limitu Lambdy: użytkownik potwierdził wzrost do 1000 w Ireland; przed przyszłym deployem zweryfikować aktualny limit odczytem AWS. Sam wyższy limit ani reserved concurrency nie są opłatą za stale działające instancje.

Kosztów innych projektów nie zaliczamy do Numervii. Dostępność i termin wygaśnięcia kredytów oraz pozostałe wspólne pule Free Tier nie zostały potwierdzone. Wynik Billing z kredytem dla jednej usługi nie dowodzi bezpłatności innych usług.

## Co zawiera plan aplikacji

| Element | Konfiguracja / sposób naliczania |
| --- | --- |
| API | Lambda x86, 512 MiB, timeout 10 s, concurrency 2, publiczny Function URL |
| Newsy i filmy | Dwie Lambdy po 512 MiB, timeout 150 s, concurrency 1; harmonogramy domyślnie wyłączone |
| Ochrona kosztów | CostShutdown: 128 MiB, timeout 120 s, concurrency 1; uruchamiana powiadomieniem, bez cyklicznego odpytywania kosztów |
| Frontend | Prywatny S3 i CloudFront pay-as-you-go; brak płatnego planu flat-rate |
| Podstrony | Jedna CloudFront Function, wywołanie przy viewer request |
| Dane i paczki | Dwa buckety aplikacji i bucket bootstrap; S3 Standard, bez własnych kluczy KMS |
| Logi | Cztery grupy CloudWatch, retencja 7 dni, bez płatnych dashboardów i własnych metryk |
| Powiadomienia | Dwa tematy SNS Standard, e-mail i Lambda; bez SMS |
| Błędy wyłączania | Jedna kolejka SQS Standard, retencja 14 dni; bez stale działającego odbiorcy |
| Budżet | Jeden budżet z powiadomieniami SNS; kod nie tworzy AWS Budgets Action ani płatnych Budgets Reports |

Nie tworzymy EC2, NAT Gateway, RDS, bazy danych, API Gateway, provisioned concurrency ani płatnego zewnętrznego API. Przy braku wywołań same cztery Lambdy nie zużywają stale CPU/RAM i nie naliczają czasu wykonania. Pozostawione storage i DNS mogą kosztować również bez wizyt.

## Założenia wyceny — 31 dni

- 1000 wizyt; 3 MiB transferu frontendu i 12 żądań HTTPS na wizytę. Lokalny dist ma około 2,25 MiB (8 plików); 3 MiB to założenie z zapasem, a nie pomiar transferu przeglądarki. Zdjęcia/filmy/widgety pobierane bezpośrednio od dostawców nie są naszym transferem S3/CloudFront.
- 5 wywołań API na wizytę, każde średnio 1 s przy 512 MiB; średnia odpowiedź 100 KiB. To założenie obejmujące zapytania pomocnicze, nie benchmark i nie limit czasu żądania.
- 1 GB-miesiąc S3 łącznie dla frontendu, stanu i artefaktów; 17 000 GET/HEAD, 200 PUT/LIST i podobnych operacji przy wyłączonych odświeżeniach.
- 0,05 GB przyjętych logów, przechowywanie przez 7/31 miesiąca; 20 ścieżek inwalidacji i 1000 innych płatnych zapytań DNS poza Alias.
- Zapas na kontrolę ochrony: 10 wywołań CostShutdown po 10 s, 20 publikacji SNS, 40 doręczeń e-mail, 20 żądań SQS; nie jest to harmonogram produkcyjny. Jeden test może być tańszy, ale awarie i ponowienia zwiększają koszt.
- Wariant z odświeżaniem dodaje 248 wywołań (2 × 4 × 31), po 30 s przy 512 MiB, 2000 GET S3, 1488 PUT, 0,01 GB logów i 372 żądania KMS. Pełne pobranie filmów oznacza trzy wyszukiwania. Parametry SSM Standard przy standardowej przepustowości nie mają dodatkowej opłaty za przechowywanie i interakcje.

Wariant obu zadań to wyłącznie wycena: **nie włączono newsów ani filmów**. Wymagania dotyczące stanu S3, limitów i praw dostawców nadal obowiązują.

## Stawki i wynik bez dostępnych bezpłatnych pul

Publiczne katalogi regionalne odczytano ponownie 27 grudnia 2026. W poniższej tabeli stawki po wyczerpaniu pul naliczamy także dla małych wolumenów; nie doliczamy podatku ani rejestracji/odnowienia domeny.

| Składnik dla 1000 wizyt, odświeżanie wyłączone | Obliczenie | USD/miesiąc |
| --- | --- | ---: |
| DNS — jedna strefa | 0,50 USD/miesiąc | 0,500000 |
| Lambda API | 2500 GB-s × 0,0000166667 + 5000 × 0,0000002 | 0,042667 |
| CloudFront — transfer w Europie | 3000 MiB / 1024 × 0,085 USD/GB | 0,249023 |
| CloudFront — HTTPS | 12 000 × 0,0000012 | 0,014400 |
| CloudFront Function | 12 000 × 0,0000001 | 0,001200 |
| S3 storage | 1 GB × 0,023 | 0,023000 |
| S3 GET/HEAD | 17 000 × 0,0000004 | 0,006800 |
| S3 PUT/LIST | 200 × 0,000005 | 0,001000 |
| CloudWatch Logs | 0,05 × (0,57 + 0,03 × 7/31) | 0,028839 |
| Transfer API do internetu | 5000 × 100 KiB / 1024² × 0,09 | 0,042915 |
| Inwalidacje | 20 × 0,005 (konserwatywnie po wyczerpaniu puli) | 0,100000 |
| Inne zapytania DNS | 1000 × 0,50 / milion | 0,000500 |
| Zapas na test ochrony i wiadomości | Lambda, SNS 0,50/milion publikacji i 2/100 000 e-maili, SQS 0,40/milion | 0,001028 |
| **Suma z niezaokrąglonych wartości** | | **1,011373** |

Włączenie obu odświeżeń według tych założeń dodaje około **0,077421 USD**, razem **1,088794 USD**. Wzrost obejmuje obliczenia Lambdy, jej żądania, zapisy/odczyty S3, logi, Scheduler (1 USD/milion po puli) i KMS (0,03 USD/10 000 żądań po puli).

Budgets z powiadomieniami jest bez opłaty za samo monitorowanie. SNS/SQS i Lambda rozliczają użycie, więc koszt tej ochrony przy sporadycznych zdarzeniach jest bardzo mały, lecz nie obiecujemy zawsze zera. W poprzednim modelu nie było alarmów CloudWatch; obecnie dochodzą trzy alarmy opisane powyżej. Nie dodano monitorowania SQS przez pętlę.

Dostępne bezpłatne pule mogą znacząco obniżyć koszt: m.in. pierwsze 1000 ścieżek inwalidacji, 2 mln CloudFront Function executions, 14 mln wywołań Scheduler, 1 mln publikacji SNS i 1000 doręczeń e-mail SNS oraz 1 mln żądań SQS. Dochodzą pule Lambda/CloudFront/logów i transferu zależnie od warunków konta. Nie sumować ofert różnych planów CloudFront ani nie zakładać, że inne projekty nie zużywają wspólnych pul. Nie odejmowano żadnej z tych pul w tabeli.

## Wpływ ruchu

Przy tym samym założeniu na wizytę, stałym 1 GB storage i zapasie publikacji/testów:

| Wizyty/miesiąc | Transfer frontendu | Odświeżanie wyłączone | Oba zadania włączone |
| --- | ---: | ---: | ---: |
| 100 | około 0,29 GB | 0,67 USD | 0,75 USD |
| 1000 | około 2,93 GB | 1,01 USD | 1,09 USD |
| 10 000 | około 29,30 GB | 4,43 USD | 4,51 USD |

USD przed podatkiem i bez kredytów/pul. Dla powtórzenia: API=5×wizyty, frontend MiB=3×wizyty, CloudFront requests=12×wizyty, GET S3=17×wizyty, logi GB=0,01+0,00004×wizyty. Rachunek wykonano lokalnie z Decimal. Przelicznik MiB/KiB to model, nie pomiar fakturowanych bajtów.

Liczba wizyt nie jest zabezpieczeniem: boty mogą wywoływać API bez odwiedzania strony. Reserved concurrency ogranicza jednoczesność, a nie liczbę wywołań w miesiącu. Czas funkcji i błędy mogą przekroczyć założoną średnią; trzeba je zmierzyć po wdrożeniu.

## Jak utrzymać projekt mały

- [x] Korzystać z on-demand Lambda i istniejącego S3/CloudFront, bez nowych stale działających serwerów i baz.
- [x] Zachować ograniczenia concurrency 2/1/1/1 i retencję logów 7 dni; zwiększenie limitu konta nie zmienia tych ograniczeń.
- [x] Pozostawić harmonogramy domyślnie wyłączone; publiczne żądania nigdy nie odświeżają danych dostawców.
- [x] Przeliczyć konfigurację z ochroną kosztów i bootstrapem, bez zakładania kredytów.
- [x] Użytkownik zaakceptował ostrzeżenie 5 USD i próbę zatrzymania przy 10 USD. Brak gwarancji twardego limitu: opóźnienia Billing i opłaty poza filtrem pozostają.
- [ ] Zoptymalizować duże tło (~1,45 MB) i logo (~262 kB), np. przygotować lżejsze formaty, zachowując wygląd; obecna wycena nie zakłada jeszcze tej zmiany. Nie zmniejszać pamięci Lambdy bez pomiaru czasu/CPU.
- [ ] Po publikacji sprawdzić czas API, transfer, liczbę żądań i logi; dopiero wtedy dopasować model. Unikać nadmiarowych inwalidacji /* i ciągłego ręcznego odpytywania kolejek.
- [ ] Pilnować rozmiaru artefaktów S3 i liczby aktualizacji. 1 GB w modelu nie jest limitem bucketa. Lokalny domyślny szablon bootstrap ma usuwanie nieaktualnych wersji po 30 dniach, ale nie oznacza automatycznego usuwania wszystkich nieużywanych bieżących assetów. Nie czyścić plików potrzebnych do rollbacku bez przeglądu.
- [ ] Sprawdzić auto-renew domeny przed terminem. Wyłączenie auto-renew nie zwraca kosztu bieżącego roku; później domena może wygasnąć.
- [ ] Aktywować tag kosztowy, potwierdzić e-maile i przetestować ochronę po zatwierdzonym deployu. Opóźnienia Budgets oznaczają brak twardego limitu rachunku; źródła bez tagów nie wchodzą do tego budżetu.
- [ ] Zachować istniejący alert konta 20 USD i potwierdzić jego zakres. Numervia nie zmienia kosztów innych projektów.

Przy braku możliwości zaakceptowania nawet małego nieprzewidzianego kosztu pozostać lokalnie i wstrzymać publikację pay-as-you-go. Domena i strefa DNS są już osobnymi zasobami; nie usuwano ich ani niczego na koncie.

## Źródła i zakres sprawdzenia

Katalogi publiczne, bez poświadczeń i danych konta: S3 wersja 20261214230727, Lambda 20261210235912, CloudWatch 20261217171758, CloudFront 20261218175304, SNS 20261215164132, SQS 20261210175425, KMS 20261210175552, Scheduler 20261210175414, DataTransfer 20261216201215.

- [S3 Ireland Price List](https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonS3/current/eu-west-1/index.json).
- [Lambda Ireland Price List](https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AWSLambda/current/eu-west-1/index.json), [Lambda pricing](https://aws.amazon.com/lambda/pricing/).
- [CloudWatch Ireland Price List](https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonCloudWatch/current/eu-west-1/index.json).
- [CloudFront Price List](https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonCloudFront/current/index.json), [pay-as-you-go](https://aws.amazon.com/cloudfront/pricing/pay-as-you-go/).
- [Route 53](https://aws.amazon.com/route53/pricing/), [ACM](https://aws.amazon.com/certificate-manager/pricing/).
- [SNS Price List](https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonSNS/current/eu-west-1/index.json), [SNS](https://aws.amazon.com/sns/pricing/).
- [SQS Price List](https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AWSQueueService/current/eu-west-1/index.json), [SQS](https://aws.amazon.com/sqs/pricing/).
- [Scheduler Price List](https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AWSEvents/current/eu-west-1/index.json).
- [KMS Price List](https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/awskms/current/eu-west-1/index.json), [Parameter Store](https://aws.amazon.com/systems-manager/pricing/).
- [Transfer Ireland Price List](https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AWSDataTransfer/current/eu-west-1/index.json).
- [Budgets pricing](https://aws.amazon.com/aws-cost-management/aws-budgets/pricing/), [opóźnienia budżetów](https://docs.aws.amazon.com/cost-management/latest/userguide/budgets-managing-costs.html).

Zmiana dotyczy dokumentacji i obliczeń, bez modyfikacji aplikacji, progów, uprawnień ani zasobów AWS. Nie pobierano danych Billing przez API. Nie uruchamiano ponownie testów aplikacji, bo nie zmieniono jej kodu. Wcześniejszy model 0,46 USD nie uwzględniał całego obecnego zakresu i został zastąpiony powyższym.
