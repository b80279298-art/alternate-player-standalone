package com.b80279298.alternateplayer;

import android.os.Bundle;
import android.webkit.JavascriptInterface;

import androidx.core.view.WindowCompat;
import androidx.core.view.WindowInsetsCompat;
import androidx.core.view.WindowInsetsControllerCompat;

import com.getcapacitor.BridgeActivity;

public class MainActivity extends BridgeActivity {

    /** Bridge exposto ao JS como window.Tw5Fullscreen.setFullscreen(on/off). */
    public static class FullscreenBridge {
        private final MainActivity activity;

        FullscreenBridge(MainActivity activity) {
            this.activity = activity;
        }

        @JavascriptInterface
        public void setFullscreen(final boolean on) {
            activity.runOnUiThread(() -> {
                WindowInsetsControllerCompat controller = new WindowInsetsControllerCompat(
                        activity.getWindow(), activity.getWindow().getDecorView());
                if (on) {
                    controller.hide(WindowInsetsCompat.Type.systemBars());
                    controller.setSystemBarsBehavior(
                            WindowInsetsControllerCompat.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE);
                } else {
                    controller.show(WindowInsetsCompat.Type.systemBars());
                }
            });
        }
    }

    @Override
    public void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        // Edge-to-edge: conteudo desenha atras das barras e na area do recorte da camera.
        WindowCompat.setDecorFitsSystemWindows(getWindow(), false);
        try {
            getBridge().getWebView().addJavascriptInterface(new FullscreenBridge(this), "Tw5Fullscreen");
        } catch (Exception ignored) {
        }
    }
}
