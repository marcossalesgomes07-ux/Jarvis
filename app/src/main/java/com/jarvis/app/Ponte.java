package com.jarvis.app;

import android.Manifest;
import android.content.ActivityNotFoundException;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.content.pm.PackageManager;
import android.content.pm.ResolveInfo;
import android.hardware.camera2.CameraCharacteristics;
import android.hardware.camera2.CameraManager;
import android.net.Uri;
import android.os.BatteryManager;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.provider.AlarmClock;
import android.speech.RecognitionListener;
import android.speech.RecognizerIntent;
import android.speech.SpeechRecognizer;
import android.speech.tts.TextToSpeech;
import android.speech.tts.UtteranceProgressListener;
import android.webkit.JavascriptInterface;
import android.webkit.WebView;

import org.json.JSONObject;

import java.text.Normalizer;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** Ponte entre a interface web (objeto "Android" no JavaScript) e o celular. */
public class Ponte implements RecognitionListener {

    static final int REQ_MIC = 7;

    private final MainActivity act;
    private final WebView web;
    private final Handler h = new Handler(Looper.getMainLooper());

    private SpeechRecognizer sr;
    private TextToSpeech tts;
    private boolean ttsPronto = false;
    private boolean sempre = false;   // "Ouvir sempre" ligado
    private boolean falando = false;  // o Jarvis está falando: microfone pausado
    private String pendente = null;
    private String torchId = null;

    // ---- comandos que o celular entende (o resto vai para o PC) ----
    private static final Pattern P_LANT_ON = Pattern.compile("^(?:(?:ligar|acender|ativar|liga|acende)\\s+(?:a\\s+)?)?lanterna$");
    private static final Pattern P_LANT_OFF = Pattern.compile("^(?:desligar|apagar|desativar|desliga|apaga)\\s+(?:a\\s+)?lanterna$");
    private static final Pattern P_BATERIA = Pattern.compile("^(?:bateria|carga)\\s+(?:do\\s+)?(?:celular|telefone)$");
    private static final Pattern P_TIMER = Pattern.compile("^(?:temporizador|cronometro)\\s+(?:de\\s+|para\\s+)?(\\d+)\\s*(segundos?|seg|minutos?|min|horas?|h)$");
    private static final Pattern P_ALARME = Pattern.compile("^(?:alarme|despertador|acordar)\\s+(?:para\\s+|as\\s+)?(\\d{1,2})(?:[:h](\\d{2}))?\\s*(?:h|horas?)?$");
    private static final Pattern P_ROTA = Pattern.compile("^(?:navegar|rota|ir)\\s+(?:para|ate)\\s+(.+)$");
    private static final Pattern P_LIGAR = Pattern.compile("^(?:ligar|liga|chamar|chama)\\s+(?:para\\s+)?(.+)$");
    private static final Pattern P_ABRIR = Pattern.compile("^(?:abrir|abre|abra)\\s+(.+)$");

    Ponte(MainActivity act, WebView web) {
        this.act = act;
        this.web = web;
    }

    private static String sem(String s) {
        return Normalizer.normalize(s, Normalizer.Form.NFD).replaceAll("\\p{M}+", "").toLowerCase(Locale.ROOT).trim();
    }

    private void js(final String code) {
        h.post(() -> web.evaluateJavascript(code, null));
    }

    // =====================================================================
    //  Chamadas vindas do JavaScript
    // =====================================================================

    /** Tenta executar o comando no celular. Devolve a resposta, ou null se não for um comando do celular. */
    @JavascriptInterface
    public String executar(String texto) {
        try {
            String t = sem(texto);
            Matcher m;
            if (P_LANT_ON.matcher(t).matches()) return lanterna(true);
            if (P_LANT_OFF.matcher(t).matches()) return lanterna(false);
            if (P_BATERIA.matcher(t).matches()) return bateria();
            m = P_TIMER.matcher(t);
            if (m.matches()) return timer(Integer.parseInt(m.group(1)), m.group(2));
            m = P_ALARME.matcher(t);
            if (m.matches()) return alarme(Integer.parseInt(m.group(1)), m.group(2) == null ? 0 : Integer.parseInt(m.group(2)));
            m = P_ROTA.matcher(t);
            if (m.matches()) return rota(m.group(1));
            m = P_LIGAR.matcher(t);
            if (m.matches()) return ligar(m.group(1));
            m = P_ABRIR.matcher(t);
            if (m.matches()) return abrirApp(m.group(1));
        } catch (Exception e) {
            return "Erro no celular: " + e.getMessage();
        }
        return null;
    }

    @JavascriptInterface
    public void ouvirSempre(final boolean on) {
        h.post(() -> {
            sempre = on;
            if (on) iniciar();
            else if (sr != null) sr.cancel();
        });
    }

    /** O JavaScript avisa que está tocando áudio (voz da ElevenLabs): pausa/retoma o microfone. */
    @JavascriptInterface
    public void pausar(final boolean p) {
        h.post(() -> {
            falando = p;
            if (p) {
                if (sr != null) sr.cancel();
            } else {
                reiniciar(400);
            }
        });
    }

    @JavascriptInterface
    public void falar(final String t) {
        h.post(() -> falarUI(t));
    }

    @JavascriptInterface
    public String endereco() {
        return act.url();
    }

    @JavascriptInterface
    public void mudarEndereco() {
        act.runOnUiThread(act::pedirEndereco);
    }

    @JavascriptInterface
    public void recarregar() {
        act.runOnUiThread(act::recarregar);
    }

    // =====================================================================
    //  Ações do celular
    // =====================================================================

    private void iniciarAtividade(final Intent i) {
        i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
        act.runOnUiThread(() -> {
            try {
                act.startActivity(i);
            } catch (ActivityNotFoundException e) {
                js("window.__erroVoz && window.__erroVoz('Não achei um app para isso no celular.')");
            }
        });
    }

    private String lanterna(boolean on) throws Exception {
        CameraManager cm = (CameraManager) act.getSystemService(Context.CAMERA_SERVICE);
        if (torchId == null) {
            for (String id : cm.getCameraIdList()) {
                Boolean flash = cm.getCameraCharacteristics(id).get(CameraCharacteristics.FLASH_INFO_AVAILABLE);
                if (flash != null && flash) {
                    torchId = id;
                    break;
                }
            }
        }
        if (torchId == null) return "Este celular não tem lanterna.";
        cm.setTorchMode(torchId, on);
        return on ? "Lanterna ligada." : "Lanterna desligada.";
    }

    private String bateria() {
        Intent b = act.registerReceiver(null, new IntentFilter(Intent.ACTION_BATTERY_CHANGED));
        if (b == null) return "Não consegui ler a bateria.";
        int nivel = b.getIntExtra(BatteryManager.EXTRA_LEVEL, -1);
        int escala = b.getIntExtra(BatteryManager.EXTRA_SCALE, 100);
        boolean carregando = b.getIntExtra(BatteryManager.EXTRA_PLUGGED, 0) != 0;
        return "Bateria do celular: " + (nivel * 100 / escala) + "% (" + (carregando ? "carregando" : "na bateria") + ").";
    }

    private String timer(int n, String unidade) {
        int mult = unidade.startsWith("h") ? 3600 : unidade.startsWith("m") ? 60 : 1;
        int seg = n * mult;
        if (seg < 1 || seg > 86400) return "Tempo inválido para o temporizador.";
        Intent i = new Intent(AlarmClock.ACTION_SET_TIMER)
                .putExtra(AlarmClock.EXTRA_LENGTH, seg)
                .putExtra(AlarmClock.EXTRA_MESSAGE, "Jarvis")
                .putExtra(AlarmClock.EXTRA_SKIP_UI, true);
        iniciarAtividade(i);
        return "Temporizador de " + n + " " + unidade + " iniciado.";
    }

    private String alarme(int hora, int min) {
        if (hora > 23 || min > 59) return "Hora inválida para o alarme.";
        Intent i = new Intent(AlarmClock.ACTION_SET_ALARM)
                .putExtra(AlarmClock.EXTRA_HOUR, hora)
                .putExtra(AlarmClock.EXTRA_MINUTES, min)
                .putExtra(AlarmClock.EXTRA_MESSAGE, "Jarvis")
                .putExtra(AlarmClock.EXTRA_SKIP_UI, true);
        iniciarAtividade(i);
        return String.format(Locale.ROOT, "Alarme criado para %02d:%02d.", hora, min);
    }

    private String rota(final String destino) {
        final Intent nav = new Intent(Intent.ACTION_VIEW, Uri.parse("google.navigation:q=" + Uri.encode(destino)));
        nav.setPackage("com.google.android.apps.maps");
        nav.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
        act.runOnUiThread(() -> {
            try {
                act.startActivity(nav);
            } catch (ActivityNotFoundException e) {
                Intent geo = new Intent(Intent.ACTION_VIEW, Uri.parse("geo:0,0?q=" + Uri.encode(destino)));
                geo.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                try {
                    act.startActivity(geo);
                } catch (ActivityNotFoundException e2) {
                    js("window.__erroVoz && window.__erroVoz('Nenhum app de mapas instalado.')");
                }
            }
        });
        return "Abrindo a rota para " + destino + ".";
    }

    private String ligar(String alvo) {
        String numero = alvo.replaceAll("[^0-9+]", "");
        if (numero.length() >= 6) {
            iniciarAtividade(new Intent(Intent.ACTION_DIAL, Uri.parse("tel:" + Uri.encode(numero))));
            return "Discando " + numero + ".";
        }
        return "Ainda não leio seus contatos. Diga o número: \"ligar para 85 99999 0000\".";
    }

    /** Abre um app instalado pelo nome. Devolve null se não achar (aí o comando segue para o PC). */
    private String abrirApp(String nome) {
        PackageManager pm = act.getPackageManager();
        Intent main = new Intent(Intent.ACTION_MAIN, null).addCategory(Intent.CATEGORY_LAUNCHER);
        List<ResolveInfo> apps = pm.queryIntentActivities(main, 0);
        String alvo = sem(nome);
        ResolveInfo melhor = null;
        String rotuloMelhor = "";
        int pontos = 0;
        for (ResolveInfo r : apps) {
            String rotulo = r.loadLabel(pm).toString();
            String rot = sem(rotulo);
            int p = rot.equals(alvo) ? 3 : rot.startsWith(alvo) ? 2 : rot.contains(alvo) ? 1 : 0;
            if (p > pontos) {
                pontos = p;
                melhor = r;
                rotuloMelhor = rotulo;
            }
        }
        if (melhor == null) return null;
        Intent i = pm.getLaunchIntentForPackage(melhor.activityInfo.packageName);
        if (i == null) return null;
        iniciarAtividade(i);
        return "Abrindo " + rotuloMelhor + ".";
    }

    // =====================================================================
    //  Voz: reconhecimento (microfone nativo, sem bloqueio de http) e fala
    // =====================================================================

    private void iniciar() {
        if (falando) return;
        if (act.checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) {
            act.requestPermissions(new String[]{Manifest.permission.RECORD_AUDIO}, REQ_MIC);
            return;
        }
        if (!SpeechRecognizer.isRecognitionAvailable(act)) {
            sempre = false;
            js("window.__erroVoz && window.__erroVoz('Este celular não tem reconhecimento de voz instalado (app Google).')");
            return;
        }
        if (sr == null) {
            sr = SpeechRecognizer.createSpeechRecognizer(act);
            sr.setRecognitionListener(this);
        }
        Intent i = new Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH)
                .putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
                .putExtra(RecognizerIntent.EXTRA_LANGUAGE, "pt-BR")
                .putExtra(RecognizerIntent.EXTRA_PARTIAL_RESULTS, false);
        sr.startListening(i);
    }

    private void reiniciar(long ms) {
        h.postDelayed(() -> {
            if (sempre && !falando) iniciar();
        }, ms);
    }

    void permissaoMic(boolean ok) {
        if (ok && sempre) iniciar();
        else if (!ok) {
            sempre = false;
            js("window.__erroVoz && window.__erroVoz('Sem permissão do microfone.')");
        }
    }

    @Override public void onReadyForSpeech(Bundle p) { }
    @Override public void onBeginningOfSpeech() { }
    @Override public void onRmsChanged(float v) { }
    @Override public void onBufferReceived(byte[] b) { }
    @Override public void onEndOfSpeech() { }
    @Override public void onPartialResults(Bundle b) { }
    @Override public void onEvent(int t, Bundle b) { }

    @Override
    public void onError(int erro) {
        if (erro == SpeechRecognizer.ERROR_INSUFFICIENT_PERMISSIONS) {
            sempre = false;
            js("window.__erroVoz && window.__erroVoz('Sem permissão do microfone.')");
            return;
        }
        reiniciar(erro == SpeechRecognizer.ERROR_RECOGNIZER_BUSY ? 800 : 250);
    }

    @Override
    public void onResults(Bundle b) {
        ArrayList<String> l = b.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION);
        if (l != null && !l.isEmpty()) {
            js("window.__voz && window.__voz(" + JSONObject.quote(l.get(0)) + ")");
        }
        reiniciar(250);
    }

    /** Fala nativa do Android (reserva quando a ElevenLabs não está disponível). */
    private void falarUI(String t) {
        if (tts == null) {
            pendente = t;
            tts = new TextToSpeech(act, status -> {
                if (status != TextToSpeech.SUCCESS) return;
                tts.setLanguage(new Locale("pt", "BR"));
                tts.setOnUtteranceProgressListener(new UtteranceProgressListener() {
                    @Override public void onStart(String id) {
                        h.post(() -> {
                            falando = true;
                            if (sr != null) sr.cancel();
                        });
                    }
                    @Override public void onDone(String id) {
                        h.post(() -> {
                            falando = false;
                            reiniciar(400);
                        });
                    }
                    @Override public void onError(String id) {
                        onDone(id);
                    }
                });
                ttsPronto = true;
                if (pendente != null) {
                    String p = pendente;
                    pendente = null;
                    falarUI(p);
                }
            });
            return;
        }
        if (!ttsPronto) {
            pendente = t;
            return;
        }
        tts.speak(t, TextToSpeech.QUEUE_FLUSH, null, "jarvis");
    }

    void liberar() {
        sempre = false;
        if (sr != null) sr.destroy();
        if (tts != null) tts.shutdown();
    }
}
