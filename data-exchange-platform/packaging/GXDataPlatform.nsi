Unicode True
!include "MUI2.nsh"

!define APP_NAME "GX 数据交易情报平台"
!define APP_VERSION "1.0.4"
!define APP_EXE "GXDataPlatform.exe"
!define APP_REG_KEY "Software\GXDataPlatform"
!define UNINSTALL_KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\GXDataPlatform"

Name "${APP_NAME}"
OutFile "..\dist\GXDataPlatform-Setup-1.0.4.exe"
InstallDir "$LOCALAPPDATA\Programs\GXDataPlatform"
InstallDirRegKey HKCU "${APP_REG_KEY}" "InstallDir"
RequestExecutionLevel user
SetCompressor /SOLID lzma
CRCCheck on
XPStyle on
BrandingText "GX Data Intelligence"

VIProductVersion "1.0.4.0"
VIAddVersionKey /LANG=2052 "ProductName" "${APP_NAME}"
VIAddVersionKey /LANG=2052 "FileDescription" "${APP_NAME} 安装程序"
VIAddVersionKey /LANG=2052 "FileVersion" "${APP_VERSION}"
VIAddVersionKey /LANG=2052 "ProductVersion" "${APP_VERSION}"

!define MUI_ABORTWARNING
!define MUI_FINISHPAGE_RUN "$INSTDIR\${APP_EXE}"
!define MUI_FINISHPAGE_RUN_TEXT "启动 ${APP_NAME}"

!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_COMPONENTS
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH

!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_UNPAGE_FINISH

!insertmacro MUI_LANGUAGE "SimpChinese"
!insertmacro MUI_LANGUAGE "English"

Section "核心程序（必需）" SEC_CORE
  SectionIn RO
  SetOutPath "$INSTDIR"
  File /r "..\dist\GXDataPlatform\*.*"

  WriteUninstaller "$INSTDIR\Uninstall.exe"
  WriteRegStr HKCU "${APP_REG_KEY}" "InstallDir" "$INSTDIR"
  WriteRegStr HKCU "${UNINSTALL_KEY}" "DisplayName" "${APP_NAME}"
  WriteRegStr HKCU "${UNINSTALL_KEY}" "DisplayVersion" "${APP_VERSION}"
  WriteRegStr HKCU "${UNINSTALL_KEY}" "Publisher" "GX Data Intelligence"
  WriteRegStr HKCU "${UNINSTALL_KEY}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "${UNINSTALL_KEY}" "DisplayIcon" "$INSTDIR\${APP_EXE}"
  WriteRegStr HKCU "${UNINSTALL_KEY}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  WriteRegDWORD HKCU "${UNINSTALL_KEY}" "NoModify" 1
  WriteRegDWORD HKCU "${UNINSTALL_KEY}" "NoRepair" 1

  CreateDirectory "$SMPROGRAMS\GX 数据交易情报平台"
  CreateShortcut "$SMPROGRAMS\GX 数据交易情报平台\GX 数据交易情报平台.lnk" "$INSTDIR\${APP_EXE}"
  CreateShortcut "$SMPROGRAMS\GX 数据交易情报平台\卸载.lnk" "$INSTDIR\Uninstall.exe"
SectionEnd

Section /o "桌面快捷方式" SEC_DESKTOP
  CreateShortcut "$DESKTOP\GX 数据交易情报平台.lnk" "$INSTDIR\${APP_EXE}"
SectionEnd

LangString DESC_SEC_CORE ${LANG_SIMPCHINESE} "网站、数据库、调度器、抓取器、Playwright 和智能体运行环境。"
LangString DESC_SEC_CORE ${LANG_ENGLISH} "Website, database, scheduler, crawlers, Playwright, and agent runtime."
LangString DESC_SEC_DESKTOP ${LANG_SIMPCHINESE} "在桌面创建启动快捷方式。"
LangString DESC_SEC_DESKTOP ${LANG_ENGLISH} "Create a desktop shortcut."

!insertmacro MUI_FUNCTION_DESCRIPTION_BEGIN
  !insertmacro MUI_DESCRIPTION_TEXT ${SEC_CORE} $(DESC_SEC_CORE)
  !insertmacro MUI_DESCRIPTION_TEXT ${SEC_DESKTOP} $(DESC_SEC_DESKTOP)
!insertmacro MUI_FUNCTION_DESCRIPTION_END

Section "Uninstall"
  Delete "$DESKTOP\GX 数据交易情报平台.lnk"
  RMDir /r "$SMPROGRAMS\GX 数据交易情报平台"
  RMDir /r "$INSTDIR"
  DeleteRegKey HKCU "${UNINSTALL_KEY}"
  DeleteRegKey HKCU "${APP_REG_KEY}"
  ; Intentionally preserve $LOCALAPPDATA\GXDataPlatform user database,
  ; snapshots, DeepSeek configuration, and logs.
SectionEnd
