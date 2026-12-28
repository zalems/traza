package ar.com.alvatic.traza.tecnicos;

import android.Manifest;
import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.graphics.Color;
import android.net.Uri;
import android.os.Bundle;
import android.view.Gravity;
import android.view.View;
import android.webkit.CookieManager;
import android.webkit.GeolocationPermissions;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Button;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.TextView;
import android.widget.Toast;

/** La app de los técnicos: abre /app/ de traza. Lo que cambia en el servidor se ve sin reinstalar. */
public class Principal extends Activity {
    private static final int PEDIDO_UBICACION = 1;

    private WebView web;
    private View sinSenal;
    private boolean fallo;
    private String origenUbicacion;
    private GeolocationPermissions.Callback respuestaUbicacion;

    @Override
    protected void onCreate(Bundle guardado) {
        super.onCreate(guardado);
        web = new WebView(this);
        web.setBackgroundColor(Color.rgb(10, 17, 27));
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setAllowFileAccess(false);
        s.setAllowContentAccess(false);
        s.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        web.setWebViewClient(new Paginas());
        web.setWebChromeClient(new Permisos());

        sinSenal = pantallaSinSenal();
        sinSenal.setVisibility(View.GONE);
        FrameLayout todo = new FrameLayout(this);
        todo.addView(web);
        todo.addView(sinSenal);
        setContentView(todo);

        if (guardado == null || web.restoreState(guardado) == null) web.loadUrl(Destinos.INICIO);
    }

    private View pantallaSinSenal() {
        TextView texto = new TextView(this);
        texto.setText(R.string.sin_senal);
        texto.setTextColor(Color.WHITE);
        texto.setTextSize(18);
        texto.setGravity(Gravity.CENTER);
        Button otra = new Button(this);
        otra.setText(R.string.probar);
        otra.setOnClickListener(v -> {
            if (web.getUrl() == null) web.loadUrl(Destinos.INICIO);
            else web.reload();
        });
        LinearLayout l = new LinearLayout(this);
        l.setOrientation(LinearLayout.VERTICAL);
        l.setGravity(Gravity.CENTER);
        l.setPadding(48, 48, 48, 48);
        l.setBackgroundColor(Color.rgb(10, 17, 27));
        l.addView(texto);
        l.addView(otra, new LinearLayout.LayoutParams(LinearLayout.LayoutParams.WRAP_CONTENT, LinearLayout.LayoutParams.WRAP_CONTENT));
        return l;
    }

    private void abrirAfuera(String url) {
        boolean llamada = url.regionMatches(true, 0, "tel:", 0, 4);
        try {
            // Las llamadas se marcan, no se hacen solas.
            startActivity(new Intent(llamada ? Intent.ACTION_DIAL : Intent.ACTION_VIEW, Uri.parse(url)));
        } catch (ActivityNotFoundException e) {
            Toast.makeText(this, R.string.sin_programa, Toast.LENGTH_LONG).show();
        }
    }

    private class Paginas extends WebViewClient {
        @Override
        public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest pedido) {
            String url = pedido.getUrl().toString();
            Destinos.Donde donde = Destinos.de(url);
            if (donde == Destinos.Donde.ADENTRO) return false;
            if (donde == Destinos.Donde.AFUERA && pedido.isForMainFrame()) abrirAfuera(url);
            return true;
        }

        @Override
        public void onPageStarted(WebView v, String url, android.graphics.Bitmap icono) {
            fallo = false;
        }

        @Override
        public void onReceivedError(WebView v, WebResourceRequest pedido, WebResourceError error) {
            if (!pedido.isForMainFrame()) return;
            fallo = true;
            sinSenal.setVisibility(View.VISIBLE);
        }

        @Override
        public void onPageFinished(WebView v, String url) {
            if (!fallo) sinSenal.setVisibility(View.GONE);
            CookieManager.getInstance().flush(); // que la sesión no se pierda si Android cierra la app
        }
    }

    private class Permisos extends WebChromeClient {
        @Override
        public void onGeolocationPermissionsShowPrompt(String origen, GeolocationPermissions.Callback respuesta) {
            if (Destinos.de(origen) != Destinos.Donde.ADENTRO) {
                respuesta.invoke(origen, false, false);
            } else if (checkSelfPermission(Manifest.permission.ACCESS_FINE_LOCATION) == PackageManager.PERMISSION_GRANTED) {
                respuesta.invoke(origen, true, false);
            } else {
                origenUbicacion = origen;
                respuestaUbicacion = respuesta;
                requestPermissions(new String[] {Manifest.permission.ACCESS_FINE_LOCATION, Manifest.permission.ACCESS_COARSE_LOCATION},
                    PEDIDO_UBICACION);
            }
        }
    }

    @Override
    public void onRequestPermissionsResult(int pedido, String[] permisos, int[] dados) {
        super.onRequestPermissionsResult(pedido, permisos, dados);
        if (pedido != PEDIDO_UBICACION || respuestaUbicacion == null) return;
        boolean si = false;
        for (int d : dados) si |= d == PackageManager.PERMISSION_GRANTED;
        respuestaUbicacion.invoke(origenUbicacion, si, false);
        respuestaUbicacion = null;
    }

    @Override
    protected void onSaveInstanceState(Bundle b) {
        super.onSaveInstanceState(b);
        web.saveState(b);
    }

    @Override
    protected void onPause() {
        web.onPause();
        super.onPause();
    }

    @Override
    protected void onResume() {
        super.onResume();
        web.onResume();
    }

    @Override
    @SuppressWarnings("deprecation")
    public void onBackPressed() {
        if (web.canGoBack()) web.goBack();
        else super.onBackPressed();
    }

    @Override
    protected void onDestroy() {
        web.destroy();
        super.onDestroy();
    }
}
