package com.jymee.app;

import android.content.Context;
import android.print.PrintManager;
import com.getcapacitor.Plugin;
import com.getcapacitor.PluginCall;
import com.getcapacitor.PluginMethod;
import com.getcapacitor.annotation.CapacitorPlugin;

/** Opens the phone's own print screen. In an app, window.print() does nothing by itself. */
@CapacitorPlugin(name = "Printer")
public class Printer extends Plugin {

    @PluginMethod
    public void print(PluginCall call) {
        String name = getContext().getString(R.string.app_name);
        getBridge().executeOnMainThread(() -> {
            PrintManager phone = (PrintManager) getActivity().getSystemService(Context.PRINT_SERVICE);
            phone.print(name, getBridge().getWebView().createPrintDocumentAdapter(name), null);
            call.resolve();
        });
    }
}
