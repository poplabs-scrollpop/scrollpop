# Coloca no app a função que grava a marca do ScrollPop nos vídeos baixados.
# Rodar dentro da pasta build (depois do "npx cap add android").
import glob, re, sys

main = glob.glob("android/app/src/main/java/**/MainActivity.java", recursive=True)
if not main:
    sys.exit("ERRO: MainActivity.java nao encontrado")
main = main[0]
pasta = main.rsplit("/", 1)[0]
s = open(main, encoding="utf-8").read()
pacote = re.search(r"package\s+([\w.]+);", s).group(1)

JAVA = r'''package PACOTE;

import android.content.ActivityNotFoundException;
import android.content.ClipData;
import android.content.Intent;
import androidx.core.content.FileProvider;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.net.Uri;
import android.util.Base64;
import androidx.annotation.OptIn;
import androidx.media3.common.Effect;
import androidx.media3.common.MediaItem;
import androidx.media3.common.MimeTypes;
import androidx.media3.common.OverlaySettings;
import androidx.media3.common.audio.AudioProcessor;
import androidx.media3.common.util.UnstableApi;
import androidx.media3.effect.BitmapOverlay;
import androidx.media3.effect.OverlayEffect;
import androidx.media3.effect.Presentation;
import androidx.media3.effect.StaticOverlaySettings;
import androidx.media3.effect.TextureOverlay;
import androidx.media3.transformer.Composition;
import androidx.media3.transformer.EditedMediaItem;
import androidx.media3.transformer.EditedMediaItemSequence;
import androidx.media3.transformer.Effects;
import androidx.media3.transformer.ExportException;
import androidx.media3.transformer.ExportResult;
import androidx.media3.transformer.ProgressHolder;
import android.os.Handler;
import android.os.Looper;
import androidx.media3.transformer.Transformer;
import com.getcapacitor.Plugin;
import com.getcapacitor.PluginCall;
import com.getcapacitor.PluginMethod;
import com.getcapacitor.JSObject;
import com.getcapacitor.annotation.CapacitorPlugin;
import com.google.common.collect.ImmutableList;
import java.io.File;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;

@OptIn(markerClass = UnstableApi.class)
@CapacitorPlugin(name = "MarcaVideo")
public class MarcaVideoPlugin extends Plugin {

    private volatile boolean cancelado;
    private Transformer atual;
    private PluginCall chamada;
    private final Handler tela = new Handler(Looper.getMainLooper());

    private void progresso(int p) {
        JSObject o = new JSObject();
        o.put("p", p);
        notifyListeners("progresso", o);
    }

    @PluginMethod
    public void cancelar(PluginCall call) {
        cancelado = true;
        tela.post(() -> {
            if (atual != null) {
                atual.cancel();
                atual = null;
                if (chamada != null) chamada.reject("cancelado");
                chamada = null;
            }
            call.resolve();
        });
    }

    @PluginMethod
    public void montar(final PluginCall call) {
        final String url = call.getString("url");
        final String marca = call.getString("marca");
        final String fim = call.getString("fim");
        if (url == null || marca == null || fim == null) {
            call.reject("faltam dados");
            return;
        }
        cancelado = false;
        new Thread(() -> {
            try {
                File dir = getContext().getCacheDir();
                File[] velhos = dir.listFiles((d, n) -> n.startsWith("sp_baixar_"));
                if (velhos != null) for (File f : velhos) f.delete();
                long id = System.currentTimeMillis();
                File original = new File(dir, "sp_baixar_" + id + "_original.mp4");
                File telaFim = new File(dir, "sp_baixar_" + id + "_fim.png");
                File saida = new File(dir, "sp_baixar_" + id + ".mp4");
                baixar(url, original);
                try (OutputStream o = new FileOutputStream(telaFim)) {
                    o.write(bytes(fim));
                }
                byte[] m = bytes(marca);
                Bitmap figura = BitmapFactory.decodeByteArray(m, 0, m.length);
                getActivity().runOnUiThread(() -> exportar(call, original, telaFim, saida, figura));
            } catch (Exception e) {
                call.reject("nao deu para baixar: " + e.getMessage());
            }
        }).start();
    }

    // manda o vídeo já baixado para outro app (WhatsApp, Instagram...)
    @PluginMethod
    public void enviar(PluginCall call) {
        try {
            File f = new File(Uri.parse(call.getString("path")).getPath());
            Uri u = FileProvider.getUriForFile(getContext(), getContext().getPackageName() + ".fileprovider", f);
            Intent i = new Intent(Intent.ACTION_SEND);
            i.setType("video/mp4");
            i.putExtra(Intent.EXTRA_STREAM, u);
            i.setClipData(ClipData.newRawUri("", u));
            i.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
            String pacote = call.getString("pacote");
            if (pacote != null && !pacote.isEmpty()) i.setPackage(pacote);
            else i = Intent.createChooser(i, "Compartilhar com");
            getActivity().startActivity(i);
            call.resolve();
        } catch (ActivityNotFoundException e) {
            call.reject("sem_app");
        } catch (Exception e) {
            call.reject("nao deu para enviar: " + e.getMessage());
        }
    }

    // entrega os ícones oficiais dos apps instalados no celular
    @PluginMethod
    public void icones(PluginCall call) {
        com.getcapacitor.JSArray pacotes = call.getArray("pacotes", new com.getcapacitor.JSArray());
        android.content.pm.PackageManager pm = getContext().getPackageManager();
        JSObject lista = new JSObject();
        for (int i = 0; i < pacotes.length(); i++) {
            String pacote = pacotes.optString(i);
            try {
                android.graphics.drawable.Drawable d = pm.getApplicationIcon(pacote);
                Bitmap b = Bitmap.createBitmap(144, 144, Bitmap.Config.ARGB_8888);
                d.setBounds(0, 0, 144, 144);
                d.draw(new android.graphics.Canvas(b));
                java.io.ByteArrayOutputStream out = new java.io.ByteArrayOutputStream();
                b.compress(Bitmap.CompressFormat.PNG, 100, out);
                lista.put(pacote, Base64.encodeToString(out.toByteArray(), Base64.NO_WRAP));
            } catch (android.content.pm.PackageManager.NameNotFoundException e) {
                // não instalado: o app mostra a letra
            }
        }
        JSObject resposta = new JSObject();
        resposta.put("icones", lista);
        call.resolve(resposta);
    }

    private static byte[] bytes(String dataUrl) {
        return Base64.decode(dataUrl.substring(dataUrl.indexOf(',') + 1), Base64.DEFAULT);
    }

    private void baixar(String url, File destino) throws Exception {
        HttpURLConnection c = (HttpURLConnection) new URL(url).openConnection();
        c.setConnectTimeout(20000);
        c.setReadTimeout(60000);
        if (c.getResponseCode() != 200) throw new Exception("resposta " + c.getResponseCode());
        try (InputStream in = c.getInputStream(); OutputStream out = new FileOutputStream(destino)) {
            byte[] b = new byte[65536];
            int n, antes = -1;
            long total = c.getContentLength(), feito = 0;
            while ((n = in.read(b)) > 0) {
                if (cancelado) throw new Exception("cancelado");
                out.write(b, 0, n);
                feito += n;
                int p = total > 0 ? (int) (feito * 40 / total) : 0;
                if (p != antes) progresso(antes = p);
            }
        } finally {
            c.disconnect();
        }
    }

    private void exportar(PluginCall call, File original, File telaFim, File saida, Bitmap figura) {
        try {
            if (cancelado) {
                call.reject("cancelado");
                return;
            }
            Effect tamanho = Presentation.createForWidthAndHeight(720, 1280, Presentation.LAYOUT_SCALE_TO_FIT);

            // a marca troca de canto a cada 5 segundos
            final OverlaySettings emCima = new StaticOverlaySettings.Builder()
                    .setBackgroundFrameAnchor(0.95f, 0.86f).setOverlayFrameAnchor(1f, 1f).build();
            final OverlaySettings embaixo = new StaticOverlaySettings.Builder()
                    .setBackgroundFrameAnchor(-0.95f, -0.80f).setOverlayFrameAnchor(-1f, -1f).build();
            BitmapOverlay selo = new BitmapOverlay() {
                @Override
                public Bitmap getBitmap(long t) {
                    return figura;
                }

                @Override
                public OverlaySettings getOverlaySettings(long t) {
                    return (t / 5000000L) % 2 == 0 ? emCima : embaixo;
                }
            };

            EditedMediaItem video = new EditedMediaItem.Builder(MediaItem.fromUri(Uri.fromFile(original)))
                    .setEffects(new Effects(ImmutableList.<AudioProcessor>of(),
                            ImmutableList.<Effect>of(tamanho, new OverlayEffect(ImmutableList.<TextureOverlay>of(selo)))))
                    .build();

            MediaItem imagem = new MediaItem.Builder()
                    .setUri(Uri.fromFile(telaFim)).setImageDurationMs(3000).build();
            EditedMediaItem encerramento = new EditedMediaItem.Builder(imagem)
                    .setDurationUs(3000000).setFrameRate(30)
                    .setEffects(new Effects(ImmutableList.<AudioProcessor>of(), ImmutableList.<Effect>of(tamanho)))
                    .build();

            Composition tudo = new Composition.Builder(new EditedMediaItemSequence.Builder(video, encerramento).build()).build();

            final Transformer t = new Transformer.Builder(getContext())
                    .setVideoMimeType(MimeTypes.VIDEO_H264)
                    .setAudioMimeType(MimeTypes.AUDIO_AAC)
                    .addListener(new Transformer.Listener() {
                        @Override
                        public void onCompleted(Composition c, ExportResult r) {
                            atual = null;
                            original.delete();
                            telaFim.delete();
                            JSObject o = new JSObject();
                            o.put("path", Uri.fromFile(saida).toString());
                            call.resolve(o);
                        }

                        @Override
                        public void onError(Composition c, ExportResult r, ExportException e) {
                            atual = null;
                            original.delete();
                            telaFim.delete();
                            saida.delete();
                            call.reject("nao deu para montar: " + e.getMessage());
                        }
                    })
                    .build();
            atual = t;
            chamada = call;
            t.start(tudo, saida.getAbsolutePath());
            final ProgressHolder andamento = new ProgressHolder();
            tela.postDelayed(new Runnable() {
                @Override
                public void run() {
                    if (atual != t) return;
                    if (t.getProgress(andamento) == Transformer.PROGRESS_STATE_AVAILABLE)
                        progresso(40 + andamento.progress * 59 / 100);
                    tela.postDelayed(this, 400);
                }
            }, 400);
        } catch (Exception e) {
            call.reject("nao deu para montar: " + e.getMessage());
        }
    }
}
'''
open(pasta + "/MarcaVideoPlugin.java", "w", encoding="utf-8").write(JAVA.replace("PACOTE", pacote))

# liga a função no app
REG = "registerPlugin(MarcaVideoPlugin.class);"
if REG not in s:
    if "super.onCreate(" in s:
        s = s.replace("super.onCreate(", REG + "\n        super.onCreate(", 1)
    else:
        metodo = ("\n    @Override\n    public void onCreate(android.os.Bundle estado) {\n        "
                  + REG + "\n        super.onCreate(estado);\n    }\n")
        s, n = re.subn(r"(class\s+MainActivity\s+extends\s+BridgeActivity\s*\{)", lambda m: m.group(1) + metodo, s)
        if not n:
            sys.exit("ERRO: nao consegui ligar a marca no MainActivity")
    open(main, "w", encoding="utf-8").write(s)

# deixa o app enxergar os apps de compartilhar (Android 11 ou mais novo)
A = "android/app/src/main/AndroidManifest.xml"
x = open(A, encoding="utf-8").read()
PACOTES = ["com.whatsapp", "com.whatsapp.w4b", "com.instagram.android", "org.telegram.messenger", "com.facebook.katana"]
if 'android:name="com.whatsapp.w4b"' not in x:
    q = "<queries>" + "".join('<package android:name="%s" />' % p for p in PACOTES) + "</queries>\n    "
    x = x.replace("<application", q + "<application", 1)
    open(A, "w", encoding="utf-8").write(x)

G = "android/app/build.gradle"
g = open(G, encoding="utf-8").read()
if "media3-transformer" not in g:
    g += "\ndependencies {\n" + "".join(
        '    implementation "androidx.media3:media3-%s:1.8.0"\n' % n for n in ("common", "transformer", "effect")) + "}\n"
    open(G, "w", encoding="utf-8").write(g)
print("Marca nos videos: OK")
