# Numervia — zatrzymanie przy nadmiernym ruchu API

## Stan

- [x] Przygotować lokalnie trzy alarmy CloudWatch dla publicznego Function URL.
- [x] Połączyć je z istniejącym CostShutdown bez nowej Lambdy, bazy i pętli odpytywania.
- [x] Ograniczyć publikowanie SNS do trzech konkretnych alarmów i własnego konta.
- [x] Sprawdzić szablon oraz funkcję zatrzymującą na atrapach.
- [ ] Wdrożyć po osobnym poleceniu; obecnie ochrona nie działa na AWS.
- [ ] Po zatwierdzonym deployu potwierdzić metryki i dostarczenie SNS oraz osobno uzgodnić kontrolowany test zatrzymania. Nie generować ataku ani tysięcy prawdziwych żądań.
- [ ] Przed publicznym udostępnieniem rozstrzygnąć ochronę ruchu i transferu samego CloudFront. Ten moduł nie wykrywa bota pobierającego wyłącznie pliki frontendu.

## Progi

| Okres metryki CloudWatch | Próg Sum / UrlRequestCount |
| --- | ---: |
| 60 sekund | co najmniej 120 żądań |
| 3600 sekund | co najmniej 1000 żądań |
| 86400 sekund | co najmniej 5000 żądań |

Metryka `AWS/Lambda / UrlRequestCount`, wymiar `FunctionName`, dotyczy wyłącznie BackendApi. To liczba żądań API, nie użytkowników, wizyt ani wywołań YouTube. Także legalny większy ruch może zatrzymać portfolio. Jest to świadomy wybór dla małego wdrożenia.

Jeden przekroczony punkt pomiarowy wystarcza. Brak danych nie wywołuje zatrzymania. Alarmy nie wykonują akcji przy powrocie do OK ani INSUFFICIENT_DATA. Nie zwiększają limitu współbieżności 2/1/1/1, nie włączają harmonogramów i nie zmieniają budżetu 5/10 USD.

## Działanie

CloudWatch publikuje ALARM do istniejącego CostShutdownTopic. Ta sama funkcja CostShutdown ustawia concurrency trzech Lambd aplikacji na zero, wyłącza oba harmonogramy i wysyła aktualizację wyłączającą CloudFront. Ma nadal dostęp tylko do zasobów Numervii. Cele są z konfiguracji, nie z treści wiadomości. E-mail korzysta z istniejącej subskrypcji tematu wyłączającego; nadal trzeba potwierdzić subskrypcje.

Powrót metryki poniżej progu lub początek nowego dnia nie włącza strony. Wymagane jest ręczne przywrócenie po ustaleniu źródła ruchu: [COST_GUARD.md](COST_GUARD.md). Jeżeli ruch nadal przekracza próg, ponowne uruchomienie może wymagać ponownej kontroli alarmów; akcje SNS są wyzwalane przy zmianie stanu, a nie ciągle w stanie ALARM.

## Ograniczenia

To reakcja po wykryciu ruchu, nie firewall ani dokładny licznik odrzucający żądanie numer 121/1001/5001. Publikacja metryk, ocena okresów, SNS i Lambda mają opóźnienia, a wyłączenie CloudFront musi się rozpropagować. Dłuższe okresy nie oznaczają natychmiastowego zatrzymania przy przekroczeniu progu. Liczniki CloudWatch nie są twardym miesięcznym limitem rachunku ani precyzyjnymi limitami przesuwanymi dla każdego klienta.

Obsłużone wywołania, transfer i odczyty S3 przed reakcją mogą kosztować. Bezpośrednie żądania plików z CloudFront nie są mierzone przez UrlRequestCount i mogą zwiększać rachunek bez uruchomienia tych alarmów. Zatrzymanie nie usuwa danych ani kosztów DNS, S3, logów, artefaktów i domeny. Inne projekty na koncie nie są objęte ochroną. Błąd konfiguracji/dostarczenia również może uniemożliwić zatrzymanie; sprawdzać logi i kolejkę błędów. Nie gwarantuje rachunku poniżej 20 USD.

## Koszt i pliki

Sprawdzony publiczny katalog Ireland 28 grudnia 2026: standardowy alarm 0,10 USD/alarm-miesiąc. Trzy alarmy to nominalnie 0,30 USD/miesiąc bez odejmowania bezpłatnej puli, plus użycie istniejących SNS/Lambdy/SQS przy powiadomieniach. Brak nowych własnych metryk i płatnego Bot Control/WAF. To dodatkowy koszt ochrony, nie opłata 20 USD za hosting.

- `infra/lib/api-traffic-guard.ts`: metryki, progi i zaufanie SNS.
- `infra/lib/cost-guard.ts`: udostępnia istniejący temat wyłączający.
- `infra/lib/numervia-stack.ts`: łączy moduły.
- `infra/tests/api-traffic-guard.test.cjs`, `infra/tests/test_traffic_shutdown.py`: testy offline.

Z katalogu infra:

```sh
node node_modules/typescript/bin/tsc
node --test tests/*.test.cjs
../backend/.venv/bin/python -m pytest -q tests
```

Źródła: [metryki Function URL](https://docs.aws.amazon.com/lambda/latest/dg/urls-monitoring.html), [działanie alarmów](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/CloudWatch_Alarms.html), [CloudWatch pricing](https://aws.amazon.com/cloudwatch/pricing/), [katalog cen Ireland](https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonCloudWatch/current/eu-west-1/index.json).
