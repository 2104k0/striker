# Инженерный план: потоковый LANCZOS-resize плиточных TIFF с бюджетом памяти

## 1. Цель и ограничения

Добавить в Pillow опциональный конвейер:

- вход — tiled TIFF (в идеале также striped), в т.ч. гигапиксельный;
- операция — уменьшение фильтром `Image.Resampling.LANCZOS`;
- выход — TIFF (tiled или striped, с сжатием и BigTIFF);
- пиковое потребление RAM ограничено параметром `memory_limit`;
- для 8-битного RGB результат **побитово равен** `Image.resize(size, LANCZOS)` на целом изображении, включая границы плиток;
- существующие `Image.resize`, `Image.save`, `TiffImageFile.load` и публичное поведение не меняются.

Ключевое ограничение: нельзя реализовать это как «нарезать вход на регионы и вызвать `region.resize(...)` с локальным `box`». В текущем `Tests/test_image_resample.py:485` (`resize_tiled`) используется именно такой подход, поэтому там сравнение идёт через `assert_image_similar`, а не на равенство: локальный `box` даёт чуть другие float-коэффициенты.

## 2. Ключевая идея точного совпадения

В `src/libImaging/Resample.c:181` (`precompute_coeffs`) коэффициенты зависят от:

- глобального `inSize`;
- глобальных `in0`, `in1`;
- глобального `outSize`;
- глобального индекса выходного пикселя `xx`.

Поэтому для выходной плитки `[ox0, ox1)` нужно вычислять коэффициенты не по локальному box, а по **глобальным** параметрам, но только для диапазона `xx ∈ [ox0, ox1)`. Тогда каждый коэффициент совпадает с коэффициентом полноразмерного `Image.resize`.

Схема:

1. Глобальный масштаб: `s = (box[2] - box[0]) / out_w`.
2. Центр для глобального выходного индекса `gx`: `c = box[0] + (gx + 0.5) * s`.
3. Для плитки считаем коэффициенты для `gx` из её диапазона, используя глобальные `out_w` и `s`.
4. Входной регион берём с запасом:
   `halo = ceil(3 * max(s, 1)) + 1`,
   `ix0 = max(0, floor(ox0 * s) - halo)`,
   `ix1 = min(in_w, ceil(ox1 * s) + halo)`.
5. В C-ресемплере глобальные bounds переводятся в локальные вычитанием `ix0/iy0`.

Это даёт точное совпадение и для downscale, и для upscale, и на краях изображения.

## 3. Архитектура

Гибридная: тяжёлая работа в C, оркестрация и бюджет памяти в Python.

### C-часть

1. **Региональный ресемплер** в `src/libImaging/Resample.c`:
   - рефакторинг `precompute_coeffs` с параметрами `out_start`, `out_count`;
   - новая функция `ImagingResampleRegion(...)`, принимающая:
     - регион `Imaging imIn`;
     - глобальное начало региона `(in_x0, in_y0)`;
     - размер выходной плитки `(tile_w, tile_h)`;
     - глобальное начало выходной плитки `(out_x0, out_y0)`;
     - глобальный размер выхода `(out_w, out_h)`;
     - глобальный `box[4]`;
     - фильтр.
   - внутри — те же два прохода, что в `ImagingResampleInner` (`src/libImaging/Resample.c:707`), но коэффициенты считаются по глобальным координатам, а чтение идёт из региона.
   - экспорт в `Imaging.h` и метод ядра в `src/_imaging.c` (рядом с `_resize`, `src/_imaging.c:1924`).

2. **Региональный декодер TIFF** в `src/libImaging/TiffDecode.c`:
   - новый decoder name, например `"libtiff_region"`, чтобы не менять контракт существующего `"libtiff"`;
   - аргументы: `(rawmode, compression, fp, ifd, x0, y0, x1, y1)`;
   - `_decodeTile` (`TiffDecode.c:378`), `_decodeStrip` (`TiffDecode.c:484`) и `_decodeAsRGBA` (`TiffDecode.c:266`) адаптируются так, чтобы:
     - читать только пересекающиеся с регионом тайлы/стрипы;
     - писать в локальные координаты региона;
     - для частичного тайла распаковывать строку во временный буфер и копировать нужные колонки (это сохраняет корректность для planar separate и упакованных форматов);
   - существующий путь с origin `(0,0)` остаётся без изменений;
   - регистрация конструктора в `src/decode.c` рядом с `PyImaging_LibTiffDecoderNew` (`src/decode.c:469`).

3. **Потоковый TIFF-writer**:
   - новый C-тип (например, в `src/encode.c` или отдельном `src/libImaging/TiffWrite.c`);
   - API:
     - `tiff_writer_new(filename/fd, mode, rawmode, width, height, tile_w, tile_h, bigtiff, tags, types)`;
     - `write_tile(im, x, y)`;
     - `write_band(im, y)` для striped-выхода;
     - `close()`.
   - внутри:
     - `TIFFOpen`/`TIFFFdOpen` с режимом `"w8"` для BigTIFF и `"w"` для обычного;
     - установка тегов через уже существующую логику из `PyImaging_LibTiffEncoderNew` (`src/encode.c:633`), вынесенную в общий helper;
     - упаковка через существующие packer'ы Pillow;
     - `TIFFWriteTile` для tiled-выхода и `TIFFWriteScanline` для striped;
     - edge-тайлы дополняются нулями до полного размера тайла.
   - текущий libtiff-энкодер BigTIFF не умеет (`ImagingLibTiffEncodeInit` использует `"w"`), поэтому новый writer нужен отдельно.

### Python-часть

В `src/PIL/TiffImagePlugin.py`:

- `TiffImageFile._load_region(box)` — читает регион через `"libtiff_region"`, не вызывая `self.load()`;
- `TiffImageFile.resize_to_tiff(...)` — основной метод;
- модульная функция `resize_tiff(src, dst, size, ...)` — удобная обёртка, сама открывает/закрывает вход;
- helper выбора геометрии `_choose_tile_size(...)`;
- helper итерации выходных плиток;
- helper подготовки выходного IFD — вынести общую часть из `_save` (`TiffImagePlugin.py:1695`), чтобы не дублировать теги, compression, dpi, ICC, `tiffinfo`, `big_tiff`.

## 4. Публичный API

Рекомендуемый вариант — добавить новый метод, не трогая существующие:

```python
im.resize_to_tiff(
    "out.tif",
    size=(w, h),
    resample=Image.Resampling.LANCZOS,
    memory_limit=512 * 1024 * 1024,
    tile_size=(512, 512),          # None => striped или авто
    compression="tiff_adobe_deflate",
    big_tiff=None,                 # None => авто по размеру
    **save_kwargs,                 # tiffinfo, dpi, icc_profile, quality...
)
```

Плюс модульная функция:

```python
TiffImagePlugin.resize_tiff("in.tif", "out.tif", (w, h), memory_limit=...)
```

Ограничения первой версии:

- `resample` — только `LANCZOS`;
- `box` — только полное изображение (`None`);
- `reducing_gap` не поддерживается; гарантируется совпадение с `Image.resize(..., reducing_gap=None)`;
- точное совпадение гарантируется для 8-битного RGB; RGBA/16-bit/другие режимы — либо отдельно, либо явный `ValueError`;
- non-standard EXIF orientation — явный `ValueError` (иначе не совпадёт с `Image.resize`, который делает `exif_transpose` в `load_end`);
- требуется libtiff; без него — понятная ошибка. Существующий API без libtiff продолжает работать.

## 5. Алгоритм конвейера

1. Валидация входа: TIFF, режим, размер, `memory_limit`, `tile_size`, compression.
2. Вычисление `scale_x = in_w / out_w`, `scale_y = in_h / out_h`.
3. Выбор геометрии:
   - если задан `tile_size` — используем его (для tiled-выхода кратно 16);
   - иначе стартуем с дефолта (например, 512×512) и уменьшаем, пока оценка памяти не влезет в `memory_limit`;
   - если не влезает даже 1×1 — `ValueError` с рекомендацией увеличить бюджет.
4. Оценка памяти:
   ```
   M ≈ (region_w*region_h + tile_w*region_h + tile_w*tile_h
        + in_tile_w*in_tile_h + out_tile_w*out_tile_h) * bpp
       + (tile_w*ksize_h + tile_h*ksize_v) * sizeof(double)
   ```
   плюс запас 20–30% на аллокатор и libtiff.
5. Открытие writer'а с подготовленным IFD.
6. Цикл по выходным плиткам:
   - вычислить входной регион с halo;
   - `_load_region(...)`;
   - `ImagingResampleRegion(...)`;
   - `writer.write_tile(...)` или `writer.write_band(...)`.
7. `writer.close()` в `finally`.
8. Для striped-выхода обрабатывать полосы на всю ширину; для tiled-выхода — 2D-плитки.

## 6. Изменения по файлам

- `src/libImaging/Resample.c` — `precompute_coeffs` с диапазоном, `ImagingResampleRegion`.
- `src/libImaging/TiffDecode.c` / `TiffDecode.h` — региональное чтение тайлов/стрипов, origin offsets.
- `src/decode.c` — конструктор `"libtiff_region"`.
- `src/encode.c` / новый `TiffWrite.c` — потоковый writer, общий helper установки тегов.
- `src/_imaging.c` — экспорт `resize_region` и `tiff_writer`.
- `src/PIL/TiffImagePlugin.py` — `_load_region`, `resize_to_tiff`, `resize_tiff`, helpers, рефакторинг подготовки IFD.
- `docs/handbook/image-file-formats.rst` — документация API, бюджета, ограничений.
- `CHANGES.rst` — запись об изменении.
- `Tests/test_file_tiff.py` или новый `Tests/test_tiff_resize.py` — тесты.

## 7. Краевые случаи

- Размеры, не кратные размеру тайла; последние неполные тайлы.
- Изображение меньше одного тайла.
- Нецелые масштабы (2.3, 3.7, 10.1).
- Границы изображения и границы тайлов.
- Tiled и striped вход; contig и planar separate.
- Raw, LZW, Deflate, JPEG/YCbCr вход.
- Tiled и striped выход; raw, LZW, Deflate, JPEG; BigTIFF.
- `scale == 1` — не ресемплировать, а копировать (иначе LANCZOS с halo даст другой результат).
- EXIF orientation ≠ 1 — отклонять в первой версии.
- `reducing_gap` — отклонять/игнорировать с документацией.
- Вход/выход `BytesIO` — либо через временный файл, либо явно требовать path/fd для memory-bounded режима.

## 8. Тестирование

1. **Точность ресемплера**: случайные изображения, разные масштабы и плитки; сравнение `ImagingResampleRegion` с `ImagingResample` на целом изображении через `assert_image_equal`.
2. **Точность декодера**: регион vs `crop` из полностью загруженного изображения для tiled/striped, contig/planar, raw/LZW/Deflate/JPEG.
3. **End-to-end**: tiled TIFF → `resize_to_tiff` → открыть результат → `assert_image_equal` с `Image.resize` на целом изображении. Обязательно включать границы тайлов и нецелые масштабы.
4. **Память**: маленький `memory_limit` + синтетический большой tiled TIFF; проверка, что конвейер завершается и результат корректен; unit-тест на `_choose_tile_size`, что оценка ≤ лимита.
5. **Writer**: tiled/striped, edge-тайлы, compression, BigTIFF, повторное открытие.
6. **Регрессия**: полный существующий набор тестов TIFF/resize; убедиться, что `Image.resize` и `Image.save` не изменились.
7. **Синтетические входы**: helper, создающий tiled TIFF с известным паттерном без загрузки всего изображения (для ранних тестов — вручную raw; позже — через новый writer).

## 9. Этапы реализации

1. **Прототип точности**: C-функция `ImagingResampleRegion` + unit-тесты на равенство с `ImagingResample`.
2. **Региональный декодер**: `"libtiff_region"` + тесты регион vs crop.
3. **Потоковый writer**: tiled/striped, compression, BigTIFF + тесты.
4. **Python-оркестрация**: `_load_region`, `resize_to_tiff`, бюджет, IFD.
5. **End-to-end тесты и документация**.
6. **Оптимизация**: GIL release вокруг libtiff, переиспользование TIFF-handle, бенчмарки памяти/скорости.

## 10. Риски и компромиссы

- **Точность**: главный риск — вычисление коэффициентов по локальным координатам. Решается только глобальными коэффициентами в C.
- **Память**: оценка приблизительная; нужен запас и тесты. libtiff имеет внутренние буферы и tile cache.
- **Производительность**: 2D-регионы могут читать лишние тайлы; для узких плиток лучше full-width bands, если бюджет позволяет.
- **Совместимость**: рефакторинг `_save` и `encode.c` должен сохранить поведение; нужен полный прогон тестов.
- **libtiff**: новая функция требует libtiff; это осознанное ограничение, существующий API не страдает.
- **Ориентация/режимы**: в первой версии лучше явно отклонять неподдерживаемое, чем молча давать неверный результат.

## 11. Открытые вопросы

1. API: только метод `TiffImageFile.resize_to_tiff`, только модульная функция `resize_tiff`, или оба варианта?
2. Выход по умолчанию: tiled (например, 512×512) или striped?
3. Допустимо ли требовать libtiff для нового конвейера?
4. Нужны ли RGBA/16-bit/другие режимы в первой версии, или ограничиться 8-битным RGB?
5. Поддерживать ли EXIF orientation сразу или отклонять в первой версии?

Код не изменялся — это только план.