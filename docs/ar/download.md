<div dir="rtl" markdown>

# التنزيل

**ما ستنجزه:** تثبيت StatFlow Studio على Windows. **المدة:** دقيقتان.

| الملف | لمن |
|---|---|
| [**StatFlow-Studio-Setup-x64.exe**](https://github.com/azzazrachid/statflow-studio/releases/latest/download/StatFlow-Studio-Setup-x64.exe) | لمعظم المستخدمين. يُثبَّت لحسابك فقط — **دون الحاجة إلى صلاحيات المسؤول**. |
| النسخة المحمولة (`StatFlow-Studio_<version>_x64-portable.zip`) | أجهزة الجامعة أو الشركة التي لا يمكنك التثبيت عليها. فك الضغط ثم انقر نقراً مزدوجاً على `StatFlow Studio.exe`. |
| ملف MSI ‏(`StatFlow-Studio_<version>_x64_en-US.msi`) | مسؤولو تقنية المعلومات (النشر المُدار). |

كل الملفات في [صفحة الإصدارات](https://github.com/azzazrachid/statflow-studio/releases).

## متطلبات النظام
- Windows 10 أو 11 بنظام 64 بت؛ ذاكرة 4 غيغابايت (يُنصح بـ 8)؛ نحو 300 ميغابايت من المساحة.
- Microsoft Edge WebView2 — موجود أصلاً في Windows 11 وفي Windows 10 المحدَّث. يضيفه برنامج التثبيت إن
  لم يكن موجوداً (يلزم الاتصال بالإنترنت في هذه الحالة فقط).
- لا حاجة إلى Python أو R أو اتصال بالإنترنت لاستخدام StatFlow.

## «حمى Windows جهاز الكمبيوتر الخاص بك» (SmartScreen)
برنامج التثبيت غير موقَّع رقمياً بعد. وإلى ذلك الحين قد يُظهر Windows نافذة SmartScreen زرقاء:

1. انقر **مزيد من المعلومات**.
2. تحقق من أن الناشر *ناشر غير معروف* وأن اسم الملف هو الملف الذي نزّلته.
3. انقر **تشغيل على أي حال**.

## التحقق من الملف المنزَّل (اختياري)
يحتوي كل إصدار على `SHA256SUMS.txt`. في PowerShell:

<div dir="ltr" markdown>
```powershell
Get-FileHash .\StatFlow-Studio-Setup-x64.exe -Algorithm SHA256
```
</div>

يجب أن تطابق القيمةُ السطرَ الخاص بالملف نفسه في `SHA256SUMS.txt`.

## إلغاء التثبيت
*الإعدادات ← التطبيقات ← StatFlow Studio ← إلغاء التثبيت*. لا تُحذف مشاريعك (ملفات `.sflow`) أبداً.

## macOS وLinux
لا توجد حزم بعد. يمكنك التشغيل من الشيفرة المصدرية ([إعداد بيئة التطوير](../developer/setup.md)،
بالإنجليزية).

</div>
