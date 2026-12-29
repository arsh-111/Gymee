package com.jymee.app;

import android.net.Uri;
import android.os.Bundle;
import android.webkit.CookieManager;
import android.webkit.ServiceWorkerClient;
import android.webkit.ServiceWorkerController;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebView;
import androidx.activity.EdgeToEdge;
import com.getcapacitor.BridgeActivity;
import com.getcapacitor.BridgeWebViewClient;
import java.io.IOException;

/**
 * Shows the screens carried in the app under the website's own address, and sends only /api over
 * the network (docs/decisions/0003). To the screens and the server this is the website, so the
 * HTTP-only session cookies work and no other site is ever allowed to call the API (B11).
 */
public class MainActivity extends BridgeActivity {

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        registerPlugin(AppLock.class);
        registerPlugin(Printer.class);
        super.onCreate(savedInstanceState);
        EdgeToEdge.enable(this);
        bridge.setWebViewClient(
            new BridgeWebViewClient(bridge) {
                @Override
                public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest request) {
                    return answer(request);
                }
            }
        );
        // The worker that keeps offline copies (app-sw.js) asks here, not through the client above.
        ServiceWorkerController.getInstance().setServiceWorkerClient(
            new ServiceWorkerClient() {
                @Override
                public WebResourceResponse shouldInterceptRequest(WebResourceRequest request) {
                    return answer(request);
                }
            }
        );
    }

    /** A file from the app, or null to let the request go over the network. */
    private WebResourceResponse answer(WebResourceRequest request) {
        Uri url = request.getUrl();
        String path = url.getPath();
        boolean isOurs = (url.getScheme() + "://" + url.getAuthority()).equals(bridge.getLocalUrl());
        if (isOurs && path != null) {
            if (path.startsWith("/api/")) return null;
            if (path.length() > 1 && !path.contains(".")) {
                try {
                    return new WebResourceResponse("text/html", "utf-8", getAssets().open("public" + path + ".html"));
                } catch (IOException e) {
                    // Not a page of the app: Capacitor answers with the start page.
                }
            }
        }
        return bridge.getLocalServer().shouldInterceptRequest(request);
    }

    @Override
    public void onPause() {
        super.onPause();
        // Android writes cookies to disk every now and then, and may end the app once it is put
        // away. The server takes an old session cookie for a stolen one, so save the new one now.
        CookieManager.getInstance().flush();
    }
}
