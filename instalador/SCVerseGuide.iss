; Instalador do SC Verse Guide (Inno Setup 6). Mesmo AppId da antiga Ponte SC:
; instalar por cima atualiza a Ponte SC para o SC Verse Guide.
; Gerado por gerar_instalador.bat ou pela automacao do GitHub (Actions).
; Instala so para o usuario atual: nao pede administrador.

#define AppNome "SC Verse Guide"
#ifndef AppVersao
  #define AppVersao "2.11.0"
#endif

[Setup]
AppId={{1E300325-BB76-46FE-8DE0-C67767DA850B}
AppName={#AppNome}
AppVersion={#AppVersao}
AppVerName={#AppNome} {#AppVersao}
AppPublisher=SC Verse Guide
DefaultDirName={localappdata}\Programs\SCVerseGuide
DefaultGroupName={#AppNome}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=..\distribuir
OutputBaseFilename=SCVerseGuide-Setup
SetupIconFile=..\build_exe\ponte.ico
UninstallDisplayIcon={app}\SCVerseGuide.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes

[Languages]
Name: "ptbr"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Tasks]
Name: "desktopicon"; Description: "Criar atalho na Área de Trabalho"; GroupDescription: "Atalhos:"
Name: "atalhosdeck"; Description: "Criar os atalhos do stream deck (pasta Documentos\PonteSC atalhos)"; GroupDescription: "Atalhos:"; Flags: unchecked

[InstallDelete]
; restos da Ponte SC 1.x (o painel antigo virou o SCVerseGuide.exe)
Type: files; Name: "{app}\PonteSC.exe"
Type: files; Name: "{group}\Ponte SC.lnk"
Type: files; Name: "{group}\Ponte SC - leitor do Game.log.lnk"
Type: files; Name: "{group}\Desinstalar Ponte SC.lnk"
Type: files; Name: "{autodesktop}\Ponte SC.lnk"

[Files]
Source: "..\dist\SCVerseGuide.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\dist\PonteSC-acao.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\LEIA-ME-EXE.txt"; DestDir: "{app}"; DestName: "LEIA-ME.txt"; Flags: ignoreversion isreadme

[Icons]
Name: "{group}\SC Verse Guide"; Filename: "{app}\SCVerseGuide.exe"; WorkingDir: "{app}"
Name: "{group}\SC Verse Guide - leitor do Game.log"; Filename: "{app}\SCVerseGuide.exe"; Parameters: "log"; WorkingDir: "{app}"
Name: "{group}\Configurar o jogo (telemetria)"; Filename: "{app}\SCVerseGuide.exe"; Parameters: "configurar"; WorkingDir: "{app}"
Name: "{group}\Leia-me"; Filename: "{app}\LEIA-ME.txt"
Name: "{group}\Desinstalar SC Verse Guide"; Filename: "{uninstallexe}"
Name: "{autodesktop}\SC Verse Guide"; Filename: "{app}\SCVerseGuide.exe"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
Filename: "{app}\SCVerseGuide.exe"; Parameters: "atalhos --pasta ""{userdocs}\PonteSC atalhos"""; WorkingDir: "{app}"; Flags: runhidden waituntilterminated; Tasks: atalhosdeck; StatusMsg: "Criando atalhos do stream deck..."
Filename: "{app}\SCVerseGuide.exe"; WorkingDir: "{app}"; Description: "Abrir o SC Verse Guide agora"; Flags: postinstall nowait skipifsilent

[UninstallDelete]
Type: filesandordirs; Name: "{userdocs}\PonteSC atalhos"
