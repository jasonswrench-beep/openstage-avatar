; SPDX-License-Identifier: Apache-2.0
; The OpenStage Avatar installer, for one Windows account, with no administrator rights. installer79.py gives the defines and files79.nsh.
Unicode true
!ifdef PLUGINS
  !addplugindir /x86-unicode "${PLUGINS}"  ; signed copies of the two NSIS plugins this setup uses
!endif
!include "${FILES}"
!include MUI2.nsh
!include LogicLib.nsh
!include x64.nsh
!include WinVer.nsh

Name "${NAME}"
OutFile "${OUTPUT}"
RequestExecutionLevel user
ManifestDPIAware true
SetCompressor lzma
InstallDir "$LOCALAPPDATA\${NAME}"
InstallDirRegKey HKCU "Software\OpenStage\${KEY}" "InstallFolder"
BrandingText "${NAME} ${VERSION}"
VIProductVersion "${VERSION}.0"
VIAddVersionKey "ProductName" "${NAME}"
VIAddVersionKey "FileDescription" "${NAME} Setup"
VIAddVersionKey "CompanyName" "OpenStage Author"
VIAddVersionKey "LegalCopyright" "Copyright 2026 Jason S. Wrench and the OpenStage contributors"
VIAddVersionKey "FileVersion" "${VERSION}"
VIAddVersionKey "ProductVersion" "${VERSION}"

!define UNINSTALL "Software\Microsoft\Windows\CurrentVersion\Uninstall\${NAME}"
!define PROGRAM "OpenStage Avatar.exe"
!define BUSY "${NAME} is open. Save your work, close every Avatar window, including one opened from OpenStage Author, and try again."
!ifdef SIGN
  !uninstfinalize '${SIGN} "%1"' = 0
!endif

!define MUI_ICON "${SOURCE}\branding\OpenStage_Avatar.ico"
!define MUI_UNICON "${SOURCE}\branding\OpenStage_Avatar.ico"
!define MUI_ABORTWARNING
!define MUI_WELCOMEPAGE_TEXT "This installs ${NAME} ${VERSION} for your Windows account.$\r$\n$\r$\nAvatar works on its own, and adds talking avatars to OpenStage Author 1.2.0 or later. To make videos it also needs FFmpeg, a separate free program. Avatar explains how to get it the first time you open it.$\r$\n$\r$\nClose Avatar and OpenStage Author before you continue."
!define MUI_FINISHPAGE_RUN "$INSTDIR\${PROGRAM}"
!define MUI_FINISHPAGE_TEXT "${NAME} is installed.$\r$\n$\r$\nIf OpenStage Author is open, close it and open it again to see the talking avatar commands."
!define MUI_UNCONFIRMPAGE_TEXT_TOP "This removes ${NAME}. Your projects, your own presenters and your settings stay on this computer."
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_LICENSE "${SOURCE}\LICENSE"
!define MUI_PAGE_CUSTOMFUNCTION_LEAVE CheckFolder
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"

Var Had       ; an earlier copy was set aside
Var Problem   ; why the folder cannot be used
Var Busy      ; one of Avatar's programs is running

; Windows lets a folder be renamed while a program in it runs, but never opens a running program for writing.
; AVATAR_PROGRAMS, from files79.nsh, asks this of every program in the folder. Nothing is written.
!macro ASK PROGRAM_PATH
  ${If} ${FileExists} "${PROGRAM_PATH}"
    ClearErrors
    FileOpen $0 "${PROGRAM_PATH}" a
    ${If} ${Errors}
      StrCpy $Busy 1
    ${Else}
      FileClose $0
    ${EndIf}
  ${EndIf}
!macroend

!macro STOP CODE TEXT
  MessageBox MB_OK|MB_ICONSTOP "${TEXT}" /SD IDOK
  SetErrorLevel ${CODE}
!macroend

Function .onInit
  ${IfNot} ${RunningX64}
  ${OrIfNot} ${AtLeastWin10}
    !insertmacro STOP 3 "${NAME} needs 64-bit Windows 10 or later."
    Quit
  ${EndIf}
FunctionEnd

; The folder has to be new, empty or an Avatar folder, because an update replaces all of it.
Function FolderProblem
  StrCpy $Problem ""
  StrLen $0 "$INSTDIR"
  StrCpy $1 "$INSTDIR" 2 1
  ${If} $0 > 90
    StrCpy $Problem "That folder's name is too long. Choose one with 90 characters or fewer."
  ${ElseIf} $1 != ":\"
    StrCpy $Problem "Choose a folder on a drive of this computer."
  ${ElseIf} ${FileExists} "$INSTDIR\*.*"
  ${AndIfNot} ${FileExists} "$INSTDIR\installing.tmp"
    ${If} ${FileExists} "$INSTDIR\uninstall.exe"
    ${AndIf} ${FileExists} "$INSTDIR\OpenStage_Avatar.pyw"
      Return
    ${EndIf}
    FindFirst $0 $1 "$INSTDIR\*"
    ${DoWhile} $1 != ""
      ${If} $1 != "."
      ${AndIf} $1 != ".."
        StrCpy $Problem "That folder already has other files in it. Choose a new or empty folder."
      ${EndIf}
      FindNext $0 $1
    ${Loop}
    FindClose $0
  ${EndIf}
FunctionEnd

Function CheckFolder
  Call FolderProblem
  ${If} $Problem != ""
    MessageBox MB_OK|MB_ICONEXCLAMATION "$Problem"
    Abort
  ${EndIf}
FunctionEnd

; Puts the earlier copy back after an installation that did not finish.
Function PutBack
  SetOutPath "$TEMP"
  ${If} ${FileExists} "$INSTDIR\installing.tmp"
    RMDir /r "$INSTDIR"
  ${EndIf}
  ${If} ${FileExists} "$INSTDIR.previous\uninstall.exe"
  ${AndIfNot} ${FileExists} "$INSTDIR\uninstall.exe"
    Rename "$INSTDIR.previous" "$INSTDIR"
  ${EndIf}
FunctionEnd

; Moves a project someone saved in the program folder to the new copy, then deletes the old one. A project that cannot move keeps the old copy.
Function DropPrevious
  FindFirst $0 $1 "$INSTDIR.previous\*.osavatar"
  ${DoWhile} $1 != ""
    Rename "$INSTDIR.previous\$1" "$INSTDIR\$1"
    FindNext $0 $1
  ${Loop}
  FindClose $0
  ${IfNot} ${FileExists} "$INSTDIR.previous\*.osavatar"
    RMDir /r "$INSTDIR.previous"
  ${EndIf}
FunctionEnd

Function .onInstFailed
  Call PutBack
FunctionEnd

Section "-Avatar"
  SetShellVarContext current
  AddSize ${KILOBYTES}
  Call FolderProblem
  ${If} $Problem != ""
    !insertmacro STOP 4 "$Problem"
    Abort
  ${EndIf}
  ; What an interrupted installation left: either it finished and only the old copy remains, or the old copy goes back.
  Call PutBack
  ${If} ${FileExists} "$INSTDIR\uninstall.exe"
    ${If} ${FileExists} "$INSTDIR.previous\uninstall.exe"
    ${OrIf} ${FileExists} "$INSTDIR.previous\Runtime\*.*"
      Call DropPrevious
    ${EndIf}
  ${EndIf}

  StrCpy $Had 0
  ${If} ${FileExists} "$INSTDIR\uninstall.exe"
    again:
    StrCpy $Busy 0
    !insertmacro AVATAR_PROGRAMS
    ClearErrors
    ${If} $Busy = 0
      Rename "$INSTDIR" "$INSTDIR.previous"
    ${EndIf}
    ${If} $Busy = 1
    ${OrIf} ${Errors}
      MessageBox MB_RETRYCANCEL|MB_ICONEXCLAMATION "${BUSY}" /SD IDCANCEL IDRETRY again
      SetErrorLevel 5
      Abort
    ${EndIf}
    StrCpy $Had 1
  ${EndIf}

  CreateDirectory "$INSTDIR"
  ClearErrors
  FileOpen $0 "$INSTDIR\installing.tmp" w
  FileClose $0
  ${If} ${Errors}
    !insertmacro STOP 6 "Setup cannot write to $INSTDIR."
    Abort
  ${EndIf}
  SetOutPath "$INSTDIR"
  SetOverwrite on
  ClearErrors
  File /r "${SOURCE}\*"
  ${If} ${Errors}
    !insertmacro STOP 7 "Some files could not be written, so nothing was changed. Check the free space on the drive and try again."
    Abort
  ${EndIf}
  ClearErrors
  WriteUninstaller "$INSTDIR\uninstall.exe"
  ${If} ${Errors}
    !insertmacro STOP 7 "Some files could not be written, so nothing was changed. Check the free space on the drive and try again."
    Abort
  ${EndIf}
  SetOutPath "$TEMP"
  Delete "$INSTDIR\installing.tmp"

  WriteRegStr HKCU "Software\OpenStage\${KEY}" "InstallFolder" "$INSTDIR"
  WriteRegStr HKCU "Software\OpenStage\${KEY}" "Version" "${VERSION}"
  WriteRegStr HKCU "${UNINSTALL}" "DisplayName" "${NAME}"
  WriteRegStr HKCU "${UNINSTALL}" "DisplayVersion" "${VERSION}"
  WriteRegStr HKCU "${UNINSTALL}" "Publisher" "OpenStage Author"
  WriteRegStr HKCU "${UNINSTALL}" "DisplayIcon" "$INSTDIR\${PROGRAM}"
  WriteRegStr HKCU "${UNINSTALL}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "${UNINSTALL}" "UninstallString" '"$INSTDIR\uninstall.exe"'
  WriteRegStr HKCU "${UNINSTALL}" "QuietUninstallString" '"$INSTDIR\uninstall.exe" /S'
  WriteRegDWORD HKCU "${UNINSTALL}" "EstimatedSize" ${KILOBYTES}
  WriteRegDWORD HKCU "${UNINSTALL}" "NoModify" 1
  WriteRegDWORD HKCU "${UNINSTALL}" "NoRepair" 1

  ; An update leaves a shortcut the person removed alone, unless neither is left.
  ${IfNot} ${FileExists} "$DESKTOP\${NAME}.lnk"
  ${AndIfNot} ${FileExists} "$SMPROGRAMS\${NAME}.lnk"
  ${OrIf} $Had = 0
    CreateShortcut "$SMPROGRAMS\${NAME}.lnk" "$INSTDIR\${PROGRAM}"
    CreateShortcut "$DESKTOP\${NAME}.lnk" "$INSTDIR\${PROGRAM}"
  ${EndIf}

  ${If} $Had = 1
    Call DropPrevious
  ${EndIf}
SectionEnd

Section "Uninstall"
  SetShellVarContext current
  SetOutPath "$TEMP"
  ${IfNot} ${FileExists} "$INSTDIR\OpenStage_Avatar.pyw"
    !insertmacro STOP 4 "${NAME} is not in this folder."
    Abort
  ${EndIf}
  again:
  StrCpy $Busy 0
  !insertmacro AVATAR_PROGRAMS
  ClearErrors
  ${If} $Busy = 0
    Rename "$INSTDIR" "$INSTDIR.removing"
  ${EndIf}
  ${If} $Busy = 1
  ${OrIf} ${Errors}
    MessageBox MB_RETRYCANCEL|MB_ICONEXCLAMATION "${BUSY}" /SD IDCANCEL IDRETRY again
    SetErrorLevel 5
    Abort
  ${EndIf}
  Rename "$INSTDIR.removing" "$INSTDIR"
  ; Only what setup put there. The folder itself goes only when nothing else is in it.
  !insertmacro AVATAR_FILES
  Delete "$INSTDIR\uninstall.exe"
  RMDir "$INSTDIR"
  Delete "$SMPROGRAMS\${NAME}.lnk"
  Delete "$DESKTOP\${NAME}.lnk"
  DeleteRegKey HKCU "${UNINSTALL}"
  ReadRegStr $0 HKCU "Software\OpenStage\${KEY}" "InstallFolder"
  ${If} $0 == $INSTDIR
    DeleteRegKey HKCU "Software\OpenStage\${KEY}"
    DeleteRegKey /ifempty HKCU "Software\OpenStage"
  ${EndIf}
SectionEnd
