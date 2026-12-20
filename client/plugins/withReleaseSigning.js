const { withAppBuildGradle } = require("expo/config-plugins");
const fs = require("fs");
const path = require("path");

// настройка подписи выпускной сборки Android
// магазин Google Play не принимает сборки с отладочным ключом
// после установки приложения ключ подписи нельзя произвольно заменить
// изменения вносятся через плагин конфигурации: команда expo prebuild
// пересоздаёт каталог android/ и удаляет ручные изменения его файлов
//
// путь к хранилищу ключей и пароли находятся в файле
// client/release-signing.properties за пределами пересоздаваемого каталога
// файл исключён из системы контроля версий через .gitignore
// если файла нет, сохраняется отладочная подпись и выводится предупреждение
// такая сборка подходит для разработки, но не для публикации в магазине
module.exports = function withReleaseSigning(config) {
  return withAppBuildGradle(config, (cfg) => {
    const propsPath = path.join(cfg.modRequest.projectRoot, "release-signing.properties");
    if (!fs.existsSync(propsPath)) {
      console.warn(
        "[withReleaseSigning] client/release-signing.properties не найден — " +
          "release-сборка ПО-ПРЕЖНЕМУ подписывается debug-ключом (см. ~/vishco/PRE_RELEASE.md 1.1)."
      );
      return cfg;
    }

    const props = Object.fromEntries(
      fs
        .readFileSync(propsPath, "utf8")
        .split("\n")
        .map((line) => line.trim())
        .filter((line) => line && !line.startsWith("#"))
        .map((line) => {
          const eq = line.indexOf("=");
          return [line.slice(0, eq).trim(), line.slice(eq + 1).trim()];
        })
    );
    for (const key of ["RELEASE_STORE_FILE", "RELEASE_STORE_PASSWORD", "RELEASE_KEY_ALIAS", "RELEASE_KEY_PASSWORD"]) {
      if (!props[key]) throw new Error(`[withReleaseSigning] release-signing.properties: отсутствует ${key}`);
    }

    // абсолютный путь: android/ (где живёт build.gradle, который это
    // читает) сам находится ВНУТРИ client/ и пересоздаётся prebuild'ом —
    // storeFile должен указывать на keystore независимо от того, откуда
    // gradle его резолвит
    const storeFileAbs = path.isAbsolute(props.RELEASE_STORE_FILE)
      ? props.RELEASE_STORE_FILE
      : path.join(cfg.modRequest.projectRoot, props.RELEASE_STORE_FILE);
    if (!fs.existsSync(storeFileAbs)) {
      throw new Error(`[withReleaseSigning] keystore не найден: ${storeFileAbs}`);
    }

    let src = cfg.modResults.contents;
    if (!src.includes("signingConfigs.release")) {
      src = src.replace(
        /(signingConfigs\s*\{)/,
        `$1
        release {
            storeFile file(${JSON.stringify(storeFileAbs)})
            storePassword ${JSON.stringify(props.RELEASE_STORE_PASSWORD)}
            keyAlias ${JSON.stringify(props.RELEASE_KEY_ALIAS)}
            keyPassword ${JSON.stringify(props.RELEASE_KEY_PASSWORD)}
        }`
      );
      // якорь — уникальный комментарий шаблона RN прямо перед строкой,
      // которую меняем (см. android/app/build.gradle), а НЕ "release {" —
      // после вставки блока signingConfigs.release ВЫШЕ в этом же файле
      // "release {" перестаёт быть уникальным: первым в файле становится
      // release { ... } из signingConfigs (только что вставленный), и
      // .replace() без /g берёт первое совпадение — искал бы
      // buildTypes.release, а находил бы signingConfigs.release (было
      // проверено, реально произошло: debug и release поменялись местами)
      src = src.replace(
        /(\/\/ see https:\/\/reactnative\.dev\/docs\/signed-apk-android\.\s*\n\s*)signingConfig signingConfigs\.debug/,
        `$1signingConfig signingConfigs.release`
      );
    }

    cfg.modResults.contents = src;
    return cfg;
  });
};
