; WhoOptimize 2.0 — Inno Setup 6 Dark Obsidian / Chrome Installer
; https://driverrrrrr.github.io/WhoOptimizeSite/

#define MyAppName "WhoOptimize"
#define MyAppVersion "2.0"
#define MyAppPublisher "WhoOptimize (whoamit)"
#define MyAppURL "https://driverrrrrr.github.io/WhoOptimizeSite/"
#define MyAppExeName "WhoOptimize.exe"

[Setup]
AppId={{8E9A7B2C-4D1F-4F2A-9B71-3A5F0E1C9201}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL=https://t.me/wh0amit
AppUpdatesURL=https://github.com/driverrrrrr/WhoOptimize/releases/latest
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
PrivilegesRequired=admin
OutputDir=dist
OutputBaseFilename=WhoOptimize_Setup
SetupIconFile=app.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
WizardImageFile=wizard_banner.bmp
WizardSmallImageFile=wizard_small.bmp
WizardImageStretch=yes
WizardResizable=no
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=yes

[Languages]
Name: "russian"; MessagesFile: "compiler:Languages\Russian.isl"

[Messages]
WelcomeLabel1=Добро пожаловать в WhoOptimize 2.0
WelcomeLabel2=Мастер установит [name/ver] на ваш компьютер.%n%n72 твика Windows, 40 DNS с автоподбором, очистка, деблоатер UWP, защита и удаление программ — бесплатно и без рекламы.

[Tasks]
Name: "desktopicon"; Description: "Создать ярлык на Рабочем столе"; GroupDescription: "Дополнительные значки:"

[Files]
Source: "dist\WhoOptimize\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Запустить {#MyAppName} сейчас"; Flags: nowait postinstall skipifsilent runascurrentuser

[Code]
procedure StyleLabelDark(Lbl: TNewStaticText; ColorVal: TColor);
begin
  Lbl.Font.Color := ColorVal;
end;

procedure InitializeWizard();
var
  BgDark, CardDark, TextMain, TextDim: TColor;
begin
  BgDark   := $00110D0A; { #0A0D11 obsidian }
  CardDark := $00181410; { #101418 glass card }
  TextMain := $00FAF6F4; { #F4F6FA crisp white }
  TextDim  := $00B8A89A; { #9AA8B8 platinum dim }

  WizardForm.Color := BgDark;
  WizardForm.Font.Name := 'Segoe UI';
  WizardForm.Font.Color := TextMain;

  { Top header banner }
  WizardForm.MainPanel.Color := $0014100C;
  WizardForm.PageNameLabel.Font.Color := TextMain;
  WizardForm.PageNameLabel.Font.Style := [fsBold];
  WizardForm.PageDescriptionLabel.Font.Color := TextDim;

  { Inner pages background }
  WizardForm.InnerPage.Color := BgDark;
  WizardForm.WelcomePage.Color := BgDark;
  WizardForm.FinishedPage.Color := BgDark;
  WizardForm.SelectDirPage.Color := BgDark;
  WizardForm.SelectTasksPage.Color := BgDark;
  WizardForm.ReadyPage.Color := BgDark;
  WizardForm.InstallingPage.Color := BgDark;

  { Text labels }
  StyleLabelDark(WizardForm.WelcomeLabel1, TextMain);
  StyleLabelDark(WizardForm.WelcomeLabel2, TextDim);
  StyleLabelDark(WizardForm.FinishedHeadingLabel, TextMain);
  StyleLabelDark(WizardForm.FinishedLabel, TextDim);
  StyleLabelDark(WizardForm.SelectDirLabel, TextMain);
  StyleLabelDark(WizardForm.SelectDirBrowseLabel, TextDim);
  StyleLabelDark(WizardForm.DiskSpaceLabel, TextDim);
  StyleLabelDark(WizardForm.SelectTasksLabel, TextDim);
  StyleLabelDark(WizardForm.ReadyLabel, TextDim);
  StyleLabelDark(WizardForm.StatusLabel, TextMain);
  StyleLabelDark(WizardForm.FilenameLabel, TextDim);

  { Inputs & lists }
  WizardForm.DirEdit.Color := CardDark;
  WizardForm.DirEdit.Font.Color := TextMain;
  WizardForm.TasksList.Color := BgDark;
  WizardForm.TasksList.Font.Color := TextMain;
  WizardForm.ReadyMemo.Color := CardDark;
  WizardForm.ReadyMemo.Font.Color := TextMain;
  WizardForm.RunList.Color := BgDark;
  WizardForm.RunList.Font.Color := TextMain;

  { Subtle separators }
  WizardForm.Bevel.Visible := False;
  WizardForm.Bevel1.Visible := False;
end;
