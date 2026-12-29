package ru.sheriff79.faceforge;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Context;
import android.content.SharedPreferences;
import android.util.Base64;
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
        String key = Base64.encodeToString(source.getBytes(StandardCharsets.UTF_8), Base64.NO_WRAP);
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

    /** Called from MainActivity.onCreate; the dialog is shown only once per installation. */
    public static void showWelcome(Activity activity) {
        if (activity == null || activity.isFinishing() || activity.isDestroyed()) return;
        final Context context = activity.getApplicationContext();
        SharedPreferences prefs = context.getSharedPreferences("faceforge_localization", Context.MODE_PRIVATE);
        if (prefs.getBoolean("welcome_shown_v1", false)) return;
        prefs.edit().putBoolean("welcome_shown_v1", true).apply();

        String language = Locale.getDefault().getLanguage();
        String title, message, button;
        if ("bg".equals(language)) {
            title = "Добре дошли във FaceForge!";
            message = "Благодарим, че избрахте FaceForge. Приложението автоматично използва езика на вашето устройство. Приятно ползване!\\n\\nТази програма беше преведена от Георги Захариев, България 🇧🇬";
            button = "Започни";
        } else if ("es".equals(language)) {
            title = "¡Bienvenido a FaceForge!";
            message = "Gracias por elegir FaceForge. La aplicación utiliza automáticamente el idioma de tu dispositivo. ¡Que lo disfrutes!\\n\\nEsta aplicación fue traducida por Georgi Zahariev, Bulgaria 🇧🇬";
            button = "Comenzar";
        } else {
            title = "Welcome to FaceForge!";
            message = "Thank you for choosing FaceForge. The app automatically uses your device language. Enjoy using it!\\n\\nThis application was translated by Georgi Zahariev, Bulgaria 🇧🇬";
            button = "Get started";
        }
        new AlertDialog.Builder(activity)
            .setTitle(title)
            .setMessage(message)
            .setPositiveButton(button, (dialog, which) -> dialog.dismiss())
            .setCancelable(false)
            .show();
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
