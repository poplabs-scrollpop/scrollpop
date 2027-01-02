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

    @PluginMethod
    public void montar(final PluginCall call) {
        final String url = call.getString("url");
        final String marca = call.getString("marca");
        final String fim = call.getString("fim");
        if (url == null || marca == null || fim == null) {
            call.reject("faltam dados");
            return;
        }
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

    private static byte[] bytes(String dataUrl) {
        return Base64.decode(dataUrl.substring(dataUrl.indexOf(',') + 1), Base64.DEFAULT);
    }

    private static void baixar(String url, File destino) throws Exception {
        HttpURLConnection c = (HttpURLConnection) new URL(url).openConnection();
        c.setConnectTimeout(20000);
        c.setReadTimeout(60000);
        if (c.getResponseCode() != 200) throw new Exception("resposta " + c.getResponseCode());
        try (InputStream in = c.getInputStream(); OutputStream out = new FileOutputStream(destino)) {
            byte[] b = new byte[65536];
            int n;
            while ((n = in.read(b)) > 0) out.write(b, 0, n);
        } finally {
            c.disconnect();
        }
    }

    private void exportar(PluginCall call, File original, File telaFim, File saida, Bitmap figura) {
        try {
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

            new Transformer.Builder(getContext())
                    .setVideoMimeType(MimeTypes.VIDEO_H264)
                    .setAudioMimeType(MimeTypes.AUDIO_AAC)
                    .addListener(new Transformer.Listener() {
                        @Override
                        public void onCompleted(Composition c, ExportResult r) {
                            original.delete();
                            telaFim.delete();
                            JSObject o = new JSObject();
                            o.put("path", Uri.fromFile(saida).toString());
                            call.resolve(o);
                        }

                        @Override
                        public void onError(Composition c, ExportResult r, ExportException e) {
                            original.delete();
                            telaFim.delete();
                            saida.delete();
                            call.reject("nao deu para montar: " + e.getMessage());
                        }
                    })
                    .build()
                    .start(tudo, saida.getAbsolutePath());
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

G = "android/app/build.gradle"
g = open(G, encoding="utf-8").read()
if "media3-transformer" not in g:
    g += "\ndependencies {\n" + "".join(
        '    implementation "androidx.media3:media3-%s:1.8.0"\n' % n for n in ("common", "transformer", "effect")) + "}\n"
    open(G, "w", encoding="utf-8").write(g)
print("Marca nos videos: OK")
