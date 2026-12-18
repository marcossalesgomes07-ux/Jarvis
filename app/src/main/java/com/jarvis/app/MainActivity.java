package com.jarvis.app;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.graphics.Color;
import android.net.Uri;
import android.os.Bundle;
import android.text.InputType;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.EditText;

public class MainActivity extends Activity {

    private WebView web;
    private Ponte ponte;
    private SharedPreferences prefs;

    @Override
    protected void onCreate(Bundle b) {
        super.onCreate(b);
        prefs = getSharedPreferences("jarvis", MODE_PRIVATE);
        getWindow().setStatusBarColor(Color.BLACK);
        getWindow().setNavigationBarColor(Color.BLACK);

        web = new WebView(this);
        web.setBackgroundColor(Color.BLACK);
        setContentView(web);

        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setMediaPlaybackRequiresUserGesture(false);

        ponte = new Ponte(this, web);
        web.addJavascriptInterface(ponte, "Android");

        // WebChromeClient padrão: habilita caixas de diálogo do JavaScript (a senha da interface usa prompt)
        web.setWebChromeClient(new WebChromeClient());
        web.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest r) {
                Uri u = r.getUrl();
                String host = Uri.parse(url()).getHost();
                if (host != null && host.equals(u.getHost())) return false;
                // links para fora do PC do Jarvis abrem no navegador (e nunca recebem a ponte)
                startActivity(new Intent(Intent.ACTION_VIEW, u));
                return true;
            }

            @Override
            public void onReceivedError(WebView v, WebResourceRequest r, WebResourceError e) {
                if (r.isForMainFrame()) {
                    v.loadDataWithBaseURL("about:blank", erroHtml(), "text/html", "UTF-8", null);
                }
            }
        });

        if (url().isEmpty()) pedirEndereco();
        else web.loadUrl(url());
    }

    String url() {
        return prefs.getString("url", "");
    }

    void recarregar() {
        if (!url().isEmpty()) web.loadUrl(url());
    }

    void pedirEndereco() {
        final EditText et = new EditText(this);
        et.setHint("192.168.0.10:5000");
        et.setText(url().replace("http://", ""));
        et.setSingleLine(true);
        et.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_URI);
        new AlertDialog.Builder(this)
                .setTitle("Endereço do Jarvis no PC")
                .setMessage("IP e porta que aparecem no terminal do jarvis.py (\"Interface no celular\"). "
                        + "Celular e PC precisam estar no mesmo Wi-Fi.")
                .setView(et)
                .setPositiveButton("Conectar", (d, w) -> {
                    String v = et.getText().toString().trim();
                    if (v.isEmpty()) return;
                    if (!v.startsWith("http")) v = "http://" + v;
                    prefs.edit().putString("url", v).apply();
                    web.loadUrl(v);
                })
                .setNegativeButton("Cancelar", null)
                .show();
    }

    private String erroHtml() {
        return "<html><body style='background:#000;color:#d3ece6;font-family:sans-serif;text-align:center;padding:60px 24px'>"
                + "<h2 style='color:#3dffb0;letter-spacing:.2em'>J.A.R.V.I.S.</h2>"
                + "<p>Não achei o Jarvis no PC.</p>"
                + "<p style='color:#5e7c79'>" + url() + "</p>"
                + "<p style='color:#5e7c79;font-size:14px'>Confira se o jarvis.py está rodando e se o celular está no mesmo Wi-Fi.</p>"
                + "<p><button onclick='Android.recarregar()' style='padding:12px 22px;border-radius:10px;border:1px solid #3dffb0;background:none;color:#3dffb0;font-size:16px'>Tentar de novo</button></p>"
                + "<p><button onclick='Android.mudarEndereco()' style='padding:12px 22px;border-radius:10px;border:1px solid #5e7c79;background:none;color:#5e7c79;font-size:16px'>Trocar endereço</button></p>"
                + "</body></html>";
    }

    @Override
    public void onRequestPermissionsResult(int code, String[] perms, int[] res) {
        super.onRequestPermissionsResult(code, perms, res);
        if (code == Ponte.REQ_MIC) {
            ponte.permissaoMic(res.length > 0 && res[0] == PackageManager.PERMISSION_GRANTED);
        }
    }

    @Override
    public void onBackPressed() {
        if (web.canGoBack()) web.goBack();
        else super.onBackPressed();
    }

    @Override
    protected void onDestroy() {
        ponte.liberar();
        web.destroy();
        super.onDestroy();
    }
}
