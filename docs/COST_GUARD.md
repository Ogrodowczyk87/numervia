# Numervia — automatyczne ograniczenie kosztów

## Stan i zakres

- [x] Przygotować lokalnie tag Project=Numervia i miesięczny budżet kosztów operacyjnych: ostrzeżenie po przekroczeniu 5 USD, próba wyłączenia po przekroczeniu 10 USD.
- [x] Ograniczyć funkcję wyłączającą do trzech Lambd aplikacji, dwóch harmonogramów i jednej dystrybucji CloudFront tego stacka. Bez dostępu do RDS, sekretów dostawców i usuwania danych S3.
- [x] Przygotować osobną paczkę funkcji wyłączającej w infra/functions/cost-shutdown. Korzysta z boto3 dostarczanego przez runtime Lambda; nie wymaga przebudowania paczki backendu.
- [x] Testować lokalnie konfigurację i obsługę zdarzeń, błędów oraz powtórnych powiadomień; bez wywołań AWS.
- [ ] Wdrożyć po osobnym poleceniu. Mechanizm nie działa jeszcze na koncie AWS.
- [ ] Aktywować Project jako cost allocation tag w Billing i sprawdzić, że budżet rzeczywiście widzi koszty Numervii.
- [ ] Podać prywatny adres BudgetAlertEmail przy wdrożeniu, poza repozytorium i publicznymi logami; potwierdzić obie subskrypcje SNS e-mail. Istniejący budżet całego konta na 20 USD pozostaje bez zmian.
- [ ] Przeprowadzić uzgodniony test wyłączenia na wdrożonej próbnej aplikacji i sprawdzić odzyskiwanie po awarii. Test wyłączy aplikację i wymaga osobnego polecenia.

## Dodatkowe zatrzymanie przy ruchu API

Trzy alarmy CloudWatch obserwują BackendApi: co najmniej 120 żądań w okresie 60 s, 1000 w 3600 s lub 5000 w 86400 s. Publikują do tego samego tematu wyłączającego. Rola funkcji wyłączającej nie otrzymuje nowych uprawnień; polityka SNS dopuszcza tylko wskazane alarmy i własne konto. Powrót alarmu do OK nie wznawia zasobów. Przywracanie wymaga kontroli stanu alarmów, ponieważ akcje następują przy zmianie stanu. Szczegóły i granice: [API_TRAFFIC_GUARD.md](API_TRAFFIC_GUARD.md).

Ta warstwa nie czeka na Billing, ale nadal ma opóźnienia. Nie wykrywa ruchu pobierającego wyłącznie frontend CloudFront i nie gwarantuje maksymalnej wysokości rachunku. Przygotowana lokalnie, niewdrożona. Nominalnie trzy alarmy kosztują łącznie 0,30 USD/miesiąc w Ireland, bez odejmowania bezpłatnej puli, plus użycie istniejącego SNS/Lambdy.

## Co mierzy budżet

Filtr to TagKeyValue user:Project$Numervia. Obejmuje koszty przypisane przez Billing do zasobów z tym tagiem, także zasobów zabezpieczenia, jeśli dana pozycja obsługuje alokację tagami. Kredyty i zwroty nie pomniejszają mierzonego kosztu; podatek nie jest wliczany. Kwoty są w USD, miesiąc kalendarzowy.

To budżet operacyjny projektu, nie całego konta ani całkowitego rachunku z podatkiem. Nie obejmuje zakupu/odnowienia domeny, nieoznaczonych istniejących zasobów (np. ręcznie utworzonej strefy DNS i parametru SSM), innych projektów, artefaktów bootstrap ani pozycji bez obsługi tego tagu. Istniejący alarm całego konta nadal jest potrzebny.

Tag trzeba aktywować w Billing. Pojawienie się tagu i danych kosztowych może potrwać; nowy budżet bez danych nie jest potwierdzeniem ochrony. [Aktywowanie tagów kosztowych](https://docs.aws.amazon.com/awsaccountbilling/latest/aboutv2/activating-tags.html).

## Działanie

1. AWS Budgets publikuje ostrzeżenie na osobny temat SNS po przekroczeniu 5 USD.
2. Po przekroczeniu 10 USD publikuje na drugi temat, z subskrypcją e-mail oraz funkcją CostShutdown. Potwierdzenie e-mail nie steruje subskrypcją Lambdy, ale jest wymagane, żeby właściciel otrzymywał wiadomości.
3. CostShutdown ustawia ReservedConcurrentExecutions=0 tylko dla BackendApi, NewsRefresh i VideoRefresh. Trwające wywołania mogą dokończyć pracę; same próby żądań i pozostałe usługi nie stają się przez to bezkosztowe.
4. Wyłącza dwa harmonogramy, zachowując ich konfigurację, oraz wysyła aktualizację Enabled=false do właściwego CloudFront z IfMatch/ETag. Propagacja wyłączenia CloudFront wymaga czasu. Pliki już zapisane w przeglądarce nie znikają.
5. Błąd jednego kroku nie pomija pozostałych; niepełne wyłączenie kończy się błędem, aby Lambda ponowiła próbę. Powtórne powiadomienie nie włącza zasobów. Po dwóch ponowieniach nieudane zdarzenie trafia do kolejki CostShutdownFailures (retencja 14 dni); URL jest outputem stacka. Sprawdzić logi i kolejkę po każdym alarmie — e-mail o progu nie potwierdza udanego wyłączenia.

Koszty S3, DNS, domeny, logów, powiadomień i innych pozostawionych zasobów mogą nadal narastać. Wyłączenie nie usuwa danych. Budgets jest opóźniony i nie działa jak licznik czasu rzeczywistego: próg 10 USD zostawia zapas, ale **nie gwarantuje rachunku poniżej 20 USD**. [Opóźnienia Budgets](https://docs.aws.amazon.com/cost-management/latest/userguide/budgets-managing-costs.html).

## Ponowne uruchomienie

Brak automatycznego resetu ani wznowienia na początku następnego miesiąca. Najpierw ustalić źródło kosztu i potwierdzić decyzję właściciela. Odtworzyć ręcznie Enabled=true dla dystrybucji oraz concurrency 2/1/1 dla API/newsów/filmów. Harmonogramy włączyć wyłącznie zgodnie z gotowością stanu live, limitów i warunków dostawców; domyślnie pozostają wyłączone. Nie resetować liczników dostawców.

Automatyzacja zmienia właściwości zarządzane przez CloudFormation poza stackiem (drift). Zwykły deploy nie gwarantuje ich odtworzenia, gdy szablon się nie zmienił; po przywróceniu porównać stan ze stackiem. Deploy zmieniający te właściwości może również wznowić zatrzymane zasoby — nie wdrażać bez sprawdzenia stanu i przyczyny alarmu. Przy kolejnym przekroczeniu/dostarczeniu powiadomienia funkcja ponownie zatrzyma projekt; powiadomienie Budgets nie jest ciągłą blokadą i nie należy polegać na nim jako na stałej zaporze.

## Lokalne sprawdzenie

Z katalogu infra:

```sh
node node_modules/typescript/bin/tsc
node --test tests/*.test.cjs
../backend/.venv/bin/python -m pytest -q tests/test_cost_shutdown.py
../backend/.venv/bin/python -m ruff check functions/cost-shutdown/index.py tests/test_cost_shutdown.py
```

Synth nie wdraża ani nie wyłącza zasobów. Potrzebne jest osobne zatwierdzenie wdrożenia i testu w AWS.
