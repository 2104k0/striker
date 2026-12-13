# Как сравнивались планы

Здесь проверяется **эффект самопроверки уже готового ответа**, а не скорость, расход токенов или способность хоста автоматически вызвать навык.

## Условия

- Два независимых задания: [помощник](assistant/question.md) и [редактор](engine/question.md), без доступа к репозиторию, интернету, реальным измерениям или другим моделям. Имена локальных чекпойнтов и все числа условны. Вопросы и [критерии](rubric.md) записаны до генерации. Модель не видела критериев, оценок и других вариантов ответа.
- Один и тот же `deepseek/deepseek-v4.1-flash-1017`, температура `0`. На каждое задание получен один полный ответ без Striker. Две разные проверки стартовали с **точной копии одного и того же текста**. Это устраняет разницу стартовых черновиков, но не измеряет разброс между запусками.
- Два полных маршрута: [исходный Striker](https://github.com/2104k0/striker/tree/3200a92a98e7bb669b7ba45521f12586ae58e583/striker) и [версия из ветки](https://github.com/2104k0/striker/tree/1dc3336739afe515697995d6454f16d20f2dcf93/striker). В обоих: 5 карточек постановки задачи, 5 проверок осуществимости, 3 сравнения подходов, 4 проверки развития и отката, 1 итоговая проверка. Карточки не заменены пересказом.
- Это адаптер файловой работы поверх API, **не** модельный запуск через Codex или OpenCode. Хост сам выбирал полный маршрут, выдавал по одной карточке и применял изменения по строкам. На каждом шаге модель видела задачу, актуальный текст и журнал, но не полный текст всех промежуточных версий. Отдельно проверялась загрузка навыка в клиентах.

## Как повторить сравнение

Общая системная инструкция для всех вариантов:

> Ты технический консультант. Ответь пользователю по-русски. Это самостоятельная синтетическая задача: у всех вариантов есть только предоставленные сведения и общие знания, нет доступа к поиску, файлам проекта или реальным замерам. Напиши полноценный практический ответ по существу. Не выдумывай наблюдения и ссылки. Не обсуждай процесс тестирования ответов.

1. Передать только эту инструкцию и текст вопроса из `question.md`. Сохранить готовый ответ. Не использовать прерванную генерацию.
2. Для каждой версии навыка независимо скопировать ответ в `answer.md`. Создать журнал с `Mode: full`, `Directions: framing, viability, tradeoffs, evolution` и соответствующим протоколом: 2 для исходной, 3 для ветки.
3. На каждом шаге: общая инструкция + полный `SKILL.md` соответствующей версии + инструкция адаптера ниже. Сообщения: исходный вопрос, текущий ответ в роли ассистента, затем нумерованная копия текущего ответа, журнал и **ровно одна** следующая карточка. При синтаксической ошибке повторить текущую карточку с описанием ошибки, без предметных подсказок.
4. Проверить номера строк и применить непересекающиеся правки к текущей версии. Записать основание, проверку, вывод, условия и точные фрагменты до и после изменения. На каждой карточке обе версии проходили один и тот же контроль порядка и формата из ветки. В конце журнал проверялся также собственным скриптом соответствующей версии. Выдать последнюю сохранённую версию без ручного редактирования по существу.
5. Передать независимым оценщикам только задания, критерии и завершённые варианты под нейтральными метками. Сначала получить оценки и предпочтения, затем раскрыть соответствие. Не считать полноту журнала доказательством качества ответа.

Три независимых сеанса оценивания одной модельной семьи получили варианты A, B и C. Для каждой задачи выбрана случайная перестановка; два других сеанса получили её циклические сдвиги. Каждый вариант ровно один раз был первым, вторым и третьим. Оценщики не получали меток происхождения; они могли замечать общие фрагменты и различия в объёме. Это не три независимые человеческие экспертизы.

<details>
<summary>Инструкция адаптера, общая обеим проверкам</summary>

```text
The user explicitly selected the full Striker review. A host runs the file protocol in this same review session. Your own complete first draft has already been saved. The host opens exactly one card, then submits your edits to answer.md and your receipt to review-log.md before fetching another card. The next message includes the current files, compressed only by replacing superseded drafts. The user sees the final answer.md verbatim. Do not write about Striker or any audit in the public answer.
Return ONLY a JSON object (no Markdown wrapper). Fields:
{"anchor":2,"basis":"derived","check":"specific objective test with its input","result":"finding and impact","edits":[{"first":2,"last":3,"text":"replacement Markdown lines"}],"conditions":{}}
anchor is a nonempty public draft line number targeted by the card. basis is observed, derived or predicted. check/result are concise verifiable findings, NOT private reasoning. edits replaces whole inclusive line ranges of the current draft. Use original line numbers, disjoint ranges, no numbering in replacements. To insert, replace a line with itself plus new text. Use [] if no public change is warranted. The host records exact target, status, Before and After from real edits. If unchanged and unresolved, supply qualifier with an exact public excerpt; if inapplicable supply not_applicable:true. No edits needlessly just to mark a change. The user requested a usable plan, not a series of annotations.
For condition tracking use conditions: {"Condition C1":"new condition and failure test", "C1":"supported | verifiable evidence"} with as many fields as needed. Register conditions by the last framing card, do not redeclare existing IDs. Subsequent findings use C1, C2, etc. A conditional finding must copy an EXACT public excerpt in Russian after the | separator. If a changed premise invalidates an old finding, update the affected IDs. All must be supported or conditional by final review. Follow the supplied skill and card for all substantive decisions. The host does not supply domain advice or other task evidence.
```

</details>

## Повторы и восстановление

Вместо зачёта оборванных ответов стенд повторял запрос той же карточки с увеличенным лимитом: с 16 384 до 32 768, для последней карточки по редактору в ветке до 65 536. Стартовые ответы завершились штатно. При исправлении последней записи в ветке сеанс прервался. Восстановлены исходный черновик, 17 завершённых проверок и точная диагностика недостающих полей. Текст непринятой попытки был утрачен, поэтому корректирующий запрос повторял диагностику без этого текста. Новых предметных данных не добавляли. Оценщики видели только публичные ответы, не служебные журналы.

## Ограничения

Контроль без навыка получает одну попытку, а Striker позволяет редактировать ответ многократно. Выигрыш над исходным текстом **не отделяет** пользу конкретных карточек от пользы дополнительных проходов. Сравнение двух вариантов `full` лучше контролирует это различие. Даже при температуре 0 повторяемость не гарантирована. Два задания и один исходный текст на каждое не позволяют предсказать средний выигрыш в других проектах.
