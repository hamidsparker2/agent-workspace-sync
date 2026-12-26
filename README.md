# GitHub Projects

یک اپ دسکتاپ سبک برای نگه‌داری snapshotهای ZIP از پوشه‌های پروژه در GitHub Releases خصوصی.

## این پروژه چه کار می‌کند؟

GitHub Projects فایل‌های یک پوشه را جمع می‌کند، فایل‌های حساس و پوشه‌های غیرضروری را کنار می‌گذارد، با Gitleaks برای پیدا کردن secret اسکن می‌کند و یک `project.zip` نسخه‌دار را در Release یک repository خصوصی در GitHub ذخیره می‌کند.

همچنین می‌تواند آخرین snapshot را روی دستگاه دیگری دانلود و با فایل‌های محلی merge کند. فایل‌های محلی که فقط روی دستگاه وجود دارند حذف نمی‌شوند؛ اگر فایلی هم‌زمان در هر دو طرف تغییر کرده باشد، Download متوقف می‌شود تا بدون اجازه‌ی کاربر چیزی overwrite نشود.

## امکانات

- ساخت repository خصوصی جدید یا استفاده از repository خصوصی موجود
- Upload و Download نسخه‌دار از طریق GitHub Releases
- انتخاب و ذخیره‌ی پوشه‌ی محلی برای هر repository
- بررسی checksum بعد از upload و download
- اسکن secret قبل از upload
- نگه‌داشتن فایل‌های محلیِ فقط-محلی هنگام Download
- تشخیص conflict و گزینه‌ی صریح برای جایگزینی conflictها
- ذخیره‌ی لینک‌های shared ChatGPT در یادداشت Release
- رابط گرافیکی با پشتیبانی از پنجره‌های کوچک و بزرگ

## نصب و اجرا

### Windows

پیش‌نیازها:

- Python 3.11 یا جدیدتر از [python.org](https://www.python.org/downloads/windows/)، همراه با Tkinter
- Git
- GitHub CLI (`gh`)
- Gitleaks

از بخش **Releases** فایل `GitHub-Projects-Windows.zip` را دانلود و Extract کنید. سپس یکی از این دو روش را انجام دهید:

1. `install-windows.ps1` را با PowerShell اجرا کنید؛ وابستگی Python را نصب می‌کند و میان‌بر Start Menu می‌سازد.
2. برای اجرای دستی، در همان پوشه این دستور را بزنید:

```powershell
py -m pip install customtkinter
py Open.pyw
```

در اولین اجرا از دکمه‌ی **Account access** وارد GitHub شوید.

### macOS

از بخش **Releases** فایل `GitHub-Projects-macOS.zip` را دانلود و Extract کنید، سپس `Install-Mac.command` را دوبار کلیک کنید. نصب‌کننده Homebrew، GitHub CLI، Gitleaks، Python/Tk و CustomTkinter را آماده می‌کند، ورود GitHub را انجام می‌دهد و برنامه‌ی `GitHub Projects.app` را در Applications می‌سازد.

اگر macOS اجرای فایل را مسدود کرد، روی فایل راست‌کلیک کنید، **Open** و دوباره **Open** را بزنید.

## روش کار معمول

1. برنامه را اجرا و با GitHub احراز هویت کنید.
2. برای بار اول **New snapshot** را بزنید، نام repository و پوشه‌ی پروژه را انتخاب کنید.
3. برنامه repository خصوصی را می‌سازد، snapshot را اسکن می‌کند و به‌صورت Release Asset آپلود می‌کند.
4. روی دستگاه دیگر، همان repository را انتخاب و **Download** را بزنید.
5. اگر conflict وجود داشت، ابتدا فایل‌ها را بررسی کنید؛ فقط در صورت اطمینان گزینه‌ی **Replace local conflicts during Download** را فعال کنید.

هر upload یک Release با tag شبیه `project-zip-20261226-...` می‌سازد. نسخه‌های قبلی از صفحه‌ی Releases قابل دریافت‌اند.

## چه فایل‌هایی نادیده گرفته می‌شوند؟

برای امنیت، metadata گیت، cacheها، virtual environmentها، `node_modules`، فایل‌های credential و الگوهایی مانند `.env`، `.pem`، `.key`، token و password وارد snapshot نمی‌شوند. این فهرست در `projects.py` تعریف شده است و `.gitignore` پروژه‌ی مقصد روی snapshot اثر ندارد.

قبل از فشرده‌سازی، staged snapshot با Gitleaks اسکن می‌شود. در صورت پیدا شدن مورد مشکوک، هیچ فایلی upload نمی‌شود.

## حریم خصوصی و محدودیت‌ها

- repositoryها باید private و متعلق به همان حساب کاربر باشند.
- محتوای فایل‌ها داخل Release خصوصی GitHub ذخیره می‌شود؛ دسترسی آن تابع دسترسی GitHub است.
- لینک‌های ChatGPT فقط به‌صورت URL در Release notes ذخیره می‌شوند، نه محتوای گفتگو.
- سقف هر Release asset در GitHub برابر ۲ GiB است.
- روی macOS ممکن است لازم باشد دسترسی Files and Folders یا Full Disk Access را برای برنامه تأیید کنید.

## ساختار اصلی

```text
outputs/GitHubProjects/
├── projects.py             # منطق رابط کاربری، snapshot، upload و download
├── Open.pyw                # launcher ویندوز
├── Open.command            # launcher خط فرمان macOS
├── Install-Mac.command     # نصب‌کننده macOS و ساخت .app
├── install-windows.ps1     # نصب‌کننده Windows
├── GitHub Projects.applescript
└── assets/                 # آیکن برنامه
```

## مجوز

این repository در حال حاضر برای استفاده‌ی شخصی و خصوصی آماده شده است. اگر قرار است عمومی شود، قبل از public کردن مجوز و سیاست مدیریت secret را مشخص کنید.
