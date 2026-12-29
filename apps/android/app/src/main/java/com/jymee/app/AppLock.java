package com.jymee.app;

import static androidx.biometric.BiometricManager.Authenticators.BIOMETRIC_WEAK;
import static androidx.biometric.BiometricManager.Authenticators.DEVICE_CREDENTIAL;

import android.content.Context;
import android.content.SharedPreferences;
import android.os.Build;
import android.os.SystemClock;
import android.view.View;
import android.view.ViewGroup;
import android.webkit.WebView;
import androidx.activity.OnBackPressedCallback;
import androidx.annotation.NonNull;
import androidx.biometric.BiometricManager;
import androidx.biometric.BiometricPrompt;
import androidx.core.content.ContextCompat;
import com.getcapacitor.JSObject;
import com.getcapacitor.Plugin;
import com.getcapacitor.PluginCall;
import com.getcapacitor.PluginMethod;
import com.getcapacitor.annotation.CapacitorPlugin;

/**
 * Covers the screens until the person passes the phone's own fingerprint, face or PIN check, if
 * they turned that on. It keeps the app private from someone holding the unlocked phone. The
 * screens go on working beneath, so a location check-in is not held up.
 */
@CapacitorPlugin(name = "AppLock")
public class AppLock extends Plugin {

    /** Long enough to read a code or pay in another app without being asked again. */
    private static final long AWAY_MILLIS = 60_000;

    private static final int PHONE_CHECK = BIOMETRIC_WEAK | DEVICE_CREDENTIAL;

    private long leftAtMillis = -AWAY_MILLIS;
    private boolean mustAsk = false;
    private View cover;

    /** Going back from the cover leaves the app. */
    private final OnBackPressedCallback leaveApp = new OnBackPressedCallback(true) {
        @Override
        public void handleOnBackPressed() {
            getActivity().moveTaskToBack(true);
        }
    };

    @Override
    public void load() {
        hideFromRecentApps(isOn());
    }

    @Override
    protected void handleOnStop() {
        // Counts while the phone sleeps, and does not follow a changed clock.
        leftAtMillis = SystemClock.elapsedRealtime();
    }

    @Override
    protected void handleOnStart() {
        boolean wasAway = SystemClock.elapsedRealtime() - leftAtMillis >= AWAY_MILLIS;
        // Someone who has since removed the phone's own lock has nothing to be asked for.
        if (wasAway && isOn() && canAsk() && cover == null) {
            showCover();
            mustAsk = true;
        }
    }

    @Override
    protected void handleOnResume() {
        // Only once: on some phones the check itself pauses the app, and asking on every return
        // would trap a person who cancels it.
        if (!mustAsk) return;
        mustAsk = false;
        ask(this::removeCover, () -> {});
    }

    @PluginMethod
    public void get(PluginCall call) {
        call.resolve(new JSObject().put("isOn", isOn()));
    }

    /** Turns the lock on or off once the person passes the check, so nobody else can do either. */
    @PluginMethod
    public void set(PluginCall call) {
        boolean isOn = Boolean.TRUE.equals(call.getBoolean("isOn"));
        if (!canAsk()) {
            call.reject("This phone has no screen lock", "NO_PHONE_LOCK");
            return;
        }
        getBridge().executeOnMainThread(() ->
            ask(
                () -> {
                    choices().edit().putBoolean("isOn", isOn).apply();
                    hideFromRecentApps(isOn);
                    get(call);
                },
                () -> call.reject("The check was not passed", "CANCELLED")
            )
        );
    }

    private SharedPreferences choices() {
        return getContext().getSharedPreferences("app_lock", Context.MODE_PRIVATE);
    }

    private boolean isOn() {
        return choices().getBoolean("isOn", false);
    }

    private boolean canAsk() {
        return BiometricManager.from(getContext()).canAuthenticate(PHONE_CHECK) == BiometricManager.BIOMETRIC_SUCCESS;
    }

    /** The phone's list of open apps shows a picture of the last screen. Android 12 and older
     * can only stop that by blocking the person's own screenshots too, so there it stays. */
    private void hideFromRecentApps(boolean isHidden) {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            getActivity().setRecentsScreenshotEnabled(!isHidden);
        }
    }

    private void ask(Runnable onPassed, Runnable onCancelled) {
        BiometricPrompt.AuthenticationCallback answer = new BiometricPrompt.AuthenticationCallback() {
            @Override
            public void onAuthenticationSucceeded(@NonNull BiometricPrompt.AuthenticationResult result) {
                onPassed.run();
            }

            @Override
            public void onAuthenticationError(int code, @NonNull CharSequence message) {
                onCancelled.run();
            }
        };
        new BiometricPrompt(getActivity(), ContextCompat.getMainExecutor(getContext()), answer).authenticate(
            new BiometricPrompt.PromptInfo.Builder()
                .setTitle(getContext().getString(R.string.lock_ask))
                .setAllowedAuthenticators(PHONE_CHECK)
                .build()
        );
    }

    private void showCover() {
        cover = getActivity().getLayoutInflater().inflate(R.layout.app_lock, null);
        cover.findViewById(R.id.unlock).setOnClickListener((button) -> ask(this::removeCover, () -> {}));
        getActivity().addContentView(
            cover,
            new ViewGroup.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT)
        );
        setScreensReachable(false);
        getActivity().getOnBackPressedDispatcher().addCallback(leaveApp);
    }

    private void removeCover() {
        if (cover == null) return;
        ((ViewGroup) cover.getParent()).removeView(cover);
        cover = null;
        setScreensReachable(true);
        leaveApp.remove();
    }

    /** The cover takes every touch; this keeps screen readers and keyboards out as well. */
    private void setScreensReachable(boolean isReachable) {
        WebView screens = getBridge().getWebView();
        screens.setFocusable(isReachable);
        screens.setFocusableInTouchMode(isReachable);
        screens.setImportantForAccessibility(
            isReachable ? View.IMPORTANT_FOR_ACCESSIBILITY_AUTO : View.IMPORTANT_FOR_ACCESSIBILITY_NO_HIDE_DESCENDANTS
        );
    }
}
