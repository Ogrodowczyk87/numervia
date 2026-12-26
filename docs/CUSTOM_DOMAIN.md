# Numervia — domena numervia.net

## Potwierdzony stan

- [x] Wybrać `numervia.net` jako domenę projektu.
- [x] Zarejestrować domenę w Route 53; użytkownik otrzymał e-mail potwierdzający zakończenie rejestracji.
- [x] Potwierdzić utworzenie osobnej publicznej strefy Route 53 `numervia.net` w konsoli. Nie tworzyć drugiej strefy dla tej samej domeny.
- [ ] Sprawdzić datę wygaśnięcia, ustawienie auto-renew i ochronę danych kontaktowych w Registered domains. Nie zakładać, że odnowienie wyłączono.
- [ ] Podłączyć domenę do aplikacji. Sama rejestracja nie uruchamia strony.

Rejestracja i strefa istnieją w AWS, podobnie jak wcześniej utworzony parametr YouTube. Stos aplikacji nie został wdrożony. Nie zmieniono rekordów istniejącego portfolio.

## Plan infrastruktury — jeszcze bez implementacji i wdrożenia

- [ ] Przygotować osobny moduł CDK dla konfiguracji domeny, pozostawiając w stacku tylko połączenia modułów.
- [ ] Wykorzystać istniejącą publiczną strefę `numervia.net`, zamiast tworzyć ją ponownie. Identyfikator strefy odczytać z konsoli przy implementacji; nie kopiować do dokumentacji danych konta lub kontaktów.
- [ ] Przygotować publiczny certyfikat ACM dla `numervia.net` w **us-east-1 (N. Virginia)**, zgodnie z wymaganiem CloudFront. Pozostałe zasoby regionalne aplikacji nadal planowane są w **eu-west-1 (Ireland)**.
- [ ] Uzgodnić sposób utworzenia certyfikatu i jego przekazania do CDK; certyfikatu jeszcze nie utworzono. Zastosować walidację DNS w istniejącej strefie i zachować jej rekord do odnowień. Nie kupować eksportowalnego certyfikatu ani nie generować kluczy prywatnych w repozytorium.
- [ ] Dodać `numervia.net` jako alternate domain name CloudFront i przypisać wydany certyfikat. `www.numervia.net` jest opcjonalne; nie zakładać, że zostało skonfigurowane lub objęte certyfikatem.
- [ ] Dodać rekordy Alias A oraz AAAA do dystrybucji (obecny CloudFront ma IPv6). Zachować istniejące NS/SOA, nie zmieniać strefy portfolio.
- [ ] Zmienić produkcyjny origin CORS API na `https://numervia.net`; obecny CDK wskazuje wygenerowany adres CloudFront. Samo DNS nie aktualizuje CORS.
- [ ] Zachować Function URL jako osobny adres API; konfiguracja własnej domeny backendu nie jest częścią tego planu. Build frontendu musi otrzymać prawdziwy origin API.
- [ ] Dodać testy szablonu certyfikatu/domeny/DNS/CORS oraz wykonać kompilację i synth przed osobno uzgodnionym wdrożeniem.
- [ ] Po wdrożeniu sprawdzić HTTPS, DNS, podstrony React, kalkulator oraz brak błędów CORS; dopiero wtedy oznaczyć adres jako działający publiczny serwis.

Podłączenie domeny jest nadal otwartą częścią punktu 7 roadmapy, nie powodem odhaczenia całego etapu. Próbę infrastruktury można wykonać pod wygenerowanym adresem CloudFront tylko po jawnym uzgodnieniu takiego zakresu; nie pomija to pozostałych kontroli.

## Koszty i utrzymanie

Cena pokazana przy wyborze `.net`: 17 USD za rok. Standardowa strefa Route 53: 0,50 USD miesięcznie, czyli 6 USD za 12 miesięcy. Razem około **23 USD rocznie przed podatkami**, bez hostingu, ewentualnych płatnych zapytań DNS i innych usług. To plan kosztów, nie odczyt faktury. Cena kolejnego odnowienia wymaga sprawdzenia przed terminem.

Zapytania do rekordów Alias wskazujących CloudFront nie są dodatkowo płatne; inne rodzaje zapytań mogą być. Nie włączać Advanced hosted zone ani innych płatnych dodatków bez uzgodnienia. Domena jest opłacana okresowo; zakończenie rozwoju projektu nie wyłącza automatycznie odnowienia ani opłat DNS.

## Źródła

- [Wymagania certyfikatu CloudFront i region ACM](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/cnames-and-https-requirements.html)
- [Route 53 Alias do CloudFront](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/routing-to-cloudfront-distribution.html)
- [Cennik Route 53](https://aws.amazon.com/route53/pricing/)
- [Odnowienie domeny](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/domain-renew.html)

Nie przechowywać w Git wiadomości potwierdzających z linkami śledzącymi, kontaktów właściciela, danych płatniczych ani sekretów.
