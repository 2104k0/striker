# Инженерный план: нативная многотелая динамика в JSBSim

## 1. Что есть сейчас (анализ репозитория)

JSBSim — строго **однотельное** ядро:

- `FGMassBalance::Run()` каждый кадр пересчитывает массу, CG и тензор инерции `mJ`/`mJinv` из базовой инерции + точечных масс + баков + газовых ячеек (`src/models/FGMassBalance.cpp:184-265`). То есть «динамический CoM/инерция» для *точечных масс* уже есть, но только через теорему Гюйгенса-Штейнера для неподвижных относительно корпуса масс.
- Уравнения движения — одно тело: `vPQRidot = Jinv * (Moment - PQRi × (J·PQRi))` (`src/models/FGAccelerations.cpp:138-164`), трансляции — `CalculateUVWdot` (`:183-205`).
- `FGPropagate` интегрирует единственный `VehicleState` (`src/models/FGPropagate.h:101-140`).
- Есть зачаток «child FDM»: `FGFDMExec::ReadChild` (`src/FGFDMExec.cpp:1262-1311`), `ChildFDMList`, поля `Loc/Orient/mated/internal`. Но в коде прямо помечено `NOT YET SUPPORTED` (`src/FGFDMExec.cpp:1053`), а `mated`-дети учитываются только как **вес** в родительском mass balance (`FGMassBalance.cpp:166-172, 194-200`). Реакций в шарнирах, относительного движения и связанной динамики нет.
- Для контактов уже есть решатель Лагранжа/PGS (`src/math/LagrangeMultiplier.h`, `FGAccelerations::CalculateFrictionForces`, `:232-330`) — его паттерн можно переиспользовать для связей между телами.
- Математика: `FGMatrix33` умеет `Inverse/Transposed/Determinant` (`src/math/FGMatrix33.h:216-283`), `FGQuaternion`, `FGColumnVector3` — достаточно для 3×3-блочной сборки.
- Схема конфигурации: `<mass_balance>`/`<pointmass>` в `JSBSim.xsd:489-556`; `<child>` в XSD не описан.
- Тесты: CxxTest, список в `tests/unit_tests/CMakeLists.txt:4-24`; сборка моделей — `src/models/CMakeLists.txt`.

**Вывод:** нужен новый слой «граф твёрдых тел + шарниры + связанная динамика», а существующий mass balance должен уметь получать композитные CoM/J из этого слоя, сохраняя однотельный путь без регрессий.

## 2. Цели и границы

**Цели**
- Граф/дерево твёрдых тел с относительным движением.
- Шарниры: fixed, revolute, prismatic, spherical, universal, free (6DOF), с лимитами и опционально моторами/пружинами/демпферами.
- Пересчёт композитных массы, CoM и тензора инерции каждый кадр из текущих состояний тел.
- Корректная передача сил/моментов через шарниры (реакции), влияние на движение базового тела.
- Полная обратная совместимость: при выключенной многотелости — бит-в-бит прежние результаты.

**Не входит в v1 (предлагаю)**
- Замкнутые кинематические циклы (closed loops) — только дерево.
- Контактная динамика тело-тело (только тело-земля через существующий ground solver).
- Мягкие деформируемые тела.

## 3. Предлагаемая архитектура

Новые классы в `src/models/`:

1. **`FGRigidBody`** (`FGRigidBody.{h,cpp}`)
   - масса, тензор инерции в собственном body-frame, локальный трансформ относительно родителя;
   - состояние: положение, ориентация (квази), линейная/угловая скорость;
   - аккумуляторы `Force`/`Moment` в body-frame;
   - методы world-transform, композитной инерции, применения импульса.

2. **`FGJoint`** + наследники (`FGJoint.{h,cpp}`)
   - `FGFixedJoint`, `FGRevoluteJoint`, `FGPrismaticJoint`, `FGSphericalJoint`, `FGUniversalJoint`, `FGFreeJoint`;
   - constraint equations, Jacobian (3×n и 3×n для ориентации), лимиты, мотор/пружина/демпфер;
   - единый интерфейс `GetConstraintJacobian()`, `GetBias()`, `ApplyImpulse()`.

3. **`FGMultiBody`** (`FGMultiBody.{h,cpp}`, наследник `FGModel`)
   - владеет деревом `FGRigidBody` и списком `FGJoint`;
   - собирает обобщённую матрицу масс `M(q)` (блочно из 3×3), bias-силы (гироскопические/центробежные), вектор обобщённых сил;
   - решает связи, интегрирует состояния тел;
   - каждый кадр вычисляет композитные `Mass`, `vXYZcg`, `mJ`, `mJinv` и отдаёт их в `FGMassBalance`/`FGAccelerations`;
   - публикует свойства в дерево свойств.

4. **`FGMultiBodyState`** (при необходимости) — контейнер состояний для интеграторов.

**Формулировка динамики — два варианта (нужно ваше решение):**

- **A. Maximal coordinates + PGS/Lagrange (рекомендую для v1).** Каждое тело — 6DOF, связи — голономные ограничения, решаются итеративно (sequential impulses/PGS), переиспользуя паттерн `CalculateFrictionForces`. Плюсы: проще интегрируется с существующими силовыми моделями, обобщается на циклы/контакты. Минусы: жёсткость при малом `dt`, нужна стабилизация (Baumgarte) и субшаги.
- **B. Reduced coordinates / Articulated Body Algorithm (Featherstone).** O(n), устойчивее для деревьев, но требует joint-space формулировки и переписывания сбора сил. Дороже в реализации.

Рекомендация: **A для v1**, с архитектурной возможностью позже заменить решатель на ABA без смены конфигурации/API.

## 4. Точки интеграции

- **Порядок моделей** (`src/FGFDMExec.h:225-241`): добавить `eMultiBody` между `eAircraft` и `eAccelerations` (силы уже собраны, а ускорения ещё не посчитаны). В `LoadInputs` (`src/FGFDMExec.cpp:434-604`) добавить ветку `eMultiBody` и при включённом режиме переключать `eMassBalance`/`eAccelerations` на композитные данные.
- **`FGMassBalance`**: при `multibody enabled` брать `Mass/vXYZcg/mJ/mJinv` из `FGMultiBody`; иначе — текущая логика. Сохранить `GetPointmassInertia` и `StructuralToBody` как есть.
- **`FGAccelerations`**: для корневого тела либо использовать обобщённые ускорения из `FGMultiBody`, либо оставить как fallback. Учесть, что `CalculateFrictionForces` сейчас предполагает одно тело (`FGAccelerations.cpp:225-228`) — для v1 ground-контакты оставить на корневом теле.
- **`FGPropagate`**: корневое тело продолжает жить в `VehicleState`; состояния дочерних тел хранит `FGMultiBody`. Нужен аккуратный перенос опорной точки при смещении композитного CoM (сейчас `NudgeBodyLocation`, `FGMassBalance.cpp:218-221`) — иначе появятся паразитные импульсы.
- **Силы**: v1 — аэродинамика/тяга на корневом теле, внешние силы (`FGExternalForce`) можно привязывать к конкретному телу; ground reactions — корневое тело. Полное per-body аэро — отдельная фаза.
- **`<child>` vs новый `<multibody>`**: рекомендую **новую секцию `<multibody>`**, не ломая семантику `<child>` (child FDM остаётся для независимых ЛА). Либо расширить `<child>` атрибутами `joint`/`parent` — это решение за вами.

## 5. Расширение схемы (`JSBSim.xsd`)

```xml
<multibody>
  <body name="fuselage">
    <mass_balance> ... </mass_balance>   <!-- переиспользуем существующий тип -->
    <location>...</location>
    <orient>...</orient>
  </body>
  <body name="rotor"> ... </body>
  <joint name="hub" type="revolute">
    <parent>fuselage</parent>
    <child>rotor</child>
    <location>...</location>
    <axis><x>0</x><y>0</y><z>1</z></axis>
    <limits min="..." max="..."/>
    <motor>...</motor>
  </joint>
</multibody>
```

Добавить типы `body`, `joint`, `axis`, `limits`; валидировать дерево (один корень, отсутствие циклов в v1).

## 6. Свойства (property tree)

- `multibody/body[i]/mass-slugs`, `.../cg-x-in`, `.../inertia/ixx-slugs_ft2` …
- `multibody/body[i]/position/{x,y,z}`, `.../velocity/...`, `.../orientation/...`
- `multibody/joint[i]/angle-rad`, `.../rate-rad_sec`, `.../torque-lbsft`, `.../limit-min/max`
- `multibody/composite/{mass-slugs,cg-x-in,ixx-slugs_ft2,...}`
- `simulation/multibody/enabled` (по умолчанию `false`).

## 7. Поэтапный план

| Фаза | Содержание | Оценка |
|---|---|---|
| 0. Spike | Прототип композитной инерции + 2-тело «маятник», сверка с аналитикой | 1–2 нед |
| 1. Data model | `FGRigidBody`, `FGJoint`, `FGMultiBody` (скелет), XSD, property bindings, флаг off | 2–3 нед |
| 2. Composite mass | Динамические CoM/J, интеграция с `FGMassBalance`, регресс single-body | 1–2 нед |
| 3. Constraint dynamics | PGS-решатель, типы шарниров, лимиты, интеграция, связь с корнем | 3–4 нед |
| 4. Forces | Per-body external forces, привязка аэро/тяги, ground на корне | 2–3 нед |
| 5. Trim/linearization/output | `FGTrim`, `FGTrimAnalysis`, `FGStateSpace`, `FGOutput*` | 2 нед |
| 6. Validation/docs | Тесты, эталонные кейсы, документация, XSD | 2 нед |

Итого ~3–4 месяца на одного инженера.

## 8. Тестирование и валидация

- Unit: композитная инерция (параллельная ось), симметрия/положительная определённость `M(q)`, Jacobian шарниров, лимиты.
- Физика: свободное тело — сохранение импульса/момента/энергии; 2-тело маятник vs аналитика; single-body предел совпадает с текущим JSBSim.
- Регресс: все существующие модели при `multibody=false` — бит-в-бит.
- Добавить тесты в `tests/unit_tests/CMakeLists.txt` и тестовый ЛА с шарнирным телом.
- Проверить `FGOutputSocket`/`FGOutputTextFile` (сейчас пишут один `J`, `src/input_output/FGOutputSocket.cpp:346-354`).

## 9. Риски

- Жёсткость связей при малом `dt` → субшаги/итерации, Baumgarte.
- Смещение опорной точки/CoM → паразитные импульсы (критично для ground).
- Конфликт с ground-решателем Лагранжа (сейчас один rigid body).
- Trim/linearization предполагают одно тело.
- Производительность и обратная совместимость.

## 10. Вопросы для уточнения

1. **Топология:** только дерево или нужны замкнутые циклы?
2. **Набор шарниров v1:** fixed/revolute/prismatic достаточно, или сразу spherical/universal/free?
3. **Формулировка:** maximal-coordinate PGS (быстрее внедрить) или reduced-coordinate ABA (эффективнее)?
4. **Конфиг:** новая секция `<multibody>` или расширяем существующий `<child>`?
5. **Силы на дочерних телах:** нужна ли независимая аэродинамика/тяга, или v1 — только внешние силы?
6. **Требование бит-в-бит совместимости** при выключенном режиме — обязательно?
7. **Trim/linearization:** замораживать шарниры или включать их DOF в trim?
8. **Целевая производительность:** число тел, `dt`, платформа (real-time?).

После ваших ответов на п.1–4 я уточню архитектуру (особенно выбор A/B и схему конфигурации) и разверну план в задачи с конкретными файлами и сигнатурами.