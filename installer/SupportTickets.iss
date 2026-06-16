; ============================================================================
;  IT-Support-Tickets - Inno Setup Skript
;  Erzeugt einen echten Windows-Installer (Support-Tickets-Setup.exe), der die
;  komplette Ersteinrichtung als Assistenten-Schritte abbildet (einziger
;  Einrichtungsweg - eine manuelle setup.bat/setup.py gibt es nicht mehr):
;    1. Hinweis (Python-Voraussetzung) + Ordnerauswahl
;    2. Server-Konfiguration:   HTTPS-Port + Datenverzeichnis
;    3. Administrator-Konto:     Benutzername + Passwort
;    4. Zusaetzliche Aufgaben:   "Als Windows-Dienst installieren" (Autostart)
;    5. Nach dem Kopieren laeuft automatisch bootstrap.cmd:
;         Python finden -> venv + Abhaengigkeiten -> config.ini/Zertifikat/Admin
;         -> optional Windows-Dienst installieren und starten
;  Build:  installer\Build-Setup.ps1  (oder build-installer.bat doppelklicken)
; ============================================================================

#define MyAppName "IT-Support-Tickets"
; Quelle der Versionsnummer ist version.py (__version__) im Projekt-Stamm.
; installer\Build-Setup.ps1 zaehlt diese beim Build hoch und synchronisiert den
; Wert in die naechste Zeile. Nicht von Hand aendern noetig.
#define MyAppVersion "0.2.0"
#define MyAppPublisher "AUCOM"
#define MyAppLauncher "server-und-konsole.bat"
; Muss mit rt.SERVICE_NAME (server_runtime.py) uebereinstimmen.
#define MyServiceName "SupportTickets"

[Setup]
AppId={{8F3A1C2E-5B7D-4E9A-9C1F-2A4B6D8E0F11}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppVerName={#MyAppName} {#MyAppVersion}

; Adminrechte: ein Windows-Dienst laesst sich nur mit erhoehten Rechten
; registrieren. Standardziel daher Programme-Ordner (fuer alle Benutzer).
PrivilegesRequired=admin
DefaultDirName={autopf}\IT-Support-Tickets
DefaultGroupName=IT-Support-Tickets
DisableProgramGroupPage=yes
DisableDirPage=no
AllowNoIcons=yes

; Hinweis-Seite vor der Installation (Python-Voraussetzung erklaeren)
InfoBeforeFile=hinweis.txt

; Darstellung
WizardStyle=modern
DisableWelcomePage=no
SetupIconFile=app.ico
WizardSmallImageFile=wizardsmall.bmp
UninstallDisplayIcon={app}\app.ico
UninstallDisplayName={#MyAppName}

; Ausgabe
OutputDir=..\dist
OutputBaseFilename=Support-Tickets-Setup
Compression=lzma2/max
SolidCompression=yes

[Languages]
Name: "de"; MessagesFile: "compiler:Languages\German.isl"
Name: "en"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "installservice"; Description: "Als Windows-Dienst installieren (Autostart, laeuft im Hintergrund)"; GroupDescription: "Server-Betrieb:"
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
; Komplettes Projekt einpacken - ABER ohne Cache, virtuelle Umgebung, Tests,
; Live-Daten und die pro-Installation generierten Zertifikate/Konfiguration.
; Jede Installation ist eigenstaendig: data\, certs\ und die ausgefuellte
; config.ini werden NIE mitgepackt; *.pem als zusaetzliches Sicherheitsnetz.
Source: "..\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion; \
    Excludes: "installer,installer_build,dist,venv,.venv,__pycache__,.pytest_cache,*.pyc,test_*.py,data,certs,*.pem,.git,.vs,.idea,build-installer.bat,config.ini,.env"
Source: "app.ico"; DestDir: "{app}"; Flags: ignoreversion

[Dirs]
; Leere Ordner anlegen - werden zur Laufzeit / bei der Einrichtung befuellt.
Name: "{app}\data"
Name: "{app}\certs"

[Icons]
Name: "{group}\IT-Support-Tickets starten (mit Konsole)"; Filename: "{app}\{#MyAppLauncher}"; WorkingDir: "{app}"; IconFilename: "{app}\app.ico"
Name: "{group}\Admin-Konsole"; Filename: "{app}\konsole.bat"; WorkingDir: "{app}"; IconFilename: "{app}\app.ico"
Name: "{group}\Einrichtung wiederholen"; Filename: "{app}\bootstrap.cmd"; WorkingDir: "{app}"; IconFilename: "{app}\app.ico"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppLauncher}"; WorkingDir: "{app}"; IconFilename: "{app}\app.ico"; Tasks: desktopicon

[UninstallDelete]
; Programm-Reste und Geheimnisse entfernen. Das eigentliche, vollstaendige
; Aufraeumen - Dienst stoppen/entfernen, laufenden Server beenden, die komplette
; Ordnerstruktur loeschen und (nach Rueckfrage) das Datenverzeichnis - erledigt
; der [Code]-Abschnitt unten in CurUninstallStepChanged. Dienst-Stopp und
; Server-Beendigung laufen dort VOR diesem Loeschdurchlauf, damit keine Datei
; (z.B. im venv) mehr gesperrt ist.
Type: filesandordirs; Name: "{app}\venv"
Type: filesandordirs; Name: "{app}\__pycache__"
Type: filesandordirs; Name: "{app}\certs"
Type: files; Name: "{app}\config.ini"

[Code]
var
  ConfigPage: TInputQueryWizardPage;
  AdminPage: TInputQueryWizardPage;
  { Beim Deinstallieren in usUninstall ermittelt, in usPostUninstall verwendet:
    tatsaechliches Datenverzeichnis (aus config.ini) und ob es geloescht werden soll. }
  UninstDataDir: String;
  UninstDeleteData: Boolean;

{ Umgebungsvariable im Setup-Prozess setzen - die per Exec gestarteten
  Kindprozesse (bootstrap.cmd -> Python) erben sie. So gelangen die im
  Assistenten erfassten Werte (inkl. Passwort) ohne Datei auf Platte zum
  Einrichtungs-Skript. }
function SetEnvironmentVariable(lpName, lpValue: String): Boolean;
  external 'SetEnvironmentVariableW@kernel32.dll stdcall';

function VenvPythonExists: Boolean;
begin
  Result := FileExists(ExpandConstant('{app}\venv\Scripts\python.exe'));
end;

{ sc.exe aufrufen und den Exit-Code zurueckgeben (-1 bei Aufruffehler).
  sc query liefert 1060, wenn der Dienst nicht existiert. }
function ScExec(const Params: String): Integer;
begin
  if not Exec(ExpandConstant('{sys}\sc.exe'), Params, '', SW_HIDE,
              ewWaitUntilTerminated, Result) then
    Result := -1;
end;

{ Vor dem Kopieren einen evtl. laufenden/registrierten Altdienst entfernen.
  Sonst haelt pythonservice.exe Dateien in venv\ offen (-> "Zugriff verweigert"
  beim Ueberschreiben) und eine Altregistrierung wuerde 'install' spaeter mit
  ERROR 1073 abbrechen. Ueber sc.exe, damit es ohne (evtl. noch fehlendes)
  venv-Python funktioniert. Idempotent; Fehler werden ignoriert. }
procedure StopAndRemoveService;
var
  i: Integer;
begin
  if ScExec('query {#MyServiceName}') = 1060 then
    Exit;  { Dienst existiert nicht - nichts zu tun }
  ScExec('stop {#MyServiceName}');
  Sleep(2000);  { dem Dienst Zeit zum geordneten Beenden geben }
  for i := 0 to 20 do  { loeschen, mit Wiederholung (evtl. noch 'marked for delete') }
  begin
    if ScExec('delete {#MyServiceName}') = 0 then Break;
    if ScExec('query {#MyServiceName}') = 1060 then Break;
    Sleep(500);
  end;
  for i := 0 to 20 do  { auf vollstaendige Freigabe durch den SCM warten }
  begin
    if ScExec('query {#MyServiceName}') = 1060 then Break;
    Sleep(500);
  end;
end;

procedure InitializeWizard();
begin
  ConfigPage := CreateInputQueryPage(wpSelectDir,
    'Server-Konfiguration',
    'Netzwerk- und Speichereinstellungen festlegen',
    'Unter welchem Port soll das Dashboard erreichbar sein, und wo sollen die Daten liegen? Die Vorgaben passen fuer die meisten Faelle.');
  ConfigPage.Add('HTTPS-Port (Aufruf spaeter https://<server>:<port>):', False);
  ConfigPage.Add('Datenverzeichnis (Tickets, Benutzer, Protokoll):', False);
  ConfigPage.Values[0] := '8443';
  ConfigPage.Values[1] := ExpandConstant('{commonappdata}\support-tickets\data');

  AdminPage := CreateInputQueryPage(ConfigPage.ID,
    'Administrator-Konto',
    'Ersten Administrator des Dashboards anlegen',
    'Dieses Konto wird als erster Administrator angelegt. Leer lassen, um den ersten Benutzer spaeter im Browser anzulegen. Das Passwort muss mindestens 8 Zeichen haben.');
  AdminPage.Add('Benutzername:', False);
  AdminPage.Add('Passwort:', True);
  AdminPage.Add('Passwort wiederholen:', True);
end;

function NextButtonClick(CurPageID: Integer): Boolean;
var
  Port: Integer;
  User, Pw, Pw2: String;
begin
  Result := True;

  if CurPageID = ConfigPage.ID then begin
    Port := StrToIntDef(Trim(ConfigPage.Values[0]), -1);
    if (Port < 1) or (Port > 65535) then begin
      MsgBox('Bitte einen gueltigen HTTPS-Port zwischen 1 und 65535 angeben.', mbError, MB_OK);
      Result := False;
      Exit;
    end;
    if Trim(ConfigPage.Values[1]) = '' then begin
      MsgBox('Bitte ein Datenverzeichnis angeben.', mbError, MB_OK);
      Result := False;
      Exit;
    end;
  end
  else if CurPageID = AdminPage.ID then begin
    User := Trim(AdminPage.Values[0]);
    Pw := AdminPage.Values[1];
    Pw2 := AdminPage.Values[2];
    if User <> '' then begin
      if Length(Pw) < 8 then begin
        MsgBox('Das Administrator-Passwort muss mindestens 8 Zeichen haben.', mbError, MB_OK);
        Result := False;
        Exit;
      end;
      if Pw <> Pw2 then begin
        MsgBox('Die beiden Passwoerter stimmen nicht ueberein.', mbError, MB_OK);
        Result := False;
        Exit;
      end;
    end;
  end;
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  ResultCode: Integer;
  ServiceFlag: String;
begin
  { Vor dem Kopieren: laufenden/alten Dienst entfernen (Datei-Sperren loesen,
    Altregistrierung beseitigen) - bei Erst- und Upgrade-Installation. }
  if CurStep = ssInstall then
    StopAndRemoveService;

  if CurStep = ssPostInstall then begin
    if WizardIsTaskSelected('installservice') then
      ServiceFlag := '1'
    else
      ServiceFlag := '0';

    SetEnvironmentVariable('STK_HTTPS_PORT', Trim(ConfigPage.Values[0]));
    SetEnvironmentVariable('STK_DATA_DIR', Trim(ConfigPage.Values[1]));
    SetEnvironmentVariable('STK_ADMIN_USER', Trim(AdminPage.Values[0]));
    SetEnvironmentVariable('STK_ADMIN_PW', AdminPage.Values[1]);
    SetEnvironmentVariable('STK_CERT_HOSTS', '');
    SetEnvironmentVariable('STK_INSTALL_SERVICE', ServiceFlag);
    { Jede Installation startet sauber: installer_apply.py verwirft dabei
      Zertifikat, Benutzer und config.ini (inkl. SECRET_KEY) und legt sie neu
      an. Tickets/Protokoll bleiben erhalten. Nur der Installer setzt das Flag -
      ein direkter Aufruf von bootstrap.cmd ("Einrichtung wiederholen") ist
      damit weiterhin eine ungefaehrliche Reparatur. }
    SetEnvironmentVariable('STK_FRESH_INSTALL', '1');

    WizardForm.StatusLabel.Caption :=
      'Richte Python-Umgebung ein und konfiguriert den Server - bitte das Konsolenfenster beachten ...';

    if not Exec(ExpandConstant('{cmd}'),
                '/c "' + ExpandConstant('{app}\bootstrap.cmd') + '"',
                ExpandConstant('{app}'), SW_SHOW, ewWaitUntilTerminated, ResultCode) then begin
      MsgBox('Die automatische Einrichtung konnte nicht gestartet werden.' + #13#10 +
             'Sie laesst sich spaeter ueber bootstrap.cmd im Installationsordner ausfuehren.',
             mbError, MB_OK);
    end
    else if ResultCode <> 0 then begin
      MsgBox('Die automatische Einrichtung wurde mit Fehlern beendet (Code ' + IntToStr(ResultCode) + ').' + #13#10 +
             'Bitte die Meldungen im Konsolenfenster pruefen. Die Einrichtung laesst sich' + #13#10 +
             'jederzeit ueber bootstrap.cmd im Installationsordner wiederholen.',
             mbInformation, MB_OK);
    end;

    { Passwort sofort wieder aus der Prozess-Umgebung entfernen. }
    SetEnvironmentVariable('STK_ADMIN_PW', '');
  end;
end;

{ ==========================================================================
  Deinstallation
  --------------------------------------------------------------------------
  Reihenfolge beim Deinstallieren (Inno):
    1. usUninstall      -> hier: Datenverzeichnis aus config.ini ermitteln
                           (config.ini existiert noch!), Daten-Rueckfrage,
                           laufenden Server beenden, Dienst stoppen+entfernen
                           (alles VOR dem Loeschen, sonst sind Dateien gesperrt)
    2. Loeschdurchlauf  -> protokollierte Dateien + [UninstallDelete]
    3. usPostUninstall  -> hier: Datenverzeichnis (nur nach Zustimmung) und die
                           restliche Programm-Ordnerstruktur restlos entfernen
  ========================================================================== }

{ DATA_DIR aus der config.ini lesen (KEY=VALUE-Format, kein INI mit Sektionen).
  Leerstring, wenn nicht gesetzt/auskommentiert/nicht vorhanden. }
function ReadDataDirFromConfig: String;
var
  lines: TArrayOfString;
  i: Integer;
  line: String;
begin
  Result := '';
  if not LoadStringsFromFile(ExpandConstant('{app}\config.ini'), lines) then
    Exit;
  for i := 0 to GetArrayLength(lines) - 1 do begin
    line := Trim(lines[i]);
    if line = '' then Continue;
    if (line[1] = '#') or (line[1] = ';') then Continue;  { Kommentarzeile }
    if (Length(line) >= 9) and (CompareText(Copy(line, 1, 9), 'DATA_DIR=') = 0) then begin
      Result := Trim(Copy(line, 10, Length(line)));
      { Ein umschliessendes Anfuehrungszeichen-Paar entfernen - genau wie
        python-dotenv es serverseitig tut. Sonst behaelt der Pfad die Quotes,
        DirExists/IsInsideApp scheitern und das Loeschen trifft das Falsche. }
      if (Length(Result) >= 2) and
         (((Result[1] = '"') and (Result[Length(Result)] = '"')) or
          ((Result[1] = #39) and (Result[Length(Result)] = #39))) then
        Result := Trim(Copy(Result, 2, Length(Result) - 2));
      Exit;
    end;
  end;
end;

{ PowerShell-Kommando ausfuehren (versteckt, wartend). False bei Aufruffehler -
  dann greifen die uebrigen Stopp-/Loeschmechanismen weiter. -ExecutionPolicy
  Bypass wirkt nur fuer diesen Aufruf (Inline-Command, keine Skriptdatei). }
function RunPowerShell(const Cmd: String): Boolean;
var
  rc: Integer;
begin
  Result := Exec(
    ExpandConstant('{sys}\WindowsPowerShell\v1.0\powershell.exe'),
    '-NoProfile -ExecutionPolicy Bypass -Command "' + Cmd + '"',
    '', SW_HIDE, ewWaitUntilTerminated, rc);
end;

{ Tatsaechliches Datenverzeichnis ermitteln: config.ini-Wert, sonst der gleiche
  Standard wie server_runtime._default_data_dir() (%PROGRAMDATA%\IT-Support-Tickets). }
function ResolveDataDir: String;
var
  d: String;
begin
  d := ReadDataDirFromConfig;
  if d = '' then
    d := ExpandConstant('{commonappdata}\IT-Support-Tickets');
  Result := RemoveBackslashUnlessRoot(d);
end;

{ PID aus server-status.json lesen (vom laufenden Server geschrieben). Leer,
  wenn keine Statusdatei da ist (= laeuft sauber beendet / lief nie). }
function ExtractPidFromStatus(const DataDir: String): String;
var
  raw: AnsiString;
  txt: String;
  i, n: Integer;
  ch: Char;
  started: Boolean;
begin
  Result := '';
  if not LoadStringFromFile(DataDir + '\server-status.json', raw) then
    Exit;
  txt := String(raw);
  i := Pos('"pid"', txt);
  if i = 0 then Exit;
  i := i + 5;
  n := Length(txt);
  while (i <= n) and (txt[i] <> ':') do Inc(i);  { bis zum Doppelpunkt }
  Inc(i);
  started := False;
  while i <= n do begin
    ch := txt[i];
    if (ch >= '0') and (ch <= '9') then begin
      Result := Result + ch;
      started := True;
    end else if started then
      Break;
    Inc(i);
  end;
end;

{ Einen evtl. noch laufenden Server (interaktiv ODER Dienst) ueber seine in
  server-status.json hinterlegte PID beenden - sonst bleiben venv-Dateien
  gesperrt und liessen sich nicht loeschen. Wichtig: der PID-Eintrag kann
  veraltet sein (Absturz/Hard-Kill -> Statusdatei nicht aufgeraeumt), und
  Windows verwendet PIDs wieder. Daher wird NUR beendet, wenn der PID aktuell
  noch zu einem Python-Prozess gehoert - sonst koennte ein fremder Prozess
  getroffen werden. }
procedure KillRunningServer(const DataDir: String);
var
  pid: String;
begin
  if DataDir = '' then Exit;
  pid := ExtractPidFromStatus(DataDir);
  if pid = '' then Exit;
  RunPowerShell(
    '$p = Get-Process -Id ' + pid + ' -ErrorAction SilentlyContinue; ' +
    'if ($p -and $p.ProcessName -match ''python'') ' +
    '{ Stop-Process -Id ' + pid + ' -Force -ErrorAction SilentlyContinue }');
end;

{ Alle noch laufenden Interpreter aus DIESEM venv beenden (z.B. eine offene
  Admin-Konsole oder ein Konsolenfenster), die sonst venv-Dateien gesperrt halten
  und das restlose Loeschen verhindern wuerden. Pfad-gebunden ueber
  ExecutablePath -> trifft ausschliesslich Prozesse aus <app>\venv, niemals ein
  fremdes Python. }
procedure KillVenvProcesses;
var
  venvPath, sq: String;
begin
  venvPath := ExpandConstant('{app}\venv');
  if not DirExists(venvPath) then Exit;
  sq := '''';  { ein einfaches Anfuehrungszeichen }
  RunPowerShell(
    'Get-CimInstance Win32_Process | Where-Object { $_.ExecutablePath -and ' +
    '$_.ExecutablePath.StartsWith(' + sq + AddBackslash(venvPath) + sq +
    ', [System.StringComparison]::OrdinalIgnoreCase) } | ' +
    'ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }');
end;

{ Windows-Dienst sauber anhalten und entfernen, BEVOR das venv geloescht wird. }
procedure UninstallService;
var
  rc: Integer;
begin
  { Zuerst - falls vorhanden - geordnet ueber das venv-Python (server.log-Flush,
    sauberes Schliessen). }
  if FileExists(ExpandConstant('{app}\venv\Scripts\python.exe')) then begin
    Exec(ExpandConstant('{app}\venv\Scripts\python.exe'),
         ExpandConstant('"{app}\win_service.py" stop'),
         ExpandConstant('{app}'), SW_HIDE, ewWaitUntilTerminated, rc);
    Exec(ExpandConstant('{app}\venv\Scripts\python.exe'),
         ExpandConstant('"{app}\win_service.py" remove'),
         ExpandConstant('{app}'), SW_HIDE, ewWaitUntilTerminated, rc);
  end;
  { Robustes Sicherheitsnetz ueber sc.exe (kein Python noetig, mit Warten/
    Wiederholen): entfernt den Dienst auch bei fehlendem/defektem venv und wartet,
    bis pythonservice.exe das venv freigegeben hat. Wiederverwendet die schon
    fuer die Installation definierte Routine. Bei nicht vorhandenem Dienst (1060)
    kehrt sie sofort zurueck. }
  StopAndRemoveService;
end;

{ True, wenn der Pfad innerhalb des Installationsordners <app> liegt. }
function IsInsideApp(const P: String): Boolean;
var
  appDir, pp: String;
begin
  Result := False;
  if P = '' then Exit;
  appDir := AddBackslash(ExpandConstant('{app}'));
  pp := AddBackslash(P);
  Result := (CompareText(Copy(pp, 1, Length(appDir)), appDir) = 0);
end;

{ Zwei Verzeichnispfade vergleichen (Gross-/Kleinschreibung egal, abschliessender
  Backslash egal). }
function SameDir(const A, B: String): Boolean;
begin
  Result := CompareText(RemoveBackslashUnlessRoot(A), RemoveBackslashUnlessRoot(B)) = 0;
end;

{ True, wenn der Pfad ein Wurzel-/System-/bekanntes Sonderverzeichnis ist, das
  NIEMALS rekursiv geloescht werden darf. Sicherheitsgurt vor DelTree des aus der
  config.ini gelesenen (und damit potenziell fehlkonfigurierten) DATA_DIR: ein
  Eintrag wie DATA_DIR=C:\ oder C:\Windows wuerde sonst beim Bestaetigen das
  ganze Laufwerk/Systemverzeichnis loeschen. }
function IsProtectedPath(const P: String): Boolean;
var
  np: String;
begin
  np := RemoveBackslashUnlessRoot(P);
  Result :=
    (np = '') or (Length(np) <= 3)   { leer oder Laufwerks-Wurzel wie C:\ }
    or SameDir(np, ExpandConstant('{sys}'))
    or SameDir(np, ExpandConstant('{win}'))
    or SameDir(np, ExpandConstant('{pf}'))
    or SameDir(np, ExpandConstant('{pf32}'))
    or SameDir(np, ExpandConstant('{commonpf}'))
    or SameDir(np, ExpandConstant('{commonappdata}'))
    or SameDir(np, ExpandConstant('{localappdata}'))
    or SameDir(np, ExpandConstant('{userappdata}'))
    or SameDir(np, ExpandConstant('{userprofile}'))
    or SameDir(np, ExpandConstant('{app}'));
end;

{ Den (nach dem Loeschen) leeren Eltern-Ordner des Datenverzeichnisses entfernen
  (z.B. ...\support-tickets, wenn DATA_DIR ...\support-tickets\data war).
  RemoveDir entfernt nur leere Ordner - vorhandener Fremdinhalt bleibt also
  unangetastet. Laufwerks-Wurzel, %PROGRAMDATA% und <app> werden nie angefasst. }
procedure RemoveEmptyParent(const Dir: String);
var
  parent: String;
begin
  parent := RemoveBackslashUnlessRoot(ExtractFileDir(RemoveBackslashUnlessRoot(Dir)));
  if (parent = '') or (Length(parent) <= 3) then Exit;
  if CompareText(parent, RemoveBackslashUnlessRoot(ExpandConstant('{commonappdata}'))) = 0 then Exit;
  if CompareText(parent, RemoveBackslashUnlessRoot(ExpandConstant('{app}'))) = 0 then Exit;
  RemoveDir(parent);
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  msg: String;
begin
  if CurUninstallStep = usUninstall then begin
    { config.ini existiert hier noch -> tatsaechliches Datenverzeichnis ermitteln. }
    UninstDataDir := ResolveDataDir;

    { Rueckfrage: sollen auch die gespeicherten Daten geloescht werden?
      Standard ist "Nein" (Daten behalten) - im Silent-Modus wird nicht gefragt
      und nichts geloescht. }
    UninstDeleteData := False;
    if DirExists(UninstDataDir) and (not UninstallSilent) then begin
      msg := 'Sollen auch die gespeicherten Daten (Tickets, Benutzerkonten und'
        + #13#10 + 'Protokoll) unwiderruflich geloescht werden?'
        + #13#10 + #13#10
        + 'Verzeichnis:' + #13#10 + '   ' + UninstDataDir
        + #13#10 + #13#10
        + 'Ja   = alles entfernen (Daten gehen unwiderruflich verloren)'
        + #13#10
        + 'Nein = Daten behalten (Standard - z.B. fuer eine spaetere Neuinstallation)';
      if MsgBox(msg, mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES then
        UninstDeleteData := True;
    end;

    { Laufenden Server beenden, offene venv-Interpreter (z.B. Admin-Konsole)
      beenden und den Dienst entfernen - alles VOR dem Loeschdurchlauf, damit
      keine venv-Datei mehr gesperrt ist. }
    KillRunningServer(UninstDataDir);
    KillVenvProcesses;
    UninstallService;
  end
  else if CurUninstallStep = usPostUninstall then begin
    { Datenverzeichnis nur auf ausdrueckliche Bestaetigung hin entfernen - und
      nur, wenn der Pfad KEIN Wurzel-/Systemverzeichnis ist (Schutz vor einem
      fehlkonfigurierten DATA_DIR in der config.ini, das sonst z.B. das ganze
      Laufwerk loeschen koennte). }
    if UninstDeleteData and (UninstDataDir <> '') and DirExists(UninstDataDir) then begin
      if IsProtectedPath(UninstDataDir) then
        MsgBox('Sicherheitsabbruch: Das konfigurierte Datenverzeichnis' + #13#10 +
               '   ' + UninstDataDir + #13#10 +
               'ist ein System- oder Wurzelverzeichnis und wird NICHT geloescht.' + #13#10 +
               'Bitte den Inhalt bei Bedarf manuell pruefen.', mbError, MB_OK)
      else begin
        DelTree(UninstDataDir, True, True, True);
        RemoveEmptyParent(UninstDataDir);
      end;
    end;

    { Die komplette restliche Programm-Ordnerstruktur entfernen (venv-Reste,
      __pycache__, durch bootstrap.cmd/installer_apply.py erzeugte Dateien ...),
      damit nichts zurueckbleibt. Ausnahme: die Daten liegen INNERHALB des
      Programmordners UND sollen erhalten bleiben - dann den Ordner stehen lassen
      (das venv/certs/config.ini hat der Loeschdurchlauf bereits entfernt).
      Die laufende unins000.exe kann sich nicht selbst loeschen; diese Restdatei
      und den dann leeren Ordner raeumt der Uninstaller nach seinem Ende weg. }
    if not ((not UninstDeleteData) and IsInsideApp(UninstDataDir)) then begin
      if DirExists(ExpandConstant('{app}')) then
        DelTree(ExpandConstant('{app}'), True, True, True);
    end;

    { Konnte das venv nicht entfernt werden, haelt fast immer noch ein offenes
      Fenster (Server/Konsole) Dateien gesperrt. Klar darauf hinweisen, statt
      stillschweigend Reste zu hinterlassen. (Die laufende unins000.exe selbst
      ist kein zuverlaessiges Signal - sie bleibt immer kurz gesperrt.) }
    if DirExists(ExpandConstant('{app}\venv')) and (not UninstallSilent) then
      MsgBox('Hinweis: Der Ordner' + #13#10 +
             '   ' + ExpandConstant('{app}\venv') + #13#10 +
             'konnte nicht vollstaendig entfernt werden - vermutlich ist noch ein' + #13#10 +
             'zugehoeriges Fenster (Server oder Admin-Konsole) geoeffnet.' + #13#10 + #13#10 +
             'Bitte alle Fenster der Anwendung schliessen und den Installations-' + #13#10 +
             'ordner danach manuell loeschen oder den Rechner neu starten.',
             mbInformation, MB_OK);
  end;
end;
