# Flutter — правила для агента

## Сначала смотри проект
- `pubspec.yaml` — SDK constraints, реальные пакеты. Стейт-менеджмент и навигацию определяй по проекту, не по вкусу.
- После `pubspec`: `flutter pub get`. Codegen (`freezed`, `json_serializable`, `injectable`, `riverpod_generator`…) → `dart run build_runner build --delete-conflicting-outputs`.
- Generated (`*.g.dart`, `*.freezed.dart`, `*.gr.dart`, `*.config.dart`) — никогда руками.

## Архитектура (дефолт — уточни под проект)
- Структура: feature-first (`lib/features/<name>/{data,domain,presentation}`) или слоями — следуй тому что есть.
- Не смешивай стейт-парадигмы: проект на bloc — пишешь bloc; на riverpod — riverpod.
- Бизнес-логика — вне виджетов (bloc/notifier/usecase); виджеты тонкие, `const` где можно, маленькие и композитные.
- Тема/строки/размеры — через ThemeData/l10n/константы проекта, без хардкода `Color(0xFF...)` и литералов в UI.

## Платформа
- `android/`/`ios/` нативные — не правь без необходимости; нужное — отдельно обоснуй.
- Разрешения, иконки, splash — через штатные конфиги/пакеты проекта.
- Каналы к нативу — только существующие method/event channels или обоснованный новый плагин.

## Проверки (до коммита)
- `dart format .` → `flutter analyze` (0 issues) → `flutter test`.
- Goldens/виджет-тесты — если в проекте есть инфраструктура, новые виджеты покрывай так же.
- Сборка под обе платформы, если правил платформенное — локально `flutter build` хотя бы одной.
