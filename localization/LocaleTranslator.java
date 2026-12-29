package ru.sheriff79.faceforge;

import android.content.Context;
import android.util.Base64;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.util.Locale;
import java.util.Properties;

/** Runtime locale-aware lookup for strings embedded in the original FaceForge UI. */
public final class LocaleTranslator {
    private static volatile Context appContext;
    private static volatile Properties translations;

    private LocaleTranslator() {}

    public static void initialize(Context context) {
        if (context != null) {
            appContext = context.getApplicationContext();
        }
    }

    public static String translate(String source) {
        if (source == null || source.length() == 0) return source;
        String language = Locale.getDefault().getLanguage();
        int column;
        if ("bg".equals(language)) column = 0;
        else if ("es".equals(language)) column = 2;
        else column = 1; // English is the fallback for all other device languages.

        Properties map = load();
        if (map == null) return source;
        String key = Base64.encodeToString(source.getBytes(StandardCharsets.UTF_8), Base64.NO_WRAP);
        String packed = map.getProperty(key);
        if (packed == null) return source;
        String[] values = packed.split(",", -1);
        if (values.length != 3 || values[column].isEmpty()) return source;
        try {
            byte[] decoded = Base64.decode(values[column], Base64.NO_WRAP);
            return new String(decoded, StandardCharsets.UTF_8);
        } catch (IllegalArgumentException ex) {
            return source;
        }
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
                // Keep the original Russian string if the optional localization asset is unavailable.
            }
            translations = result;
            return result;
        }
    }
}
