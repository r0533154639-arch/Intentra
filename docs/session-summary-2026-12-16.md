# סיכום מלא להעברה לכלי AI — Intentra

## מצב נוכחי בקצרה

הצטברו בפרויקט שינויים עבור מתקין Windows, הגירת נתוני משתמש, הגנת הורדת מודלים, עדכונים חתומים ומנגנון rollback. בבדיקת המוכנות האחרונה **לא נבנה מתקין חדש, לא הותקנו תוכנות, לא בוצעה התקנה או הסרה, ולא נעשה שינוי בקבצים**.

הפרויקט **אינו מוכן כרגע לבדיקה חיצונית מבוקרת**: חסרה תצורת חתימה ו-build לייצור, Inno Setup 6 אינו זמין, נמצאו חולשות מדווחות בתלויות JavaScript, ויש בדיקות שנכשלו או לא ניתן היה להריץ.

## מה מומש בשלבים הקודמים

### מתקין והגירת נתוני משתמש

- נוצרה תשתית PyInstaller ומתקין Inno Setup, כולל [build-windows-installer.ps1](../build-windows-installer.ps1), [Intentra.spec](../desktop/Intentra.spec) ו-[Intentra.iss](../installer/Intentra.iss).
- נוספה הגירה מ-`%USERPROFILE%\.intentra\` אל `%LOCALAPPDATA%\Intentra\`.
- ההגירה משתמשת ב-SQLite backup API, staging ונעילה למניעת התנגשויות. היא משמרת את ספריית המקור, לא מחליפה מסד יעד תקין, מעתיקה קבצים בלי לדרוס קיימים ומאפשרת המשך לאחר הפרעה.
- נוספו בדיקות להגירת מסד, הגדרות וזהות מכשיר קיימת. הן רצות בתיקיות זמניות; לא בוצעה בדיקה מול נתוני המשתמש האמיתיים.

### הגנת הורדת מודלים

- ב-[download_models.py](../desktop/scripts/download_models.py) הוגדרו כתובות Google Storage עם generation קבוע ו-hash צפוי לכל מודל.
- המודל יורד לקובץ זמני ייחודי; נבדקים hash, גודל ושלמות ההורדה לפני החלפה אטומית. כשל או redirect לא צפוי משמרים את המודל הקיים ומנקים את הקובץ הזמני.
- בדיקות המודלים עברו; הן גם השוו hashes בין קובצי המודלים המקוריים למודלים הקיימים בחבילת `dist`.

### עדכונים וחתימות

- נוספה תבנית manifest קנונית ודטרמיניסטית שנחתמת ב-Ed25519. היישום ב-[update_service.py — desktop](../desktop/src/services/update_service.py) מאמת חתימה לפני הסתמכות על פרטי manifest, וכן בודק ערוץ, מזהה אפליקציה, גרסה, URL, שם קובץ, hash וגודל חבילה.
- נוספו הגנות נגד downgrade, path traversal, redirects לא צפויים וערבוב ערוצים.
- נוספה הפרדה בין ערוצי `stable` ו-`test`. בדיקות משתמשות במפתחות בדיקה בלבד.
- תהליך ניהול המפתחות מתועד ב-[updates.md](updates.md) וב-[generate_update_keys.py](../server/scripts/generate_update_keys.py): מפתח פרטי מוצפן אמור להיות מחוץ למאגר, לא להידרס ולא להיכלל בבנייה. `.gitignore` מתעלם מ-`*.private.pem`.
- **לא נוצרו מפתחות ייצור, לא הוטמעו סודות ולא הוגדרה תצורת חתימת ייצור.**

### עדכון אוטומטי ו-rollback

- נוספו גילוי עדכונים ברקע, בדיקת עדכונים מחזורית, הודעה ואישור משתמש, הורדה זמנית ואימות לפני מסירת המתקין.
- נוספו [update_recovery.py](../desktop/src/services/update_recovery.py) ו-[update_launcher.py](../desktop/src/update_launcher.py) לניהול גרסאות, בדיקת בריאות, rollback והתאוששות מהפרעה. מצב rollback נשמר תחת `%LOCALAPPDATA%\Intentra\updates\rollback-state.json`; נתוני משתמש וזהות מכשיר אינם יעד ל-rollback.
- תיעוד נוסף נמצא ב-[desktop-packaging.md](desktop-packaging.md).
- בדיקות ה-rollback עברו בבידוד; לא בוצעה התקנה אמיתית או בדיקת בריאות של יישום מותקן ב-Windows נקי.

## בדיקת מוכנות אחרונה

### סביבה ובנייה

- Python: ‏3.12.10, ‏64-bit.
- PyInstaller: ‏6.22.3 זמין. תלויות כגון PySide6, OpenCV, MediaPipe, NumPy, pywin32 ו-cryptography זמינות.
- Inno Setup 6 ו-`ISCC.exe` **לא נמצאו**.
- נותרו כ-5.19 GiB פנויים; זה מעל סף 4 GiB שבסקריפט, אך לא בוצעה בנייה.
- סקריפט הבנייה מחייב `INTENTRA_API_BASE_URL` ו-public key תקף לערוץ הנבחר. משתני הסביבה האלה לא הוגדרו. בקובץ המקומי `desktop\build\intentra.env` נמצאה כתובת HTTPS, אך לא אומת שזו כתובת הייצור, והמפתח הציבורי שם אינו תקף. הסקריפט דורש את הגדרות הבנייה בסביבה או כפרמטרים.
- לא נמצאו מפתחות פרטיים במיקום המקומי המתועד שנבדק, ומשתני סיסמאות החתימה לא הוגדרו. ייתכן שמפתח מנוהל במערכת חיצונית שלא נבדקה.
- לא הורץ [build-windows-installer.ps1](../build-windows-installer.ps1): תצורת ייצור/חתימה חסרה, Inno Setup חסר, והסקריפט עשוי להתקין או לשנות תלויות בסביבה.
- נמצא מתקין קיים ב-[Intentra-Setup.exe](../dist/installer/Intentra-Setup.exe): **121,710,431 בתים** (כ-116.1 MiB), שינוי אחרון 2026-12-16 16:14. הוא לא נבנה או אומת בבדיקה האחרונה, ולכן אין להתייחס אליו כמתקין שחרור מאושר.
- `dist\Intentra\Intentra.exe` קיים; `dist\IntentraLauncher.exe` חסר. שני מודלי MediaPipe נמצאו בתיקיית `_internal\models` וה-hashes שלהם תואמים לקובצי המקור.

### בדיקות והרצות

- סוויטת desktop מלאה: **70 עברו, 1 נכשל**. הכשל הוא `test_two_short_pinches_produce_one_double_click` ב-[test_gesture_detector.py](../desktop/tests/test_gesture_detector.py): ציפה ל-`DOUBLE_CLICK` אך התקבלו אפס פעולות. הופיעו גם שתי אזהרות deprecation של protobuf.
- בדיקות ממוקדות לעדכונים, חתימות, מודלים, rollback, הגירה ושימור נתונים: **62 עברו**, עם אותן שתי אזהרות.
- סוויטת השרת לא הושלמה: איסוף [test_update_manifest.py](../server/tests/test_update_manifest.py) נכשל עם `ModuleNotFoundError: No module named app.paths`; נראה שיש התנגשות בין חבילות `app` של השרת וה-desktop.
- בדיקות API של השרת: **5 נכשלו** כי MongoDB לא פעל ב-`localhost:27017`. קובץ fixture מכוון ל-`intentra_test`; לא נעשתה פנייה לשרת ייצור.
- `npm run build` עבר.
- `npm audit` דיווח על **4 חולשות: 2 moderate ו-2 high**. בין היתר: `esbuild` עד `0.24.2` ו-`vite` עד `6.4.3`; וכן בעיות ב-`react-router`, לרבות open redirect, constructor injection ב-SSR ו-ReDoS. הגרסאות המקומיות כוללות Vite ‏5.4.21 ו-React Router DOM ‏6.30.6. תיקון אוטומטי שהוצע דורש שדרוגי major; **לא בוצע שדרוג**.
- `npm audit` רגיל נכשל תחילה עם שגיאת package tree; ניסיון `--package-lock-only` הצליח לזהות את ההתראות.
- `pip-audit`, Bandit ו-Semgrep לא היו מותקנים; לא הותקנו כלים.
- `pip check` נכשל: בסביבת desktop יש רכיבי PySide6 בגרסאות 6.8 ו-6.12; בסביבת השרת `python-jose 3.4.0` דורש `pyasn1 <0.5.0`, אך מותקן `0.6.5`.
- ניתוח תחביר עבר ל-76 קובצי Python, לשני מפרטי PyInstaller ולסקריפט PowerShell.
- `git diff --check` עבר.
- `npm audit` היה הפעולה היחידה שפנתה לשירות חיצוני — מאגר advisories ציבורי של npm. לא פניתי למערכות ייצור, לא פרסמתי דבר ולא שיניתי הגדרות אבטחה של Windows.

## סטטוס אבטחה

- סקירת קוד המקור הקודמת לא אישרה חולשה ודאית; היא סימנה שני סיכונים אפשריים: תלויות בנייה לא נעולות, ואפשרות שתצורת runtime תפנה ל-API ב-HTTP ותשלח `X-Device-Key` ללא TLS. לא הוכח שהאפשרויות האלה מתקיימות בפריסה.
- בדיקת התלויות הנוכחית הוסיפה ממצאים מדווחים של npm ברמת HIGH/MODERATE. הם **לא תוקנו**.
- לא בוצעו בדיקות התקפה, בדיקות רשת מול ייצור או בדיקות התקנה/הסרה.
- אין אישור שה-API, TLS, CORS, MongoDB, הרשאות סודות, אירוח עדכונים או תצורת מפתחות ייצור מוגדרים נכון.

## מצב Git

ה-worktree כבר הכיל את השינויים הבאים בתחילת בדיקת המוכנות; אותו מצב נשמר בסופה. לא שיניתי אותם בבדיקת המוכנות.

**Modified:**

- [`.gitignore`](../.gitignore), [`README.md`](../README.md)
- [download_models.py](../desktop/scripts/download_models.py)
- [application.py](../desktop/src/app/application.py), [configuration.py](../desktop/src/app/configuration.py), [main.py](../desktop/src/main.py)
- [update_service.py — desktop](../desktop/src/services/update_service.py), [settings_cache.py](../desktop/src/storage/settings_cache.py), [main_window.py](../desktop/src/ui/main_window.py), [models.py](../desktop/src/vision/models.py)
- [updates.md](updates.md)
- [updates.py](../server/app/api/routes/updates.py), [config.py](../server/app/core/config.py), [update_service.py — server](../server/app/services/update_service.py)
- [server requirements](../server/requirements.txt), [generate_update_keys.py](../server/scripts/generate_update_keys.py), [publish_release.py](../server/scripts/publish_release.py)
- [DashboardPage.tsx](../web/src/pages/DashboardPage.tsx)

**Untracked:**

- [build-windows-installer.ps1](../build-windows-installer.ps1), [build/](../build/)
- [Intentra.spec](../desktop/Intentra.spec), [IntentraLauncher.spec](../desktop/IntentraLauncher.spec), [desktop/build/](../desktop/build/)
- [paths.py](../desktop/src/app/paths.py), [update_recovery.py](../desktop/src/services/update_recovery.py), [version.py](../desktop/src/services/version.py), [user_data_migration.py](../desktop/src/storage/user_data_migration.py), [update_launcher.py](../desktop/src/update_launcher.py)
- [test_download_models.py](../desktop/tests/test_download_models.py), [test_update_launcher.py](../desktop/tests/test_update_launcher.py), [test_update_recovery.py](../desktop/tests/test_update_recovery.py), [test_update_service.py](../desktop/tests/test_update_service.py), [test_update_workflow.py](../desktop/tests/test_update_workflow.py), [test_user_data_migration.py](../desktop/tests/test_user_data_migration.py)
- [desktop-packaging.md](desktop-packaging.md), [installer/](../installer/)
- [.gcloudignore](../server/.gcloudignore), [test_update_manifest.py](../server/tests/test_update_manifest.py)
- [Dockerfile.prod](../web/Dockerfile.prod), [cloudbuild.yaml](../web/cloudbuild.yaml), [nginx.conf](../web/nginx.conf)

## צעדים שעדיין נדרשים לפני בדיקה חיצונית

1. לטפל בהתראות npm בעדכוני גרסאות מבוקרים, בלי `npm audit fix --force` עיוור.
2. ליישב את אי-התאמות התלויות Python בסביבת בנייה נקייה.
3. לתקן/לבודד את ייבוא `app.paths` בבדיקת השרת, ולהפעיל בדיקות API מול MongoDB בדיקה מקומי ומבודד.
4. לברר את כשל double-click.
5. להגדיר API ייצור ו-public key תקף בערוץ המתאים דרך סביבת build מאובטחת; לנהל private key וסיסמאות מחוץ למאגר. אין לשלוח private key בצ'אט.
6. להתקין Inno Setup 6 ולהפיק build חדש רק לאחר השלמת ההגדרות.
7. לבצע התקנה, עדכון, rollback והסרה ב-Windows נקי ונפרד, ולאמת שימור נתונים. לא לבדוק פעולות הרסניות על התקנת Intentra האמיתית.

---

# חקירת npm אבטחתית — read-only

## סיכום בדיקת npm — ללא שינויים בקבצים

### תצורה וגרסאות שנמצאו

ב-`web/` נמצא זוג manifest/lockfile אחד: [package.json](../web/package.json) ו-[package-lock.json](../web/package-lock.json). לא נמצאו workspace-level manifests או lockfiles נוספים.

גרסאות ה-lockfile וההתקנה תואמות, ו-`npm ls esbuild vite react-router react-router-dom --all` הסתיים בהצלחה:

- `vite@5.4.21` — תלות ישירה מסוג `devDependency`.
- `esbuild@0.21.5` — תלות פיתוח טרנזיטיבית של Vite; הטווח של Vite הוא `^0.21.3`.
- `react-router-dom@6.30.6` — תלות ישירה של היישום.
- `react-router@6.30.6` — תלות טרנזיטיבית של `react-router-dom`.

ה-lockfile הוא גרסה 3, והגרסאות והטווחים בתלות השורש תואמים ל-`package.json`. לא נמצאה ראיה עצמאית לכך שה-lockfile פגום.

### Audit ופרטי advisories

לא הצלחתי להפיק הפעם פלט JSON מלא מ-`npm audit`: דרך PowerShell התקבלה שגיאת `Unknown command: "pm"`; בקריאה הישירה ל-`npm.cmd audit --json --package-lock-only` התקבלה שגיאת HTTP 400 מה-endpoint הישן `/-/npm/v1/security/audits/quick`, יחד עם הודעה שה-endpoint יוצא משימוש. לכן לא ניתן לאמת מחדש את ספירת npm דרך אותו endpoint. הפרטים להלן אומתו מול GitHub Advisory Database ונתוני הגרסאות הרשמיים ב-npm Registry. תוצאת ה-audit הקודמת דיווחה על **4 חבילות מושפעות: 2 HIGH ו-2 MODERATE**.

| Package | Installed version | Vulnerability | Recommended version | Upgrade type | Breaking risk |
|---|---:|---|---|---|---|
| `esbuild` — טרנזיטיבי דרך Vite | 0.21.5 | [GHSA-67mh-4wv8-2f99](https://github.com/advisories/GHSA-67mh-4wv8-2f99): אתר זדוני עשוי לשלוח בקשות לשרת הפיתוח ולקרוא את התשובות; מושפע עד 0.24.2 | `>=0.25.0`, באמצעות [Vite 6.4.4](https://registry.npmjs.org/vite/6.4.4) ומעלה | מעבר Vite מ-5 ל-6; לא מומלץ לכפות override ל-esbuild בלבד | בינוני; תשתית build/dev בלבד, אך שרת הפיתוח מאזין לכל הממשקים |
| `vite` — תלות פיתוח ישירה | 5.4.21 | Audit דיווח על Vite עד 6.4.3 בגלל תלות ב-esbuild פגיע; Vite 6.4.4 מצהיר על `esbuild ^0.25.0` | `6.4.4` לפחות | Major: ‏5 → 6. גרסת Vite 5.4.22 לא נמצאה ב-Registry | נמוך–בינוני: `@vitejs/plugin-react@4.7.0` תומך בטווח Vite הכולל v6; עדיין נדרשות בדיקות build ותצורה |
| `react-router` — טרנזיטיבי דרך `react-router-dom` | 6.30.6 | [GHSA-wrjc-x8rr-h8h6](https://github.com/advisories/GHSA-wrjc-x8rr-h8h6): open redirect עם נתיב המכיל backslash, עד `<7.18.0`; [GHSA-337j-9hxr-rhxg](https://github.com/advisories/GHSA-337j-9hxr-rhxg): constructor injection בהידרציית SSR, עד `<7.18.0`; [GHSA-7m2v-44vx-v55w](https://github.com/advisories/GHSA-7m2v-44vx-v55w): עקיפת נרמול redirect עם tab, עד `<7.18.3`; [GHSA-x8j4-g9rr-8j87](https://github.com/advisories/GHSA-x8j4-g9rr-8j87): ReDoS ב-route matching, עד `<7.18.3` | `7.18.3` לפחות כדי לכסות את כל ה-advisories האלה | Major: ‏6 → 7 | בינוני; ה-API המשמש כרגע נשאר זמין, אך שינוי major מחייב בדיקות |
| `react-router-dom` — תלות ישירה | 6.30.6 | אותה חשיפה טרנזיטיבית ל-`react-router`; npm סופר גם את החבילה הישירה כ-node מושפע | `7.18.3` לפחות; גרסה זו תלויה ב-`react-router@7.18.3` | Major: ‏6 → 7 | בינוני; ייתכן מעבר חלק עבור שימוש Declarative הקיים, אך אין להניח זאת ללא בדיקות |

הטווחים וההשפעות אומתו מול ה-advisories הרשמיים: esbuild, [open redirect דרך backslash](https://github.com/advisories/GHSA-wrjc-x8rr-h8h6), [constructor injection ב-SSR](https://github.com/advisories/GHSA-337j-9hxr-rhxg), [redirect עם tab](https://github.com/advisories/GHSA-7m2v-44vx-v55w) ו-[ReDoS](https://github.com/advisories/GHSA-x8j4-g9rr-8j87).

### רלוונטיות ל-Intentra

**Vite ו-esbuild:** ב-[vite.config.ts](../web/vite.config.ts) וגם בסקריפט `dev` ב-[package.json](../web/package.json) השרת מוגדר להאזין ב-`0.0.0.0`. לכן, בזמן הרצת שרת הפיתוח, חולשת esbuild רלוונטית לסביבת המפתחים: אתר זדוני עשוי לנסות לקרוא תוכן שמוגש על ידו. Vite ו-esbuild הן תלויות פיתוח; הסיכון הזה אינו חשיפה של שרת esbuild בתוך ה-build הסטטי של הייצור.

**React Router:** היישום משתמש ב-`BrowserRouter`, ב-`Routes`/`Route`, ב-`Link`/`NavLink`, וב-`useNavigate('/')`; השימושים שנמצאו מעבירים נתיבים קבועים. לא נמצאו `redirect()`, loaders, או SSR/הידרציה. בהתאם:

- ה-ReDoS חל גם על Declarative Mode, ולכן הוא הרכיב הרלוונטי ביותר ל-SPA: נתיב URL מעוצב במיוחד עשוי לגרום לצריכת CPU בדפדפן בעת התאמת routes.
- חולשות ה-open redirect דורשות בדרך כלל נתיב או יעד redirect שמקורם בקלט לא מהימן. בשימושים שנמצאו, יעדי הניווט קבועים, ולכן לא נמצא כרגע מסלול כזה בקוד.
- חולשת constructor injection מיועדת ל-SSR/Data/Framework עם הידרציה ידנית; היישום הנוכחי אינו משתמש במנגנונים אלה.
- חולשת redirect עם tab מיועדת למצבים מסוימים של Data/Framework/RSC ולהעברת יעד לא מהימן ל-`redirect()`; לא נמצא שימוש כזה.
- Advisory ישן יותר, [GHSA-9jcx-v3wj-wh4m](https://github.com/advisories/GHSA-9jcx-v3wj-wh4m), תוקן כבר ב-`react-router@6.30.2`; הגרסה 6.30.6 אינה בטווח הפגיע שלו, אך advisories מאוחרים יותר עדיין חלים.

### תוכנית שדרוג מינימלית — להחלטה, לא בוצעה

1. **Vite/esbuild:** להעלות את Vite ל-`6.4.4` לפחות ולעדכן את ה-lockfile כך שייפתר `esbuild@0.25.x`. זו קפיצת major מ-Vite 5 ל-6; אין לכפות `esbuild@0.25` כ-override ל-Vite 5, שטווח התלות שלו הוא `^0.21.3`. ה-plugin הקיים `@vitejs/plugin-react@4.7.0` מצהיר על תמיכה ב-Vite 6, ו-Node 22 מתאים לדרישות הגרסה שנבדקה.
2. **React Router:** להעלות יחד את `react-router-dom` ואת `react-router` ל-`7.18.3` לפחות. זו קפיצת major, ואין תיקון v6 שמכסה את ה-advisories המאוחרים. הגרסה שנבדקה דורשת Node 20 ומעלה ו-React 18 ומעלה; הגרסאות בפרויקט ובסביבה עומדות בדרישות האלה.
3. לא להסיר אף תלות ולא להשתמש ב-`npm audit fix --force`. לא שיניתי את `package.json` או את `package-lock.json`.

### בדיקות מומלצות אחרי אישור ותיקון

- `npm ls esbuild vite react-router react-router-dom --all`
- `npm audit` בסביבה שבה audit endpoint תקין, או audit שקול מול מקור advisories עדכני.
- `npm run build`.
- בדיקות/בדיקות ידניות לניווט בין מסך הבית, Gestures, Settings, Devices, Login ו-Register.
- בדיקת route matching על נתיבים ארוכים או חריגים, כדי לוודא שאין השהיה חריגה בדפדפן.
- אימות שה-dev server אינו חשוף לרשת לא מהימנה בזמן פיתוח; אפשר לשקול לקשור אותו ל-loopback בלבד אם חשיפה ברשת אינה נדרשת.

**לא שונו קבצים, לא הותקנו חבילות, לא בוצע build ולא בוצע deploy במסגרת חקירת npm.**

---

# תיקון אבטחה ממוקד: Vite/esbuild

## תוצאה

בוצע שדרוג ממוקד של Vite בלבד. ההמלצה הישנה למינימום `6.4.4` בסעיף חקירת npm הוחלפה בבדיקה עדכנית ובשדרוג ל-`6.4.6`. ‏React Router ותלויות אחרות לא שונו.

| חבילה | לפני | אחרי | הערות |
|---|---:|---:|---|
| `vite` | 5.4.21 | 6.4.6 | הוגדר `^6.4.6`; תג npm `previous` הצביע על 6.4.6 ו-6.4.7 לא נמצאה |
| `esbuild` | 0.21.5 | 0.25.12 | גרסה טרנזיטיבית שנפתרה על ידי Vite 6 |
| `@vitejs/plugin-react` | 4.7.0 | 4.7.0 | ללא שינוי; טווח ה-peer תומך ב-Vite 6 |
| `react-router`, `react-router-dom` | 6.30.6 | 6.30.6 | ללא שינוי |

### קבצים ששונו

- [`web/package.json`](../web/package.json) — טווח Vite עודכן ל-`^6.4.6`.
- [`web/package-lock.json`](../web/package-lock.json) — ננעלו Vite 6.4.6 ו-esbuild 0.25.12, יחד עם תלויות Vite הנדרשות.

### אימות

- Node `22.19.0` עומד בדרישות Vite 6.4.6.
- `npm ls vite esbuild @vitejs/plugin-react --all` עבר: Vite 6.4.6, esbuild 0.25.12, plugin-react 4.7.0.
- `npm run build` עבר עם Vite 6.4.6.
- לא נמצאו קובצי בדיקות frontend או סקריפט `test` ב-`web/package.json`.
- `git diff --check` עבר; שאר השינויים שהיו ב-worktree נשמרו.

### Advisories ואי-ודאות

- [GHSA-8g5g-mxqh-grgj](https://github.com/advisories/GHSA-8g5g-mxqh-grgj), מעקף `server.fs.deny` באמצעות query, תוקן ב-Vite 6.4.5.
- [GHSA-67mh-4wv8-2f99](https://github.com/advisories/GHSA-67mh-4wv8-2f99), esbuild עד 0.24.2, תוקן ב-0.25.0.
- לפי GitHub Advisory Database, לא נמצאה חולשה פעילה שתואמת ל-Vite 6.4.6 או ל-esbuild 0.25.12 בבדיקה זו.
- ה-RCE הקריטי [GHSA-j76j-5p5g-9wfr](https://github.com/advisories/GHSA-j76j-5p5g-9wfr) חל על `@vitejs/plugin-rsc` עד 0.5.5, ותוקן ב-0.5.6. זה אינו advisory של `vite`; הפרויקט משתמש ב-`@vitejs/plugin-react`, ולא נמצא ש-`@vitejs/plugin-rsc` מוגדר כתלות. לכן אין לייחס ל-Vite 6.4.6 תיקון ל-RCE הזה.
- `npm audit --json` נכשל ב-HTTP 400 מול endpoint ה-audit הישן של npm, עם הודעה שה-endpoint יוצא משימוש ושגיאת package tree. אין להתייחס לכך כתוצאת audit נקייה; בדיקת GitHub Advisory Database אינה תחליף ל-audit מלא של עץ התלויות.
- שרת הפיתוח עדיין מוגדר להאזין ב-`0.0.0.0` ב-[`web/vite.config.ts`](../web/vite.config.ts). ההגדרה לא שונתה; יש להפעיל שרת פיתוח רק ברשת מהימנה.

לא נבנה מתקין Windows ולא בוצע deploy במסגרת תיקון זה.
