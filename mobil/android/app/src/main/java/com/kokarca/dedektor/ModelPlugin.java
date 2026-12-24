package com.kokarca.dedektor;

import ai.onnxruntime.OnnxTensor;
import ai.onnxruntime.OrtEnvironment;
import ai.onnxruntime.OrtSession;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.util.Base64;
import com.getcapacitor.JSArray;
import com.getcapacitor.JSObject;
import com.getcapacitor.Plugin;
import com.getcapacitor.PluginCall;
import com.getcapacitor.PluginMethod;
import com.getcapacitor.annotation.CapacitorPlugin;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.FloatBuffer;
import java.util.Collections;
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/** Kokarca modelini telefonun işlemcisinde doğrudan çalıştırır (ONNX Runtime). WebView içindeki tek iş parçacıklı WASM'den hızlıdır. */
@CapacitorPlugin(name = "Model")
public class ModelPlugin extends Plugin {
    private final ExecutorService worker = Executors.newSingleThreadExecutor();
    private final Map<String, OrtSession> sessions = new HashMap<>(); // yalnızca worker içinde kullanılır
    /** Telefonlardaki yavaş çekirdekleri beklememek için en çok 4 iş parçacığı */
    private final int threads = Math.max(1, Math.min(4, Runtime.getRuntime().availableProcessors() / 2));

    private OrtSession session(String name) throws Exception {
        OrtSession s = sessions.get(name);
        if (s != null) return s;
        if (!name.matches("[A-Za-z0-9_]+")) throw new IOException("model adı geçersiz");
        ByteArrayOutputStream buf = new ByteArrayOutputStream(1 << 20);
        try (InputStream in = getContext().getAssets().open("public/models/" + name + ".onnx")) {
            byte[] b = new byte[1 << 16];
            for (int n; (n = in.read(b)) > 0; ) buf.write(b, 0, n);
        }
        try (OrtSession.SessionOptions o = new OrtSession.SessionOptions()) {
            o.setIntraOpNumThreads(threads);
            o.setOptimizationLevel(OrtSession.SessionOptions.OptLevel.ALL_OPT);
            OrtEnvironment env = OrtEnvironment.getEnvironment();
            env.setTelemetry(false); // kullanım verisi gönderilmez
            s = env.createSession(buf.toByteArray(), o);
        }
        sessions.put(name, s);
        return s;
    }

    @PluginMethod
    public void hazirla(PluginCall call) {
        worker.execute(() -> {
            try { session(call.getString("model", "")); call.resolve(new JSObject().put("threads", threads)); }
            catch (Throwable e) { call.reject("model açılamadı: " + e.getMessage()); }
        });
    }

    /** jpeg: size×size kare tuval (base64). Dönen "kutular": eşiği geçen her aday için cx, cy, w, h, sınıf, güven (tuval pikseli). */
    @PluginMethod
    public void calistir(PluginCall call) {
        worker.execute(() -> {
            try {
                String jpeg = call.getString("jpeg");
                int S = call.getInt("size", 640);
                float conf = call.getFloat("conf", 0.25f);
                if (jpeg == null) throw new IOException("görüntü eksik");
                OrtSession s = session(call.getString("model", ""));
                byte[] raw = Base64.decode(jpeg, Base64.DEFAULT);
                Bitmap bm = BitmapFactory.decodeByteArray(raw, 0, raw.length);
                if (bm == null || bm.getWidth() != S || bm.getHeight() != S) throw new IOException("görüntü boyutu uymuyor");
                int n = S * S;
                int[] px = new int[n];
                bm.getPixels(px, 0, S, 0, 0, S, S);
                bm.recycle();
                float[] x = new float[3 * n];
                for (int i = 0; i < n; i++) {
                    int p = px[i];
                    x[i] = ((p >> 16) & 255) / 255f; x[n + i] = ((p >> 8) & 255) / 255f; x[2 * n + i] = (p & 255) / 255f;
                }
                FloatBuffer fb = ByteBuffer.allocateDirect(4 * x.length).order(ByteOrder.nativeOrder()).asFloatBuffer();
                fb.put(x); fb.rewind();
                long t0 = System.nanoTime();
                JSArray out = new JSArray();
                double ms;
                try (OnnxTensor t = OnnxTensor.createTensor(OrtEnvironment.getEnvironment(), fb, new long[] { 1, 3, S, S });
                     OrtSession.Result r = s.run(Collections.singletonMap(s.getInputNames().iterator().next(), t))) {
                    ms = (System.nanoTime() - t0) / 1e6;
                    float[][] o = ((float[][][]) r.get(0).getValue())[0];
                    for (int i = 0; i < o[0].length; i++) {
                        int c = 0;
                        for (int k = 1; k < o.length - 4; k++) if (o[4 + k][i] > o[4 + c][i]) c = k;
                        float v = o[4 + c][i];
                        if (v < conf) continue;
                        for (int k = 0; k < 4; k++) out.put((double) o[k][i]);
                        out.put(c); out.put((double) v);
                    }
                }
                call.resolve(new JSObject().put("kutular", out).put("ms", ms));
            } catch (Throwable e) { call.reject("model çalışmadı: " + e.getMessage()); }
        });
    }

    @Override
    protected void handleOnDestroy() {
        worker.execute(() -> { for (OrtSession s : sessions.values()) try { s.close(); } catch (Exception ignored) { } sessions.clear(); });
        worker.shutdown();
    }
}
