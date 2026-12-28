; Persian Calendar & Desktop Widget Studio - NSIS Installer Script
Unicode True

!include "MUI2.nsh"
!include "x64.nsh"
!include "WinVer.nsh"
!include "FileFunc.nsh"

!define APP_NAME "تقویم فارسی"
!define APP_ID "PersianCalendar"
!define APP_VERSION "1.1"
!define PUBLISHER "Meysam"
!define CONTACT_EMAIL "grandmeysam69@gmail.com"
!define UNINST_REG_KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP_ID}"
!define AUTOSTART_REG_KEY "Software\Microsoft\Windows\CurrentVersion\Run"

Name "$(ProductTitle) ${APP_VERSION}"
OutFile "dist\PersianCalendar-Setup-v${APP_VERSION}-win64.exe"
InstallDir "$LOCALAPPDATA\Programs\${APP_ID}"
InstallDirRegKey HKCU "${UNINST_REG_KEY}" "InstallLocation"
RequestExecutionLevel user
SetCompressor /SOLID lzma
ShowInstDetails show
ShowUninstDetails show

; Version metadata shown in Windows File Properties
VIProductVersion "1.1.0.0"
VIAddVersionKey "ProductName" "Persian Calendar Widget"
VIAddVersionKey "CompanyName" "${PUBLISHER}"
VIAddVersionKey "FileDescription" "Persian Calendar & Desktop Widget Studio Installer"
VIAddVersionKey "FileVersion" "1.1.0.0"
VIAddVersionKey "ProductVersion" "${APP_VERSION}"
VIAddVersionKey "LegalCopyright" "© 2026 ${PUBLISHER}"

!define MUI_ICON "assets\app.ico"
!define MUI_UNICON "assets\app.ico"
!define MUI_ABORTWARNING
!define MUI_FINISHPAGE_RUN "$INSTDIR\PersianCalendar.exe"
!define MUI_LANGDLL_ALLLANGUAGES
!define MUI_LANGDLL_ALWAYSSHOW
!define MUI_LANGDLL_WINDOWTITLE "Persian Calendar | زبان نصب"
!define MUI_LANGDLL_INFO "Select the setup language.  /  زبان نصب را انتخاب کنید."
!define MUI_LANGDLL_REGISTRY_ROOT HKCU
!define MUI_LANGDLL_REGISTRY_KEY "${UNINST_REG_KEY}"
!define MUI_LANGDLL_REGISTRY_VALUENAME "InstallerLanguage"
!insertmacro MUI_RESERVEFILE_LANGDLL

!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH

!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES

!insertmacro MUI_LANGUAGE "English"
!insertmacro MUI_LANGUAGE "Farsi"

LangString ProductTitle ${LANG_ENGLISH} "Persian Calendar"
LangString ProductTitle ${LANG_FARSI} "${APP_NAME}"
LangString UnsupportedWindows ${LANG_ENGLISH} "Persian Calendar requires 64-bit Windows 10 or later."
LangString UnsupportedWindows ${LANG_FARSI} "برای نصب تقویم فارسی به ویندوز ۱۰ یا جدیدتر (۶۴ بیتی) نیاز دارید."

Function .onInit
  StrCpy $LANGUAGE ${LANG_ENGLISH}
  !insertmacro MUI_LANGDLL_DISPLAY
  ${IfNot} ${RunningX64}
  ${OrIfNot} ${AtLeastWin10}
    MessageBox MB_ICONSTOP|MB_OK "$(UnsupportedWindows)"
    Abort
  ${EndIf}
FunctionEnd

Function un.onInit
  !insertmacro MUI_UNGETLANGUAGE
FunctionEnd

Section "PersianCalendar (Main)" SecMain
  SectionIn RO

  ; Close any running instance cleanly before updating/installing files
  nsExec::Exec '"$SYSDIR\taskkill.exe" /F /IM PersianCalendar.exe'
  Sleep 450

  SetOutPath "$INSTDIR"
  File /r "dist\PersianCalendar\*.*"

  WriteUninstaller "$INSTDIR\Uninstall.exe"

  ; Start Menu & Desktop Shortcuts
  CreateDirectory "$SMPROGRAMS\${APP_NAME}"
  CreateShortCut "$SMPROGRAMS\${APP_NAME}\${APP_NAME}.lnk" "$INSTDIR\PersianCalendar.exe" "" "$INSTDIR\PersianCalendar.exe" 0
  CreateShortCut "$SMPROGRAMS\${APP_NAME}\تنظیمات ${APP_NAME}.lnk" "$INSTDIR\PersianCalendar.exe" "--settings" "$INSTDIR\PersianCalendar.exe" 0
  CreateShortCut "$SMPROGRAMS\${APP_NAME}\حذف ${APP_NAME}.lnk" "$INSTDIR\Uninstall.exe"
  CreateShortCut "$DESKTOP\${APP_NAME}.lnk" "$INSTDIR\PersianCalendar.exe" "" "$INSTDIR\PersianCalendar.exe" 0

  ; Add/Remove Programs Metadata
  ${GetSize} "$INSTDIR" "/S=0K" $0 $1 $2
  IntFmt $0 "0x%08X" $0
  WriteRegStr HKCU "${UNINST_REG_KEY}" "DisplayName" "${APP_NAME} (Persian Calendar Widget)"
  WriteRegStr HKCU "${UNINST_REG_KEY}" "DisplayVersion" "${APP_VERSION}"
  WriteRegStr HKCU "${UNINST_REG_KEY}" "Publisher" "${PUBLISHER}"
  WriteRegStr HKCU "${UNINST_REG_KEY}" "Contact" "${CONTACT_EMAIL}"
  WriteRegStr HKCU "${UNINST_REG_KEY}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "${UNINST_REG_KEY}" "DisplayIcon" "$INSTDIR\PersianCalendar.exe"
  WriteRegStr HKCU "${UNINST_REG_KEY}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  WriteRegDWORD HKCU "${UNINST_REG_KEY}" "NoModify" 1
  WriteRegDWORD HKCU "${UNINST_REG_KEY}" "NoRepair" 1
  WriteRegDWORD HKCU "${UNINST_REG_KEY}" "EstimatedSize" "$0"
SectionEnd

Section "Uninstall"
  nsExec::Exec '"$SYSDIR\taskkill.exe" /F /IM PersianCalendar.exe'
  Sleep 450

  ; Remove Windows startup registry entry created by the app if present
  DeleteRegValue HKCU "${AUTOSTART_REG_KEY}" "PersianCalendarWidget"

  Delete "$DESKTOP\${APP_NAME}.lnk"
  RMDir /r "$SMPROGRAMS\${APP_NAME}"
  RMDir /r "$INSTDIR"
  DeleteRegKey HKCU "${UNINST_REG_KEY}"
SectionEnd
