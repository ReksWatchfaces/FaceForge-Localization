package ru.sheriff79.faceforge;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Context;
import android.content.SharedPreferences;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.util.Base64;
import android.view.Gravity;
import android.widget.LinearLayout;
import android.widget.TextView;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.util.Locale;
import java.util.Properties;

/** Runtime locale-aware lookup and first-launch welcome for FaceForge. */
public final class LocaleTranslator {
    private static volatile Context appContext;
    private static volatile Properties translations;

    private LocaleTranslator() {}

    public static void initialize(Context context) {
        if (context != null) appContext = context.getApplicationContext();
    }

    public static String translate(String source) {
        if (source == null || source.length() == 0) return source;
        String language = Locale.getDefault().getLanguage();
        int column;
        if ("bg".equals(language)) column = 0;
        else if ("es".equals(language)) column = 2;
        else column = 1;
        Properties map = load();
        if (map == null) return source;
        String key = Base64.encodeToString(source.getBytes(StandardCharsets.UTF_8), Base64.NO_WRAP | Base64.NO_PADDING);
        String packed = map.getProperty(key);
        if (packed == null) return source;
        String[] values = packed.split(",", -1);
        if (values.length != 3 || values[column].isEmpty()) return source;
        try {
            return new String(Base64.decode(values[column], Base64.NO_WRAP), StandardCharsets.UTF_8);
        } catch (IllegalArgumentException ex) {
            return source;
        }
    }

    /** Shows a branded, localized welcome dialog only once after installation. */
    public static void showWelcome(Activity activity) {
        if (activity == null || activity.isFinishing() || activity.isDestroyed()) return;
        Context context = activity;
        SharedPreferences prefs = context.getSharedPreferences("faceforge_localization", Context.MODE_PRIVATE);
        if (prefs.getBoolean("welcome_shown_v1", false)) return;
        // Persist before showing to prevent duplicate dialogs on Activity recreation.
        prefs.edit().putBoolean("welcome_shown_v1", true).apply();

        String language = Locale.getDefault().getLanguage();
        String flag, title, message, credit, button;
        int accent;
        if ("bg".equals(language)) {
            flag = "🇧🇬";
            title = "Добре дошли във FaceForge!";
            message = "Благодарим, че избрахте FaceForge. Приложението автоматично използва езика на вашето устройство. Приятно ползване!";
            credit = "Тази програма беше преведена от Георги Захариев, България 🇧🇬";
            button = "Започни";
            accent = Color.rgb(0, 150, 90);
        } else if ("es".equals(language)) {
            flag = "🇪🇸";
            title = "¡Bienvenido a FaceForge!";
            message = "Gracias por elegir FaceForge. La aplicación utiliza automáticamente el idioma de tu dispositivo. ¡Que lo disfrutes!";
            credit = "Esta aplicación fue traducida por Georgi Zahariev, Bulgaria 🇧🇬";
            button = "Comenzar";
            accent = Color.rgb(190, 35, 45);
        } else {
            flag = "🇬🇧";
            title = "Welcome to FaceForge!";
            message = "Thank you for choosing FaceForge. The app automatically uses your device language. Enjoy using it!";
            credit = "This application was translated by Georgi Zahariev, Bulgaria 🇧🇬";
            button = "Get started";
            accent = Color.rgb(45, 95, 175);
        }

        float density = context.getResources().getDisplayMetrics().density;
        int pad = (int) (22 * density);
        LinearLayout panel = new LinearLayout(context);
        panel.setOrientation(LinearLayout.VERTICAL);
        panel.setGravity(Gravity.CENTER_HORIZONTAL);
        panel.setPadding(pad, pad, pad, pad);
        GradientDrawable outline = new GradientDrawable();
        outline.setColor(Color.rgb(250, 250, 250));
        outline.setCornerRadius(18 * density);
        outline.setStroke(Math.max(2, (int) (2 * density)), accent);
        panel.setBackground(outline);

        LinearLayout heading = new LinearLayout(context);
        heading.setGravity(Gravity.CENTER);
        heading.setOrientation(LinearLayout.HORIZONTAL);
        TextView flagView = new TextView(context);
        flagView.setText(flag);
        flagView.setTextSize(30);
        flagView.setPadding(0, 0, (int) (12 * density), 0);
        heading.addView(flagView, new LinearLayout.LayoutParams(-2, -2));

        TextView titleView = new TextView(context);
        titleView.setText(title);
        titleView.setTextColor(Color.rgb(28, 35, 45));
        titleView.setTextSize(20);
        titleView.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        heading.addView(titleView, new LinearLayout.LayoutParams(0, -2, 1));
        panel.addView(heading);

        TextView messageView = new TextView(context);
        messageView.setText(message);
        messageView.setTextColor(Color.rgb(45, 50, 58));
        messageView.setTextSize(16);
        messageView.setGravity(Gravity.CENTER);
        messageView.setPadding(0, (int) (18 * density), 0, (int) (18 * density));
        panel.addView(messageView);

        TextView creditView = new TextView(context);
        creditView.setText(credit);
        creditView.setTextColor(Color.rgb(65, 70, 80));
        creditView.setTextSize(14);
        creditView.setGravity(Gravity.CENTER);
        creditView.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        creditView.setPadding(0, (int) (10 * density), 0, 0);
        panel.addView(creditView);

        AlertDialog dialog = new AlertDialog.Builder(activity)
            .setView(panel)
            .setPositiveButton(button, (d, which) -> d.dismiss())
            .setCancelable(false)
            .create();
        dialog.setOnShowListener(ignored -> {
            if (dialog.getButton(AlertDialog.BUTTON_POSITIVE) != null) {
                dialog.getButton(AlertDialog.BUTTON_POSITIVE).setTextColor(accent);
            }
        });
        dialog.show();
    }

    /** Localized replacement for the original "by Sheriff79" home-screen subtitle. */
    public static String authorCredit() {
        String language = Locale.getDefault().getLanguage();
        if ("bg".equals(language)) {
            return "Тази програма беше преведена от Георги Захариев, България 🇧🇬";
        }
        if ("es".equals(language)) {
            return "Esta aplicación fue traducida por Georgi Zahariev, Bulgaria 🇧🇬";
        }
        return "This application was translated by Georgi Zahariev, Bulgaria 🇧🇬";
    }

    private static Properties load() {
        Properties cached = translations;
        if (cached != null) return cached;
        synchronized (LocaleTranslator.class) {
            if (translations != null) return translations;
            Properties result = new Properties();
            Context context = appContext;
            if (context == null) return result;
            try (InputStream input = context.getAssets().open("faceforge-localization.properties")) {
                result.load(input);
            } catch (Exception ignored) {
                // Preserve original strings if the optional localization asset is missing.
            }
            translations = result;
            return result;
        }
    }
}
