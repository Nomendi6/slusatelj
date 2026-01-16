# Slusatelj

Lokalna (offline) aplikacija za pretvaranje govora u tekst s automatskim kopiranjem u clipboard.

## Značajke

- Offline rad - nakon preuzimanja modela ne treba internet
- Podrška za hrvatski i engleski jezik
- Push-to-talk ili toggle način rada
- System tray ikona s vizualnom indikacijom stanja
- Automatsko kopiranje u clipboard

## Instalacija

```bash
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

## Pokretanje

```bash
python run.py
```

Pritisni `Ctrl+Shift+R` i drži dok govoriš. Tekst se automatski kopira u clipboard.

## Automatsko pokretanje na Windows

Da bi se Slusatelj automatski pokretao kod pokretanja sustava:

### Opcija 1: Startup folder (preporučeno)

1. Pritisni `Win + R`, upiši `shell:startup` i pritisni Enter
2. U otvorenom folderu kreiraj novi shortcut (desni klik → New → Shortcut)
3. Za lokaciju upiši:
   ```
   C:\v\projekti\moji\slusatelj\venv\Scripts\pythonw.exe C:\v\projekti\moji\slusatelj\run.py
   ```
   (Koristi `pythonw.exe` umjesto `python.exe` da se ne prikazuje konzola)
4. Imenuj shortcut "Slusatelj"

### Opcija 2: Task Scheduler (naprednije)

1. Otvori Task Scheduler (`Win + R` → `taskschd.msc`)
2. Klikni "Create Basic Task..."
3. Ime: "Slusatelj", Next
4. Trigger: "When I log on", Next
5. Action: "Start a program", Next
6. Program: `C:\v\projekti\moji\slusatelj\venv\Scripts\pythonw.exe`
7. Arguments: `C:\v\projekti\moji\slusatelj\run.py`
8. Start in: `C:\v\projekti\moji\slusatelj`
9. Finish

### Opcija 3: Registry (naprednije)

1. Pritisni `Win + R`, upiši `regedit` i pritisni Enter
2. Navigiraj do: `HKEY_CURRENT_USER\Software\Microsoft\Windows\CurrentVersion\Run`
3. Desni klik → New → String Value
4. Ime: `Slusatelj`
5. Vrijednost: `"C:\v\projekti\moji\slusatelj\venv\Scripts\pythonw.exe" "C:\v\projekti\moji\slusatelj\run.py"`

## Konfiguracija

Postavke se nalaze u `config/default_config.yaml`. Za custom postavke koristi:

```bash
python run.py -c moj_config.yaml
```

## CLI opcije

```
--language hr|en|auto   Jezik transkripcije
--model tiny|base|small|medium|large-v3   Whisper model
--mode push_to_talk|toggle   Način rada hotkeya
--list-devices   Prikaži dostupne mikrofone
-v   Verbose logging
```
