# Инженерный план: нативная многотельная динамика в JSBSim

## 1. Что уже есть в репозитории (аудит)

Ключевой вывод: **динамический пересчёт тензора инерции и ЦМ уже частично реализован** для точечных масс, топлива и газа, но только в рамках **одного твёрдого тела**.

- `FGMassBalance::Run()` каждый кадр пересчитывает массу, ЦМ и `mJ`/`mJinv` из базы, pointmass, баков, газа и веса дочерних FDM — `src/models/FGMassBalance.cpp:184-265`.
- Параллельная теорема уже применяется через `GetPointmassInertia()` — `src/models/FGMassBalance.h:161-174`.
- `PointMass` хранит форму, вес, положение и локальную инерцию — `src/models/FGMassBalance.h:238-298`.
- Уравнения вращения используют `J`/`Jinv` — `src/models/FGAccelerations.cpp:138-164`.
- Уже есть PGS-решатель с множителями Лагранжа для трения/контактов — `src/models/FGAccelerations.cpp:232-330`, `src/math/LagrangeMultiplier.h`.
- Есть механизм дочерних FDM (`<child>`), но он **не поддерживает силовое/моментное сопряжение и шарниры**: в `FGFDMExec.cpp:1053` прямо написано «NOT YET SUPPORTED», а `FGMassBalance` учитывает только вес детей (`FGMassBalance.cpp:166-172, 194-200`).
- Порядок исполнения моделей жёстко задан enum — `src/FGFDMExec.h:225-241`, цикл — `src/FGFDMExec.cpp:406-430`, передача входов — `src/FGFDMExec.cpp:434-604`.
- Схема конфигурации — `JSBSim.xsd:489-556` (`mass_balance`, `pointmass`), корень — `JSBSim.xsd:30-98`.
- Python-биндинги — `python/jsbsim.pyx.in:637-669`, `python/jsbsim.pxd:189-191`.
- Тесты — `tests/TestPointMassInertia.py`, `tests/TestMassChangeOnGround.py`, CxxTest в `tests/unit_tests/`.

**Чего не хватает:** графа тел, относительных степеней свободы, шарниров/связей, решателя связанной динамики, агрегации составных массовых свойств по телам, силового сопряжения дочерних тел.

---

## 2. Целевая архитектура

Предлагаю **гибридный поэтапный** подход, не ломающий одиночное тело:

```
FGFDMExec
 ├─ FGMultiBody (новый модель-координатор)
 │   ├─ FGRigidBody[0..N]      (масса, CoM, I, 6-DOF состояние, силы/моменты)
 │   ├─ FGJoint[0..M]          (fixed/revolute/prismatic/spherical, limits)
 │   ├─ FGMultiBodySolver      (PGS/Baumgarte, опц. Featherstone ABA)
 │   └─ FGMassProperties       (агрегатор CoM/I, переиспользуемый)
 ├─ FGPropagate               (root body adapter / legacy path)
 ├─ FGAccelerations           (legacy path)
 └─ ... существующие модели
```

Принципы:
1. **Обратная совместимость**: при `N=1` и отсутствии `<multibody>` поведение бит-в-бит совпадает с текущим.
2. **Максимальные координаты + velocity-level PGS** для v1 — переиспользует существующий `LagrangeMultiplier`/PGS и допускает замкнутые кинематические цепи. Featherstone ABA — как оптимизация для дерева шарниров на этапе 4.
3. **Единые массовые свойства**: вынести логику `FGMassBalance` в переиспользуемый `FGMassProperties`, чтобы и одиночное, и многотельное тело считали CoM/I одним кодом.
4. **Соглашение о системах координат**: структурная (x назад, y вправо, z вверх, дюймы) ↔ body (x вперёд, y вправо, z вниз, футы) через существующий `StructuralToBody()` — `FGMassBalance.cpp:365-394`.

---

## 3. Этапы реализации

### Этап 0. Рефакторинг массовых свойств (без изменения поведения)
- Выделить `FGMassProperties` (новые `src/models/FGMassProperties.{h,cpp}`): масса, локальный CoM, локальный тензор, методы `AddPointMass`, `AddBody`, `ComputeComposite()`.
- Перевести `FGMassBalance` на использование `FGMassProperties`, сохранив публичный API (`GetJ`, `GetJinv`, `GetXYZcg`, `GetPointmassInertia`).
- Добавить юнит-тесты эквивалентности: старые и новые расчёты совпадают на существующих моделях.
- **Файлы:** `src/models/FGMassBalance.{h,cpp}`, `src/models/CMakeLists.txt`, `tests/unit_tests/`.

### Этап 1. Модель данных тел и шарниров
- `FGRigidBody` (`src/models/FGRigidBody.{h,cpp}`): id, имя, масса, локальный CoM, локальный `I`, состояние (позиция/ориентация/скорости), аккумуляторы сил/моментов, ссылка на родителя.
- `FGJoint` (`src/models/FGJoint.{h,cpp}`): тип (`fixed`, `revolute`, `prismatic`, `spherical`), тела, точка/ось в локальных координатах, пределы, демпфирование.
- `FGMultiBody` (`src/models/FGMultiBody.{h,cpp}`): владеет телами и шарнирами, строит граф, валидирует циклы.
- Парсинг XML: новый верхнеуровневый `<multibody>` (или `<body>`/`<joint>` внутри `mass_balance` — см. вопрос ниже).
- **Файлы:** новые классы, `src/FGFDMExec.{h,cpp}`, `JSBSim.xsd`, `src/models/CMakeLists.txt`.

### Этап 2. Агрегация CoM/инерции в реальном времени
- `FGMultiBody::UpdateMassProperties()`: 
  - CoM: `r_c = Σ m_i r_i / Σ m_i`;
  - тензор: `I_c = Σ (R_i I_i R_iᵀ + m_i (|d_i|² E − d_i d_iᵀ))`, `d_i = r_i − r_c`;
  - пересчёт при изменении относительных координат/масс, а не только раз в кадр (dirty-флаг + событие).
- Экспорт в `FGMassBalance`/`FGAccelerations` для root body, чтобы существующие аэродинамика/двигатели/шасси получали актуальный ЦМ.
- Свойства: `inertia/body[n]/mass`, `.../cg-*`, `.../ixx-*`, `multibody/composite/cg-*`, `.../ixx-*`.
- **Файлы:** `FGMultiBody`, `FGMassProperties`, `FGMassBalance`, `FGFDMExec.cpp` (`LoadInputs`).

### Этап 3. Решатель связанной динамики
- Максимальные координаты: для каждого тела 6 DOF; уравнения Ньютона–Эйлера.
- Связи на уровне скоростей: `J·v = 0` (и `J·v = b` для приводов), решаются PGS с Baumgarte-стабилизацией; переиспользовать `LagrangeMultiplier` и стиль `CalculateFrictionForces()`.
- Интеграция: новый `FGMultiBody::Run()` заменяет/оборачивает `FGPropagate`+`FGAccelerations` при включённом multibody; root body пишется обратно в `FGPropagate::VState` для совместимости с output/IC/trim.
- Порядок в enum: вставить `eMultiBody` после `eAircraft`/перед `eAccelerations` (или заменить `eAccelerations` при флаге).
- **Файлы:** `FGMultiBody`, `FGJoint`, `FGFDMExec.{h,cpp}`, `FGPropagate`, `FGAccelerations`.

### Этап 4. Силовое сопряжение и производительность
- Каждое тело получает собственные аэро/тягу/контакты (через существующие модели или облегчённые per-body адаптеры); силы/моменты складываются в `FGRigidBody`.
- Опционально: Featherstone ABA для дерева шарниров (O(n)), PGS — fallback для замкнутых цепей.
- Профилирование: бюджет шага, кэширование `Jinv`, ранний выход при `Holding`.
- **Файлы:** `FGMultiBody`, `FGAircraft`, `FGAccelerations`, `FGGroundReactions`.

### Этап 5. API, вывод, документация, тесты
- Python: `get_multibody()`, `get_body(i)`, `get_joint(i)`, свойства — `python/jsbsim.pyx.in`, `python/jsbsim.pxd`, `python/__init__.py`.
- Output: группы `multibody/body[n]/*`, `multibody/joint[n]/*`.
- Документация: `doc/DevelopersDocs.md`, Doxygen-комментарии, обновление `JSBSim.xsd`.
- Тесты (см. раздел 6).

---

## 4. Предлагаемый формат конфигурации

```xml
<multibody>
  <body name="fuselage">
    <mass unit="KG">...</mass>
    <location name="CG" unit="M"><x>..</x><y>..</y><z>..</z></location>
    <inertia unit="KG*M2"><ixx>..</ixx><iyy>..</iyy><izz>..</izz>
      <ixy>..</ixy><ixz>..</ixz><iyz>..</iyz></inertia>
  </body>
  <body name="rotor">...</body>
  <joint name="rotor-hub" type="revolute" body1="fuselage" body2="rotor">
    <location unit="M"><x>..</x><y>..</y><z>..</z></location>
    <axis><x>0</x><y>1</y><z>0</z></axis>
    <limits unit="DEG"><min>-180</min><max>180</max></limits>
    <damping>..</damping>
  </joint>
</multibody>
```

Совместимость: если `<multibody>` отсутствует — работает текущий одиночный путь. Если присутствует — root body берётся из `mass_balance`, остальные — из `<body>`.

---

## 5. Ключевые алгоритмы

- **Составной CoM/инерция** (этап 2): параллельная теорема, пересчёт по dirty-флагу; сложность O(N).
- **Связанная динамика** (этап 3): 
  - `M·q̈ + C(q,q̇) = Q + Jᵀλ`;
  - ограничения `Φ(q)=0`, стабилизация `Φ̇ + βΦ = 0`;
  - PGS по λ (как в `CalculateFrictionForces`), либо ABA для дерева.
- **Согласование с текущими EOM**: root body `PQRdot = Jinv(M − ω×Jω)` сохраняется как частный случай; multibody-решатель выдаёт те же величины при `N=1`.

---

## 6. Тестирование и валидация

- **Регрессия одиночного тела**: все существующие `ctest` и `tests/TestPointMassInertia.py`, `TestMassChangeOnGround.py` должны пройти без изменений.
- **Аналитические кейсы**: свободный двойной маятник (сохранение энергии/импульса), свободно летящее тело с вращением (сохранение момента), два тела на fixed-шарнире (CoM/инерция совпадают с ручным расчётом).
- **Свойства**: `J·Jinv = E`, симметрия `J`, положительная определённость.
- **CxxTest**: `FGMultiBodyTest`, `FGMassPropertiesTest` в `tests/unit_tests/CMakeLists.txt`.
- **Python**: `tests/TestMultiBody.py` — сравнение с эталонной траекторией, проверка динамического CoM при перемещении тела.
- **Производительность**: бенчмарк шага для N=2..20 тел, отсутствие аллокаций в горячем пути.

---

## 7. Риски и меры

| Риск | Мера |
|---|---|
| Ломка одиночного пути | Флаг `multibody/enabled`, этап 0 с тестами эквивалентности |
| Замкнутые цепи / переопределённые связи | PGS + Baumgarte, диагностика ранга; ABA только для дерева |
| Разные системы координат | Единый слой `StructuralToBody`/`BodyToStructural`, тесты преобразований |
| Численная устойчивость при больших `dt` | Субшаги, демпфирование, лимиты шарниров |
| Влияние на trim/linearization | Адаптер root body в `FGPropagate`, отдельные тесты trim |
| Производительность | Кэш `Jinv`, dirty-флаги, профилирование, ABA на этапе 4 |

---

## 8. Вопросы для уточнения (влияют на объём)

1. **Область**: нужны ли настоящие шарниры с относительными DOF (rotor, flapping, подвес), или достаточно «составного твёрдого тела» с подвижными pointmass (топливо/груз)? Это разница между этапами 1–3 и только этапом 2.
2. **Типы шарниров**: fixed/revolute/prismatic/spherical достаточно? Нужны ли замкнутые цепи и приводы (моторы на шарнирах)?
3. **Переиспользование `<child>`**: развивать существующий механизм дочерних FDM в полноценные тела или вводить отдельный `<multibody>`? (Рекомендую отдельный — чище и не ломает `<child>`.)
4. **Решатель**: приемлем ли PGS/максимальные координаты для v1 (проще, устойчивее к цепям), или сразу нужен Featherstone ABA (быстрее для дерева)?
5. **Целевой шаг/производительность**: какой `dt` и сколько тел должны держаться в реальном времени?
6. **Per-body аэродинамика/тяга/шасси**: каждое тело — полноценный FDM-стек, или тела получают только внешние силы/моменты?

Если подтвердите приоритет (например, «шарниры + rotor + PGS, без замкнутых цепей»), я разверну план в конкретные задачи с оценками и порядком PR.