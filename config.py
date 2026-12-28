# Alle Einstellungen an einer Stelle.

# --- Strom sparen ---
CPU_MHZ = 80            # 80 reicht voellig, 240 braucht ~3x mehr Strom
MINUTE_STEP = 1         # Anzeige alle N Minuten (1-15), solange die App keine Zeitfenster geschickt hat
FULL_REFRESH_EVERY = 30 # alle N Updates ein "grosses" Displayblinken gegen Geisterbilder
LOW_BATT_V = 3.3        # darunter: Hinweis zeigen und nur noch auf Tasten warten

# --- Abgleich mit dem Handy (Bluetooth) ---
SYNC_MINUTES = 60       # Standard-Intervall. Die App kann es aendern (gespeichert in data.json). 0 = aus
SYNC_WINDOW_S = 15      # so lange wartet die Uhr bei jedem Abgleich auf das Handy

# --- Pins (Watchy V2). Bei anderer Version hier aendern. ---
PIN_SDA, PIN_SCL = 21, 22
PIN_RTC_INT = 27
PIN_VIB = 13
PIN_BATT = 34           # Spannungsteiler 1:2
PIN_MENU, PIN_BACK, PIN_UP, PIN_DOWN = 26, 25, 35, 4   # Tasten sind aktiv HIGH
PIN_EPD_CS, PIN_EPD_DC, PIN_EPD_RES, PIN_EPD_BUSY = 5, 10, 9, 19
PIN_SCK, PIN_MOSI = 18, 23
