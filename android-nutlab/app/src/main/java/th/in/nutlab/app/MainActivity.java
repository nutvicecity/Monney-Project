package th.in.nutlab.app;

import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.graphics.Color;
import android.graphics.Insets;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.view.WindowInsets;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Button;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.TextView;
import android.window.OnBackInvokedCallback;
import android.window.OnBackInvokedDispatcher;

import java.net.URISyntaxException;

/**
 * Nutlab for Google Play: nutlab.in.th in a full-screen WebView.
 *
 * Google Play's Payments policy: an app may not sell digital services with any payment method other
 * than Google Play billing, and may not link to a page that does. The website sells subscriptions
 * with PromptPay, so inside this app the purchase pages (/checkout, /pay/...) are blocked and every
 * link to them is hidden. Users still see what the services are and can open them in LINE.
 */
public class MainActivity extends Activity {
    static final String HOME = "https://nutlab.in.th/";
    static final String ROOT_HOST = "nutlab.in.th";

    /** Hides links and forms that lead to a purchase, and tags the page so the site can tell it runs in the app. */
    private static final String HIDE_PURCHASE_JS =
            "(function(){var d=document;if(!d||!d.documentElement)return;"
            + "d.documentElement.setAttribute('data-nutlab-app','android');"
            + "if(d.getElementById('nutlab-app-style'))return;"
            + "var s=d.createElement('style');s.id='nutlab-app-style';"
            + "s.textContent='a[href*=\"/checkout\"],a[href*=\"/pay/\"],form[action*=\"/checkout\"]"
            + "{display:none!important}';"
            + "(d.head||d.documentElement).appendChild(s);})();";

    private WebView web;
    private View offline;
    private Object backCallback;          // OnBackInvokedCallback on Android 13+
    private boolean backRegistered;

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        int bg = getColor(R.color.bg);

        FrameLayout root = new FrameLayout(this);
        root.setBackgroundColor(bg);
        web = new WebView(this);
        web.setBackgroundColor(bg);
        offline = buildOfflineView(bg);
        offline.setVisibility(View.GONE);
        root.addView(web, new FrameLayout.LayoutParams(-1, -1));
        root.addView(offline, new FrameLayout.LayoutParams(-1, -1));
        setContentView(root);
        applyInsets(root);

        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setAllowFileAccess(false);
        s.setAllowContentAccess(false);
        s.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        s.setUserAgentString(s.getUserAgentString() + " NutlabApp/" + versionName());

        web.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest r) {
                return handleUrl(r.getUrl());
            }

            @Override
            public void onPageStarted(WebView v, String url, android.graphics.Bitmap icon) {
                Uri u = Uri.parse(url);
                if (isOurs(u) && isPurchasePath(u)) {   // e.g. a server redirect to /checkout
                    v.stopLoading();
                    if (v.canGoBack()) v.goBack(); else v.loadUrl(HOME);
                }
            }

            @Override
            public void onPageCommitVisible(WebView v, String url) {
                v.evaluateJavascript(HIDE_PURCHASE_JS, null);
            }

            @Override
            public void onPageFinished(WebView v, String url) {
                v.evaluateJavascript(HIDE_PURCHASE_JS, null);
            }

            @Override
            public void onReceivedError(WebView v, WebResourceRequest r, WebResourceError e) {
                if (r.isForMainFrame()) offline.setVisibility(View.VISIBLE);
            }

            @Override
            public void doUpdateVisitedHistory(WebView v, String url, boolean reload) {
                updateBackHandling();
            }
        });

        if (state != null) web.restoreState(state);
        if (web.getUrl() == null) web.loadUrl(HOME);
        updateBackHandling();
    }

    private String versionName() {
        try {
            return getPackageManager().getPackageInfo(getPackageName(), 0).versionName;
        } catch (Exception e) {
            return "1";
        }
    }

    /** true = the WebView must not load it (we opened it elsewhere or blocked it). */
    boolean handleUrl(Uri u) {
        if (isOurs(u)) return isPurchasePath(u);   // our pages load in the app, purchase pages never do
        openOutside(u);
        return true;
    }

    static boolean isOurs(Uri u) {
        String host = u.getHost();
        return "https".equals(u.getScheme()) && host != null
                && (host.equals(ROOT_HOST) || host.endsWith("." + ROOT_HOST));
    }

    static boolean isPurchasePath(Uri u) {
        String p = u.getPath() == null ? "" : u.getPath();
        return p.equals("/checkout") || p.startsWith("/checkout/") || p.equals("/pay") || p.startsWith("/pay/");
    }

    /** LINE, e-mail, phone and other sites open in their own apps. */
    private void openOutside(Uri u) {
        String scheme = u.getScheme() == null ? "" : u.getScheme();
        Intent i;
        try {
            if (scheme.equals("intent")) {
                i = Intent.parseUri(u.toString(), Intent.URI_INTENT_SCHEME);
                i.addCategory(Intent.CATEGORY_BROWSABLE);
                i.setComponent(null);
                i.setSelector(null);
            } else if (scheme.equals("http") || scheme.equals("https") || scheme.equals("line")
                    || scheme.equals("mailto") || scheme.equals("tel")) {
                i = new Intent(Intent.ACTION_VIEW, u);
            } else {
                return;   // file:, content:, javascript: and the like are ignored
            }
            startActivity(i);
        } catch (URISyntaxException | ActivityNotFoundException | SecurityException ignored) {
        }
    }

    private View buildOfflineView(int bg) {
        LinearLayout box = new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        box.setGravity(Gravity.CENTER);
        box.setBackgroundColor(bg);
        int pad = (int) (32 * getResources().getDisplayMetrics().density);
        box.setPadding(pad, pad, pad, pad);

        TextView title = new TextView(this);
        title.setText(R.string.offline_title);
        title.setTextColor(getColor(R.color.ink));
        title.setTextSize(20);
        title.setGravity(Gravity.CENTER);
        TextView body = new TextView(this);
        body.setText(R.string.offline_body);
        body.setTextColor(Color.argb(190, 244, 244, 248));
        body.setTextSize(15);
        body.setGravity(Gravity.CENTER);
        body.setPadding(0, pad / 3, 0, pad / 2);
        Button retry = new Button(this);
        retry.setText(R.string.retry);
        retry.setOnClickListener(v -> {
            offline.setVisibility(View.GONE);
            web.reload();
        });
        box.addView(title, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        box.addView(body, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        box.addView(retry, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        return box;
    }

    /** Android 15+ draws apps edge to edge: keep the page clear of the status bar, nav bar and keyboard. */
    private void applyInsets(View root) {
        root.setOnApplyWindowInsetsListener((v, insets) -> {
            if (Build.VERSION.SDK_INT >= 30) {
                Insets i = insets.getInsets(WindowInsets.Type.systemBars()
                        | WindowInsets.Type.displayCutout() | WindowInsets.Type.ime());
                v.setPadding(i.left, i.top, i.right, i.bottom);
            } else {
                v.setPadding(insets.getSystemWindowInsetLeft(), insets.getSystemWindowInsetTop(),
                        insets.getSystemWindowInsetRight(), insets.getSystemWindowInsetBottom());
            }
            return insets;
        });
    }

    /** The back gesture walks back through pages; on the first page it closes the app. */
    private void updateBackHandling() {
        if (Build.VERSION.SDK_INT < 33 || web == null) return;
        boolean want = web.canGoBack();
        OnBackInvokedDispatcher d = getOnBackInvokedDispatcher();
        if (backCallback == null) backCallback = (OnBackInvokedCallback) () -> {
            if (web.canGoBack()) web.goBack();
        };
        if (want && !backRegistered) {
            d.registerOnBackInvokedCallback(OnBackInvokedDispatcher.PRIORITY_DEFAULT, (OnBackInvokedCallback) backCallback);
            backRegistered = true;
        } else if (!want && backRegistered) {
            d.unregisterOnBackInvokedCallback((OnBackInvokedCallback) backCallback);
            backRegistered = false;
        }
    }

    @Override
    @SuppressWarnings("deprecation")
    public void onBackPressed() {   // Android 12 and older
        if (web != null && web.canGoBack()) web.goBack();
        else super.onBackPressed();
    }

    @Override
    protected void onSaveInstanceState(Bundle out) {
        super.onSaveInstanceState(out);
        web.saveState(out);
    }

    @Override
    protected void onDestroy() {
        if (web != null) web.destroy();
        super.onDestroy();
    }
}
