package com.kokarca.dedektor;

import android.app.Activity;
import android.content.ClipData;
import android.content.Context;
import android.content.Intent;
import android.net.Uri;
import android.print.PrintAttributes;
import android.print.PrintManager;
import android.speech.RecognizerIntent;
import android.speech.tts.TextToSpeech;
import android.util.Base64;
import android.view.WindowManager;
import androidx.activity.result.ActivityResult;
import androidx.core.content.FileProvider;
import com.getcapacitor.JSObject;
import com.getcapacitor.Plugin;
import com.getcapacitor.PluginCall;
import com.getcapacitor.PluginMethod;
import com.getcapacitor.annotation.ActivityCallback;
import com.getcapacitor.annotation.CapacitorPlugin;
import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.OutputStream;
import java.util.ArrayList;
import java.util.Locale;

/** WebView'in yapamadıkları: dosyayı seçilen yere kaydetme, paylaşma, yazdırma, ekranı açık tutma. Ek izin gerektirmez. */
@CapacitorPlugin(name = "Cihaz")
public class CihazPlugin extends Plugin {

    /** Android'in "nereye kaydedilsin" penceresi; uygulama yalnızca seçilen dosyaya yazabilir. */
    @PluginMethod
    public void kaydet(PluginCall call) {
        if (call.getString("name") == null || call.getString("data") == null) { call.reject("dosya eksik"); return; }
        Intent i = new Intent(Intent.ACTION_CREATE_DOCUMENT);
        i.addCategory(Intent.CATEGORY_OPENABLE);
        i.setType(call.getString("mime", "application/octet-stream"));
        i.putExtra(Intent.EXTRA_TITLE, call.getString("name"));
        startActivityForResult(call, i, "yaz");
    }

    @ActivityCallback
    private void yaz(PluginCall call, ActivityResult r) {
        if (call == null) return;
        Uri uri = r.getResultCode() == Activity.RESULT_OK && r.getData() != null ? r.getData().getData() : null;
        JSObject out = new JSObject();
        if (uri != null) {
            try (OutputStream o = getContext().getContentResolver().openOutputStream(uri, "wt")) {
                o.write(Base64.decode(call.getString("data"), Base64.DEFAULT));
            } catch (IOException | RuntimeException e) { call.reject("dosya kaydedilemedi", e); return; }
        }
        call.resolve(out.put("ok", uri != null));
    }

    @PluginMethod
    public void paylas(PluginCall call) {
        String name = call.getString("name"), data = call.getString("data");
        if (name == null || data == null) { call.reject("dosya eksik"); return; }
        File dir = new File(getContext().getCacheDir(), "paylas"), f = new File(dir, new File(name).getName());
        dir.mkdirs();
        try (FileOutputStream o = new FileOutputStream(f)) { o.write(Base64.decode(data, Base64.DEFAULT)); }
        catch (IOException | RuntimeException e) { call.reject("dosya hazırlanamadı", e); return; }
        Uri uri = FileProvider.getUriForFile(getContext(), getContext().getPackageName() + ".fileprovider", f);
        Intent i = new Intent(Intent.ACTION_SEND);
        i.setType(call.getString("mime", "application/octet-stream"));
        i.putExtra(Intent.EXTRA_STREAM, uri);
        i.putExtra(Intent.EXTRA_TEXT, call.getString("text", ""));
        i.setClipData(ClipData.newRawUri("", uri));
        i.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
        getActivity().startActivity(Intent.createChooser(i, null));
        call.resolve();
    }

    @PluginMethod
    public void yazdir(PluginCall call) {
        String name = call.getString("name", "Kokarca Dedektörü");
        getActivity().runOnUiThread(() -> {
            PrintManager pm = (PrintManager) getActivity().getSystemService(Context.PRINT_SERVICE);
            if (pm == null) { call.reject("bu telefonda yazdırma yok"); return; }
            pm.print(name, getBridge().getWebView().createPrintDocumentAdapter(name),
                new PrintAttributes.Builder().setMediaSize(PrintAttributes.MediaSize.ISO_A4).build());
            call.resolve();
        });
    }

    private TextToSpeech tts;
    private boolean ttsReady;

    /** Yazıyı sesli okur. "ekle" verilmezse okunmakta olan söz kesilir. */
    @PluginMethod
    public void soyle(PluginCall call) {
        String text = call.getString("text", ""), lang = call.getString("dil", "tr");
        getActivity().runOnUiThread(() -> {
            if (tts == null) tts = new TextToSpeech(getContext(), st -> { ttsReady = st == TextToSpeech.SUCCESS; speak(call, text, lang); });
            else speak(call, text, lang);
        });
    }

    private void speak(PluginCall call, String text, String lang) {
        if (!ttsReady || tts.setLanguage(new Locale(lang)) < TextToSpeech.LANG_AVAILABLE) { call.reject("telefonda bu dilde sesli okuma yok"); return; }
        tts.speak(text, TextToSpeech.QUEUE_FLUSH, null, "kokarca");
        call.resolve();
    }

    @PluginMethod
    public void sus(PluginCall call) { if (tts != null) tts.stop(); call.resolve(); }

    /** Telefonun kendi "konuşun" penceresi; uygulama mikrofon izni istemez. */
    @PluginMethod
    public void dinle(PluginCall call) {
        Intent i = new Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH);
        i.putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM);
        i.putExtra(RecognizerIntent.EXTRA_LANGUAGE, "en".equals(call.getString("dil")) ? "en-US" : "tr-TR");
        try { startActivityForResult(call, i, "duydu"); }
        catch (android.content.ActivityNotFoundException e) { call.reject("Bu telefonda konuşmayı yazıya çeviren uygulama yok"); }
    }

    @ActivityCallback
    private void duydu(PluginCall call, ActivityResult r) {
        if (call == null) return;
        ArrayList<String> x = r.getData() == null ? null : r.getData().getStringArrayListExtra(RecognizerIntent.EXTRA_RESULTS);
        call.resolve(new JSObject().put("text", x == null || x.isEmpty() ? "" : x.get(0)));
    }

    @Override
    protected void handleOnDestroy() { if (tts != null) { tts.shutdown(); tts = null; } }

    @PluginMethod
    public void ekranAcik(PluginCall call) {
        boolean on = Boolean.TRUE.equals(call.getBoolean("on", false));
        getActivity().runOnUiThread(() -> {
            if (on) getActivity().getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
            else getActivity().getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
            call.resolve();
        });
    }
}
