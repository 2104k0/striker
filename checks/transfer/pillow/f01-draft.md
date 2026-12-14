# Инженерный план: потоковый resize+save для плиточных TIFF

## 1. Цель и границы

Добавить в Pillow новый **неразрушающий** API для плиточных TIFF, который:

- читает исходник плитками через libtiff, не загружая изображение целиком;
- уменьшает его фильтром `LANCZOS`;
- пишет результат в TIFF потоково, с ограничением рабочих буферов;
- для 8-битного RGB даёт **попиксельно точное** совпадение с `Image.resize` на целом изображении, включая границы плиток;
- не меняет поведение существующих `Image.resize`, `Image.save`, `TiffImageFile.load`.

На первом этапе сознательно не поддерживаются: `reducing_gap`, `NEAREST`, `RGBA/LA`, 16-бит, planar, CMYK/YCbCr, orientation != 1. Для них — явный fallback на существующий путь или понятная ошибка.

---

## 2. Что уже есть в репозитории

- `src/PIL/TiffImagePlugin.py:1424` — `_setup()`: разбор тегов, `_tile_size`, `_size`, `use_load_libtiff`.
- `src/PIL/TiffImagePlugin.py:1602` — построение tile-дескрипторов для raw tiled TIFF.
- `src/PIL/TiffImagePlugin.py:1328` — `_load_libtiff()`: загружает всё изображение целиком.
- `src/libImaging/TiffDecode.c:379` — `_decodeTile()`: чтение плиток через `TIFFReadTile` и раскладка в `Imaging`.
- `src/libImaging/Resample.c:182` — `precompute_coeffs()`.
- `src/libImaging/Resample.c:270` — `normalize_coeffs_8bpc()`.
- `src/libImaging/Resample.c:287` / `:380` — горизонтальный и вертикальный проходы 8bpc.
- `src/libImaging/Resample.c:708` — `ImagingResampleInner()`: двухпроходный алгоритм.
- `src/_imaging.c:1924` — `_resize()`: специальный случай integer-box + размер = размеру box → `ImagingCrop`.
- `src/PIL/TiffImagePlugin.py:1695` — `_save()`: сборка тегов и libtiff-энкодер.
- `src/encode.c:633` — `PyImaging_LibTiffEncoderNew()`: установка тегов для libtiff.
- `src/libImaging/TiffDecode.c:955` — `ImagingLibTiffEncode()`: запись scanline’ов.
- `setup.py:64` — список `_LIB_IMAGING`, куда добавлять новые C-файлы.
- `Tests/test_image_resample.py:485` — существующий тест `resize_tiled`, но он использует `box` на каждую плитку и `assert_image_similar`, то есть **не гарантирует точность**.

---

## 3. Ключевая идея точности

Нельзя делать `Image.resize` для каждой плитки с её `box`: коэффициенты будут считаться от размера плитки, а не от всего изображения, и на границах появится расхождение.

Нужно один раз посчитать **глобальные коэффициенты** от полного размера источника и `box`, а затем обрабатывать выход горизонтальными полосами:

1. Для полосы выходных строк `[oy0, oy1)` найти объединение исходных строк по глобальным `bounds_vert`.
2. Для всех выходных столбцов найти объединение исходных столбцов по глобальным `bounds_horiz`.
3. Прочитать исходный прямоугольник `[sx0, sx1) × [sy0, sy1)` из плиток.
4. Сделать горизонтальный проход для всех исходных строк полосы в полную ширину выхода.
5. Сделать вертикальный проход только для строк `[oy0, oy1)`.
6. Записать полученную полосу в выходной TIFF.

Горизонтальный проход по каждой исходной строке независим, поэтому значения временного буфера для нужных строк будут ровно такими же, как в `ImagingResampleInner`. Вертикальный проход использует те же коэффициенты и тот же порядок накопления. Это и даёт побитовую точность.

Важно: `precompute_coeffs` ограничивает `xmin/xmax` границами **всего изображения**, а не `box`. Поэтому при заданном `box` фильтр может читать пиксели за пределами `box`. Исходный прямоугольник надо строить по глобальным `bounds`, а не по `box`.

---

## 4. Предлагаемая архитектура

### 4.1. C-ядро

**A. Рефакторинг `src/libImaging/Resample.c`**

Добавить структуру и функции, не меняя арифметику существующего кода:

```c
typedef struct {
    int ksize;
    int *bounds;      /* 2 * out_size */
    INT32 *kk;        /* out_size * ksize, уже нормализованные */
    int out_size;
} ImagingResampleCoeffs;

ImagingResampleCoeffs *ImagingResampleCoeffsNew(
    int in_size, float in0, float in1, int out_size, int filter
);
void ImagingResampleCoeffsDelete(ImagingResampleCoeffs *coeffs);

void ImagingResampleHorizontal_8bpc_Precomputed(
    Imaging imOut, Imaging imIn, int offset,
    int ksize, int *bounds, INT32 *kk
);
void ImagingResampleVertical_8bpc_Precomputed(
    Imaging imOut, Imaging imIn, int offset,
    int ksize, int *bounds, INT32 *kk
);
```

Существующие `ImagingResampleHorizontal_8bpc` / `ImagingResampleVertical_8bpc` переписать так, чтобы они сначала вызывали `normalize_coeffs_8bpc`, а затем новую `*_Precomputed`-функцию. Это гарантирует, что старый и новый пути используют один и тот же код.

**B. Потоковый читатель плиток**

Новый файл `src/libImaging/TiffStream.c` (или расширение `TiffDecode.c`):

```c
typedef struct ImagingTiffReader ImagingTiffReader;

ImagingTiffReader *ImagingTiffReaderNew(
    int fp, const char *filename, uint32_t ifd, int *error
);
int ImagingTiffReaderReadRect(
    ImagingTiffReader *reader, Imaging dst,
    int x0, int y0, int x1, int y1
);
void ImagingTiffReaderDelete(ImagingTiffReader *reader);
```

Внутри:

- открыть TIFF через `TIFFFdOpen` / `TIFFClientOpen`, при необходимости `TIFFSetSubDirectory`;
- проверить поддерживаемый формат: tiled, 8-bit, 3 samples, `PHOTOMETRIC_RGB`, `PLANARCONFIG_CONTIG`, без extra samples;
- пройти по плиткам, пересекающим прямоугольник;
- для каждой плитки вызвать `TIFFReadTile`;
- скопировать пересекающуюся область в `dst`, используя тот же shuffler, что и `_decodeTile` (это важно для идентичности пикселей);
- корректно обработать padding у правого/нижнего края.

Для этого `_decodeTile` стоит разбить на переиспользуемый helper чтения одной плитки.

**C. Потоковый писатель TIFF**

В `src/encode.c` добавить энкодер `libtiff_stream`:

- вынести установку тегов из `PyImaging_LibTiffEncoderNew` в общий helper;
- новый конструктор `PyImaging_LibTiffStreamEncoderNew` принимает те же аргументы, но не требует `setimage`;
- `ImagingLibTiffEncodeRows()` принимает упакованные строки и вызывает `TIFFWriteScanline` для каждой;
- `cleanup` использует существующий `ImagingLibTiffEncodeCleanup`;
- поддержать `big_tiff=True` через режим `"w8"` (в новом потоковом пути; существующий `_save` не трогать).

Python-обёртка сможет делать:

```python
encoder = Image._getencoder("RGB", "libtiff_stream", args, encoderconfig)
for band in bands:
    encoder.encode(band.tobytes())
encoder.cleanup()
```

**D. C-сессия resize (рекомендуемый вариант)**

Чтобы не тащить коэффициенты и буферы через Python, добавить в `TiffStream.c` сессию:

```c
typedef struct ImagingTiffResizeSession ImagingTiffResizeSession;

ImagingTiffResizeSession *ImagingTiffResizeSessionNew(
    ImagingTiffReader *reader,
    int out_w, int out_h,
    float box[4],
    int filter,
    size_t memory_limit,
    int *error
);

Imaging *ImagingTiffResizeSessionNextBand(
    ImagingTiffResizeSession *session, int *error
);

void ImagingTiffResizeSessionDelete(ImagingTiffResizeSession *session);
```

Сессия хранит:

- глобальные `ImagingResampleCoeffs` для X и Y;
- выбранную высоту полосы;
- буферы источника, временный и выходной;
- текущую выходную строку.

`NextBand()` возвращает `Imaging` с очередной полосой или `NULL` в конце. Python-слой только пишет полосы в энкодер.

Экспонировать сессию и читатель в `_imaging.c` как capsule или лёгкий C-тип. Для управления временем жизни лучше тип, но capsule проще.

---

## 5. Python API

Добавить метод в `TiffImageFile` (`src/PIL/TiffImagePlugin.py`):

```python
class TiffImageFile(ImageFile.ImageFile):
    def resize_to_tiff(
        self,
        fp: StrOrBytesPath | IO[bytes],
        size: tuple[int, int],
        resample: int = Image.Resampling.LANCZOS,
        *,
        box: tuple[float, float, float, float] | None = None,
        memory_limit: int = 256 * 1024 * 1024,
        **encoderinfo: Any,
    ) -> None:
        ...
```

Семантика:

- `fp` — путь или файловый объект для результата;
- `size` — размер результата;
- `resample` — по умолчанию `LANCZOS`; допускаются фильтры, которые обрабатывает `ImagingResample` (`BOX`, `BILINEAR`, `HAMMING`, `BICUBIC`, `LANCZOS`);
- `box` — необязательная исходная область;
- `memory_limit` — приблизительный бюджет рабочих буферов в байтах;
- `**encoderinfo` — обычные параметры сохранения TIFF (`compression`, `dpi`, `icc_profile`, `big_tiff`, `tiffinfo`, ...).

Опционально можно добавить модульную функцию-обёртку:

```python
def resize_to_tiff(im, fp, size, resample=Image.Resampling.LANCZOS, *, box=None, memory_limit=..., **encoderinfo):
    if isinstance(im, TiffImageFile):
        return im.resize_to_tiff(...)
    im.resize(size, resample, box).save(fp, format="TIFF", **encoderinfo)
```

### Fallback

Метод должен уметь откатываться на существующий путь:

- если изображение уже загружено (`self._im is not None`) или файл закрыт;
- если TIFF не плиточный;
- если режим не `RGB`;
- если `planar_configuration != 1`;
- если есть `EXTRASAMPLES`;
- если orientation не `1`/`None`;
- если `resample == NEAREST`;
- если читатель не поддерживает формат/компрессию.

Fallback:

```python
self.resize(size, resample, box).save(fp, format="TIFF", **encoderinfo)
```

Но если `memory_limit` слишком мал даже для одной строки — не fallback, а `MemoryError`, иначе бюджет памяти будет нарушен незаметно.

---

## 6. Алгоритм по шагам

```text
1. Проверить вход:
   - tiled TIFF, 8-bit RGB, contig, no extrasamples, orientation 1;
   - self._im is None, self.fp доступен;
   - resample поддерживается;
   - box валиден.

2. Если integer box и size == (box[2]-box[0], box[3]-box[1]):
   - это случай ImagingCrop в _resize();
   - потоково скопировать прямоугольник box в выходной TIFF.

3. Иначе:
   - coeffs_h = precompute_coeffs(src_w, box[0], box[2], out_w, filter);
   - coeffs_v = precompute_coeffs(src_h, box[1], box[3], out_h, filter);
   - need_horizontal = out_w != src_w || box[0] || box[2] != src_w;
   - need_vertical   = out_h != src_h || box[1] || box[3] != src_h;
   - sx0 = min(bounds_h[2*x]);
   - sx1 = max(bounds_h[2*x] + bounds_h[2*x+1]);
   - выбрать band_h по memory_limit.

4. Для каждой выходной полосы [oy0, oy1):
   - sy0 = min(bounds_v[2*y]) для y in [oy0, oy1);
   - sy1 = max(bounds_v[2*y] + bounds_v[2*y+1]);
   - src = reader.read_rect(sx0, sy0, sx1, sy1);
   - если need_horizontal:
       temp = horizontal_resample(src, coeffs_h, sx0, out_w);
     иначе:
       temp = src;
   - если need_vertical:
       band = vertical_resample(temp, coeffs_v, sy0, oy0, oy1);
     иначе:
       band = temp;
   - writer.write_rows(band, oy0).

5. cleanup: закрыть reader, writer, освободить буферы.
```

Ключевые детали:

- `bounds` для полосы сдвигаются на `-sx0` / `-sy0`;
- `kk` передаётся со смещением `ox0 * ksize` / `oy0 * ksize`;
- `*_Precomputed`-функции не должны повторно нормализовать коэффициенты;
- порядок накопления и `clip8` остаются такими же, как в `ImagingResample`.

---

## 7. Бюджет памяти

Для полосы:

```text
src_bytes  = (sx1 - sx0) * (sy1 - sy0) * 4
temp_bytes = out_w * (sy1 - sy0) * 4
out_bytes  = out_w * (oy1 - oy0) * 4
tile_bytes = tile_w * tile_h * 4
total      = src_bytes + temp_bytes + out_bytes + tile_bytes
```

Выбор `band_h`:

- начать с разумного значения (например, 64 или 256 выходных строк);
- уменьшать, пока `total > memory_limit`;
- если даже `band_h = 1` не помещается — `MemoryError` с предложением увеличить лимит.

`memory_limit` — приблизительный: он покрывает собственные буферы конвейера, но libtiff может дополнительно выделять память под декомпрессию/компрессию. Это нужно явно задокументировать.

Для экстремально широких изображений (когда даже одна исходная строка не помещается) можно позже добавить 2D-тайлинг выхода. В первой версии достаточно горизонтальных полос.

---

## 8. Особые случаи точности

1. **Integer box + size == размеру box**  
   `_resize()` в `src/_imaging.c:1966` использует `ImagingCrop`, а не `ImagingResample`. Потоковый путь обязан повторить это: скопировать ровно `box`, без resample.

2. **`need_horizontal` / `need_vertical`**  
   Повторить логику `ImagingResampleInner`: если проход не нужен, не выполнять его. Это важно для случаев, когда меняется только одна размерность.

3. **`box` и фильтр за границей box**  
   `precompute_coeffs` ограничивает выборку границами всего изображения, а не `box`. Исходный прямоугольник должен быть объединением глобальных `bounds`, а не `box`.

4. **Края плиток**  
   Плитки в TIFF дополнены до полного размера. Копировать только валидную область изображения; padding не должен попадать в результат.

5. **Ориентация**  
   `TiffImageFile.load_end()` применяет `ImageOps.exif_transpose` (`src/PIL/TiffImagePlugin.py:1324`). Для orientation != 1 потоковый путь даст другой результат, поэтому — fallback.

6. **Alpha / 16-bit / planar / CMYK / YCbCr**  
   На первом этапе — fallback. Для RGBA `Image.resize` вообще конвертирует в `RGBa` (`src/PIL/Image.py:2296`), это отдельный путь.

7. **`reducing_gap`**  
   Не поддерживать в новом методе. Гарантия точности — для `reducing_gap=None`, то есть для обычного `Image.resize(size, resample, box)`.

8. **BigTIFF**  
   Читатель использует libtiff, поэтому BigTIFF читается автоматически. Для записи поддержать `big_tiff=True` через `"w8"` в новом потоковом энкодере.

---

## 9. План работ по этапам

### Этап 1. Рефакторинг Resample

Файлы:

- `src/libImaging/Resample.c`
- `src/libImaging/Imaging.h`

Работы:

- добавить `ImagingResampleCoeffs` и `*_Precomputed`-функции;
- переписать существующие 8bpc-функции через новые;
- убедиться, что `ImagingResample` даёт прежний результат (регрессионные тесты).

### Этап 2. Читатель и писатель TIFF

Файлы:

- `src/libImaging/TiffStream.c` (новый) или `src/libImaging/TiffDecode.c`
- `src/libImaging/TiffDecode.h`
- `src/encode.c`
- `src/_imaging.c`
- `setup.py` (`_LIB_IMAGING`)

Работы:

- `ImagingTiffReader` + `ReadRect`;
- `ImagingTiffResizeSession` + `NextBand`;
- `libtiff_stream` энкодер;
- экспорт в `_imaging.c`;
- поддержка BigTIFF-записи.

### Этап 3. Python API

Файлы:

- `src/PIL/TiffImagePlugin.py`

Работы:

- вынести сборку тегов из `_save()` в helper, принимающий `im`, `size`, `encoderinfo`;
- добавить `TiffImageFile.resize_to_tiff()`;
- реализовать проверки, fallback, выбор полосы, цикл записи;
- опционально добавить модульную обёртку.

### Этап 4. Тесты, документация, бенчмарк

Файлы:

- `Tests/test_file_tiff.py`
- `Tests/test_image_resample.py`
- `Tests/test_file_libtiff.py`
- `docs/reference/Image.rst` или `docs/handbook/image-file-formats.rst`
- `CHANGES.rst` / `docs/releasenotes/`
- опционально `Tests/benchmarks/bench_tiff_resize.py`

---

## 10. Тестирование

### 10.1. Точность

Использовать существующий `Tests/images/tiff_tiled_raw.tif` и сгенерированные плиточные TIFF с разными размерами плиток.

Для каждого случая:

```python
with Image.open(src) as im:
    reference = im.resize(size, Image.Resampling.LANCZOS, box)
    im.resize_to_tiff(out, size, Image.Resampling.LANCZOS, box=box, memory_limit=...)

with Image.open(out) as reloaded:
    assert_image_equal(reference, reloaded)
```

Обязательно `assert_image_equal`, а не `assert_image_similar`.

Покрыть:

- размеры плиток: 16, 32, 64, 128, 256, не-квадратные;
- размеры изображения, не кратные размеру плитки;
- выходные размеры, не кратные размеру плитки;
- нецелые коэффициенты масштабирования;
- `box` с целыми и нецелыми координатами;
- integer box + size == размеру box (случай `ImagingCrop`);
- изменение только ширины / только высоты / обеих размерностей;
- выход 1×1;
- краевые плитки.

### 10.2. Память

- Добавить в сессию поле `peak_buffer_bytes` (или debug-хук).
- Тест с маленьким `memory_limit` и большим синтетическим tiled TIFF:
  - проверить, что `peak_buffer_bytes <= memory_limit`;
  - проверить, что результат всё ещё точный.
- Тест, что слишком маленький лимит даёт `MemoryError`.

### 10.3. Fallback

- RGBA tiled TIFF;
- 16-bit tiled TIFF;
- planar tiled TIFF;
- orientation != 1;
- `NEAREST`;
- уже загруженное изображение;
- закрытый файл.

Проверить, что fallback даёт корректный результат или понятную ошибку.

### 10.4. Метаданные и BigTIFF

- `compression="tiff_lzw"`, `"tiff_adobe_deflate"`, `"raw"`;
- `dpi`, `icc_profile`, `tiffinfo`;
- `big_tiff=True`;
- чтение результата обратно и сравнение пикселей.

### 10.5. Регрессии

- Полный существующий набор тестов TIFF и resample.
- Убедиться, что `Image.resize`, `Image.save`, `TiffImageFile.load` не изменились.

### 10.6. Бенчмарк

Отдельный скрипт (не в CI по умолчанию):

- генерирует синтетический tiled TIFF большого размера;
- запускает `resize_to_tiff` с разными `memory_limit`;
- измеряет время и `ru_maxrss`;
- проверяет, что память не растёт пропорционально размеру источника.

---

## 11. Риски и меры

| Риск | Мера |
|---|---|
| Расхождение из-за вычисления коэффициентов в Python | Считать коэффициенты только в C через `precompute_coeffs` |
| Ошибки на границах плиток | Глобальные коэффициенты + исходный прямоугольник по объединению `bounds`, а не по плитке |
| Незаметное превышение памяти | Явный расчёт буферов, `peak_buffer_bytes`, `MemoryError` при невозможности уложиться |
| Повторное чтение плиток на стыках полос | Выбирать высоту полосы не меньше вертикальной поддержки фильтра; при необходимости — перенос перекрытия |
| Регрессии при рефакторинге `Resample.c` / `_save` | Новые функции + старые тесты; не менять арифметику |
| BigTIFF-запись | Открывать выходной TIFF в режиме `"w8"` при `big_tiff=True` |
| Orientation / alpha / 16-bit | Явный fallback, задокументировать границы гарантии |
| libtiff может выделять дополнительную память | Документировать, что `memory_limit` — приблизительный бюджет собственных буферов |

---

## 12. Открытые вопросы

1. **Имя и место API**: `TiffImageFile.resize_to_tiff` или модульная `TiffImagePlugin.resize_to_tiff`, или более общий `Image.Image.resize_to_file`?
2. **Значение `memory_limit` по умолчанию**: 256 MiB, или требовать явного указания?
3. **Выходной TIFF**: по умолчанию striped, или сразу поддержать `tile_size` для плиточного выхода?
4. **Поддерживаемые режимы на первом этапе**: только 8-bit RGB, или сразу добавить RGBA/16-bit/planar?
5. **`box`**: поддерживать сразу или ограничиться полным изображением?
6. **`reducing_gap`**: подтвердить, что в первой версии не поддерживается.
7. **Orientation != 1**: подтвердить fallback.
8. **Генерация тестовых tiled TIFF**: добавить маленький helper в тестах или тестовую зависимость `tifffile`?
9. **Нужна ли модульная обёртка** для не-TIFF изображений с fallback на `resize().save()`?