# Ajustes do Android do ScrollPop (roda dentro da pasta build, antes do "cap sync").
# Faz: tela de abertura so com o simbolo (estilo Kwai), icone padrao das notificacoes do Firebase
# e cor de fundo do app. Pode rodar varias vezes sem duplicar nada.
import shutil, re, os, json, zipfile

RES = "android/app/src/main/res"
MAN = "android/app/src/main/AndroidManifest.xml"
COR = "#000000"

os.makedirs(RES + "/values", exist_ok=True)
os.makedirs(RES + "/drawable", exist_ok=True)

# 1) cor da abertura
open(RES + "/values/splash_scrollpop.xml", "w", encoding="utf-8").write(
    '<?xml version="1.0" encoding="utf-8"?>\n<resources>\n    <color name="splash_scrollpop">' + COR + '</color>\n    <color name="sp_icone_fundo">#000000</color>\n</resources>\n')

# 2) simbolo da abertura: o S branco (o mesmo da notificacao), menor, para caber no circulo do Android 12+
d = ""
try:
    x = open("../ic_stat_scrollpop.xml", encoding="utf-8").read()
    d = re.search(r'pathData="([^"]*)"', x).group(1)
except Exception as e:
    print("sem ic_stat_scrollpop.xml:", e)
if d:
    open(RES + "/drawable/splash_logo.xml", "w", encoding="utf-8").write(
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<vector xmlns:android="http://schemas.android.com/apk/res/android"\n'
        '    android:width="96dp" android:height="96dp"\n'
        '    android:viewportWidth="40" android:viewportHeight="40">\n'
        '    <group android:translateX="8" android:translateY="8">\n'
        '        <path android:fillColor="#FFFFFFFF" android:fillType="evenOdd" android:pathData="' + d + '"/>\n'
        '    </group>\n</vector>\n')

# 2b) S colorido (novo) como imagem da abertura e do fundo da janela
try:
    if os.path.exists("../s-cor-1024.png"):
        os.makedirs(RES + "/drawable-nodpi", exist_ok=True)
        shutil.copy("../s-cor-1024.png", RES + "/drawable-nodpi/splash_logo.png")
        if os.path.exists("../s-cor-1024-t.png"):
            shutil.copy("../s-cor-1024-t.png", RES + "/drawable-nodpi/splash_logo_t.png")
        if os.path.exists(RES + "/drawable/splash_logo.xml"):
            os.remove(RES + "/drawable/splash_logo.xml")
        print("S colorido instalado na abertura")
except Exception as e:
    print("S colorido:", e)

# 3) estilo da abertura
p = RES + "/values/styles.xml"
if os.path.exists(p) and d:
    s = open(p, encoding="utf-8").read()
    m = re.search(r'<style name="AppTheme\.NoActionBarLaunch"[^>]*>.*?</style>', s, re.S)
    if m:
        blk = m.group(0)
        novo = re.sub(r'\s*<item name="(android:background|windowSplashScreenBackground|windowSplashScreenAnimatedIcon)">[^<]*</item>', '', blk)
        add = ('\n    <item name="android:background">@color/splash_scrollpop</item>'
               '\n    <item name="windowSplashScreenBackground">@color/splash_scrollpop</item>'
               '\n    <item name="windowSplashScreenAnimatedIcon">@drawable/splash_logo</item>\n')
        novo = novo.replace('</style>', add + '</style>')
        s = s.replace(blk, novo)
        open(p, "w", encoding="utf-8").write(s)
        print("abertura ajustada")
    else:
        print("estilo AppTheme.NoActionBarLaunch nao encontrado")

# 3c) permissoes de microfone/camera no manifesto (o WebView exige RECORD_AUDIO + MODIFY_AUDIO_SETTINGS para gravar audio)
try:
    m = open(MAN, encoding="utf-8").read()
    novas = ""
    for perm in ("RECORD_AUDIO", "MODIFY_AUDIO_SETTINGS", "CAMERA", "ACCESS_COARSE_LOCATION", "ACCESS_FINE_LOCATION", "POST_NOTIFICATIONS"):
        if "android.permission." + perm + '"' not in m:
            novas += '    <uses-permission android:name="android.permission.' + perm + '" />\n'
    for feat in ("android.hardware.microphone", "android.hardware.camera", "android.hardware.location.gps"):
        if feat not in m:
            novas += '    <uses-feature android:name="' + feat + '" android:required="false" />\n'
    if novas:
        m = m.replace("</manifest>", novas + "</manifest>")
        open(MAN, "w", encoding="utf-8").write(m)
        print("permissoes de audio/camera adicionadas")
except Exception as e:
    print("permissoes:", e)

# 3a) fundo da janela do app: cor + S no centro (o mesmo da abertura), para nao haver "buraco" ate o app desenhar
os.makedirs(RES + "/drawable", exist_ok=True)
open(RES + "/drawable/splash_fundo.xml", "w", encoding="utf-8").write(
    '<?xml version="1.0" encoding="utf-8"?>\n'
    '<layer-list xmlns:android="http://schemas.android.com/apk/res/android">\n'
    '    <item android:drawable="@color/splash_scrollpop"/>\n'
    '    <item android:gravity="center" android:width="215dp" android:height="215dp" android:drawable="@drawable/' + ('splash_logo_t' if os.path.exists(RES + '/drawable-nodpi/splash_logo_t.png') else 'splash_logo') + '"/>\n'
    '</layer-list>\n')
print("fundo da janela com S")

# 3b) impede o "modo escuro forcado" do Samsung/Android de remendar as cores do app
if os.path.exists(p):
    s = open(p, encoding="utf-8").read()
    def _fd(mm):
        b = mm.group(0)
        b = re.sub(r'\s*<item name="android:windowBackground">[^<]*</item>', '', b)
        wb = "@color/splash_scrollpop" if "Launch" in b.split(">")[0] else "@drawable/splash_fundo"
        b = b.replace("</style>", '    <item name="android:windowBackground">' + wb + '</item>\n</style>')
        if "forceDarkAllowed" not in b:
            b = b.replace("</style>", '    <item name="android:forceDarkAllowed">false</item>\n</style>')
        return b
    s2 = re.sub(r'<style name="AppTheme[^"]*"[^>]*>.*?</style>', _fd, s, flags=re.S)
    if s2 != s:
        open(p, "w", encoding="utf-8").write(s2)
        print("modo escuro forcado desligado")

# 4) icone e canal padrao das notificacoes do Firebase
if os.path.exists(MAN):
    t = open(MAN, encoding="utf-8").read()
    if "default_notification_icon" not in t:
        t = t.replace("</application>",
            '<meta-data android:name="com.google.firebase.messaging.default_notification_icon" android:resource="@drawable/ic_stat_scrollpop"/>'
            '<meta-data android:name="com.google.firebase.messaging.default_notification_channel_id" android:value="lembretes"/></application>')
        open(MAN, "w", encoding="utf-8").write(t)
        print("manifesto: icone das notificacoes")

# 5) cor de fundo do app (sem piscar branco)
try:
    c = json.load(open("capacitor.config.json", encoding="utf-8"))
    c["backgroundColor"] = COR
    json.dump(c, open("capacitor.config.json", "w", encoding="utf-8"), indent=2)
    print("capacitor.config: backgroundColor")
except Exception as e:
    print("capacitor.config:", e)

# 6) icone do app (o S): instala direto, sem depender do passo "Icone do app"
try:
    z = zipfile.ZipFile("../icones-android.zip")
    z.extractall(RES)
    os.makedirs(RES + "/mipmap-anydpi-v26", exist_ok=True)
    xml = ('<?xml version="1.0" encoding="utf-8"?>\n'
           '<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">\n'
           '    <background android:drawable="@color/sp_icone_fundo"/>\n'
           '    <foreground android:drawable="@mipmap/sp_fg"/>\n'
           '</adaptive-icon>\n')
    for n in ("ic_launcher.xml", "ic_launcher_round.xml"):
        open(RES + "/mipmap-anydpi-v26/" + n, "w", encoding="utf-8").write(xml)
    print("icone do app: S instalado")
except Exception as e:
    print("icone do app: nao instalado (", e, ")")
