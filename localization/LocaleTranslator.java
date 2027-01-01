package ru.sheriff79.faceforge;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Context;
import android.content.SharedPreferences;
import android.content.Intent;
import android.net.Uri;
import android.graphics.Canvas;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.graphics.Color;
import android.graphics.LinearGradient;
import android.graphics.Shader;
import android.graphics.Paint;
import android.graphics.Path;
import android.graphics.Rect;
import android.graphics.RectF;
import android.view.accessibility.AccessibilityNodeInfo;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.util.Base64;
import android.view.Gravity;
import android.view.View;
import android.view.MotionEvent;
import android.view.ViewGroup;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.TextView;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.util.Locale;
import java.util.Properties;

/** Runtime locale-aware lookup, national-flag frame and first-launch credit dialog. */
public final class LocaleTranslator {
    private static volatile Context appContext;
    private static volatile Properties translations;
    private static final int NAVY = Color.rgb(9, 29, 53);
    private static final int PANEL = Color.rgb(8, 14, 22);
    private static final int BLUE = Color.rgb(0, 105, 220);

    private LocaleTranslator() {}

    public static void initialize(Context context) {
        if (context != null) appContext = context.getApplicationContext();
    }

    private static String language() {
        Context context = appContext;
        if (context != null) {
            String selected = context.getSharedPreferences("faceforge_ui", Context.MODE_PRIVATE)
                .getString("language_override", "auto");
            if ("bg".equals(selected) || "en".equals(selected) || "es".equals(selected)) return selected;
        }
        String code = Locale.getDefault().getLanguage();
        return ("bg".equals(code) || "es".equals(code)) ? code : "en";
    }

    /** Adds a compact, persistent language selector to the top-right of the app window. */
    public static void installLanguageSelector(Activity activity) {
        if (activity == null || activity.isFinishing() || activity.isDestroyed()) return;
        // Wait until FaceForge has finished creating its content view. The decor
        // overlay used in the first test could be covered/replaced by the app UI.
        final View decor = activity.getWindow().getDecorView();
        decor.postDelayed(() -> attachLanguageSelector(activity, 0), 700);
    }

    private static void attachLanguageSelector(Activity activity, int attempt) {
        if (activity == null || activity.isFinishing() || activity.isDestroyed()) return;
        View content = activity.findViewById(android.R.id.content);
        if (!(content instanceof ViewGroup)) {
            if (attempt < 8) activity.getWindow().getDecorView().postDelayed(
                () -> attachLanguageSelector(activity, attempt + 1), 350);
            return;
        }
        ViewGroup root = (ViewGroup) content;
        View existing = root.findViewWithTag("faceforge-language-selector");
        if (existing != null) {
            existing.setVisibility(View.VISIBLE);
            existing.bringToFront();
            updateLanguageButton((TextView) existing);
            return;
        }

        TextView button = new TextView(activity);
        button.setTag("faceforge-language-selector");
        button.setTextColor(Color.WHITE);
        button.setTextSize(12);
        button.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        button.setGravity(Gravity.CENTER);
        button.setPadding(dp(activity, 10), dp(activity, 7), dp(activity, 10), dp(activity, 7));
        button.setMinHeight(dp(activity, 36));
        button.setElevation(dp(activity, 20));
        button.setBackground(selectorBackground(activity));
        button.setClickable(true);
        button.setFocusable(true);
        button.setVisibility(View.VISIBLE);
        button.setOnClickListener(v -> showLanguageDialog(activity));

        FrameLayout.LayoutParams lp = new FrameLayout.LayoutParams(
            ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT,
            Gravity.TOP | Gravity.RIGHT);
        lp.setMargins(0, dp(activity, 8), dp(activity, 10), 0);
        root.addView(button, lp);
        button.bringToFront();
        updateLanguageButton(button);
        root.invalidate();
    }

    private static int dp(Context context, int value) {
        return Math.round(value * context.getResources().getDisplayMetrics().density);
    }

    private static GradientDrawable selectorBackground(Context context) {
        GradientDrawable bg = new GradientDrawable();
        bg.setColor(Color.rgb(17, 43, 70));
        bg.setCornerRadius(dp(context, 18));
        bg.setStroke(dp(context, 1), Color.rgb(75, 145, 210));
        return bg;
    }

    private static void updateLanguageButton(TextView button) {
        if (button == null) return;
        String code = language().toUpperCase(Locale.ROOT);
        String lang = language();
        String label = "bg".equals(lang) ? "Език" : ("es".equals(lang) ? "Idioma" : "Language");
        button.setText("🌐 " + code + " ▾  " + label);
        button.setContentDescription(label);
    }

    private static void showLanguageDialog(Activity activity) {
        final String[] values = {"bg", "en", "es", "auto"};
        final String[] labels = {
            "🇧🇬 Български", "🇬🇧 English", "🇪🇸 Español",
            "bg".equals(language()) ? "Автоматично (език на телефона)"
                : ("es".equals(language()) ? "Automático (idioma del teléfono)"
                : "Automatic (phone language)")
        };
        SharedPreferences prefs = activity.getSharedPreferences("faceforge_ui", Context.MODE_PRIVATE);
        String selected = prefs.getString("language_override", "auto");
        int checked = 3;
        for (int i = 0; i < values.length; i++) if (values[i].equals(selected)) checked = i;
        AlertDialog dialog = new AlertDialog.Builder(activity)
            .setTitle("bg".equals(language()) ? "Избор на език"
                : ("es".equals(language()) ? "Seleccionar idioma" : "Choose language"))
            .setSingleChoiceItems(labels, checked, (d, which) -> {
                String before = language();
                prefs.edit().putString("language_override", values[which]).apply();
                String after = language();
                d.dismiss();
                if (!before.equals(after) || "auto".equals(values[which])) activity.recreate();
            })
            .setNegativeButton("bg".equals(language()) ? "Отказ"
                : ("es".equals(language()) ? "Cancelar" : "Cancel"), null)
            .create();
        dialog.show();
    }

    public static String translate(String source) {
        if (source == null || source.length() == 0) return source;
        String lang = language();
        // Explicit UI labels that are English in the original APK and therefore
        // are not picked up by the Russian-literal localization pass.
        if ("About App".equalsIgnoreCase(source) || "About application".equalsIgnoreCase(source)) {
            if ("bg".equals(lang)) return "За приложението";
            if ("es".equals(lang)) return "Acerca de la aplicación";
            return "About App";
        }
        if ("My Number".equalsIgnoreCase(source)) {
            if ("bg".equals(lang)) return "Моят циферблат";
            if ("es".equals(lang)) return "Mi esfera";
            return "My Number";
        }
        // Localize validation messages returned by the Watch Face / APK validator.
        // Keep technical identifiers and numeric values intact for troubleshooting.
        String validationText = source.trim().replaceAll("\\s+", " ").toLowerCase(Locale.ROOT);
        if (validationText.contains("validation failed to run with exception")
                && validationText.contains("java.util.zip.zipexception")) {
            if ("bg".equals(lang)) return "Проверката не можа да бъде изпълнена поради грешка: " + source.substring(source.toLowerCase(Locale.ROOT).indexOf("java.util.zip.zipexception"));
            if ("es".equals(lang)) return "No se pudo ejecutar la validación debido a una excepción: " + source.substring(source.toLowerCase(Locale.ROOT).indexOf("java.util.zip.zipexception"));
        }
        if (validationText.contains("entry at offset") && validationText.contains("invalid lfh signature")) {
            if ("bg".equals(lang)) return source.replace("Entry at offset", "Записът на позиция").replace("has invalid LFH signature", "има невалиден LFH подпис");
            if ("es".equals(lang)) return source.replace("Entry at offset", "La entrada en el desplazamiento").replace("has invalid LFH signature", "tiene una firma LFH no válida");
        }
        if (validationText.contains("there should be a watch face format version property in androidmanifest.xml")) {
            if ("bg".equals(lang)) return "В AndroidManifest.xml трябва да има свойство за версията на Watch Face Format.";
            if ("es".equals(lang)) return "AndroidManifest.xml debe contener una propiedad de versión de Watch Face Format.";
        }
        if (validationText.contains("androidmanifest.xml has minimum sdk less than the minimum sdk allowed")) {
            if ("bg".equals(lang)) return source.replace("AndroidManifest.xml has minimum SDK less than the minimum SDK allowed.", "В AndroidManifest.xml е зададена минимална версия на SDK, по-ниска от разрешената.");
            if ("es".equals(lang)) return source.replace("AndroidManifest.xml has minimum SDK less than the minimum SDK allowed.", "AndroidManifest.xml establece una versión mínima de SDK inferior a la permitida.");
        }
        if (validationText.contains("the package name must start with the package name of the client app invoking the push api")
                && validationText.contains(".watchfacepush.")) {
            if ("bg".equals(lang)) return "Името на пакета трябва да започва с името на пакета на клиентското приложение, което извиква Push API, следвано от „.watchfacepush.“ и идентификатора на циферблата.";
            if ("es".equals(lang)) return "El nombre del paquete debe comenzar con el nombre del paquete de la aplicación cliente que invoca Push API, seguido de «.watchfacepush.» y del identificador de la esfera.";
        }
        // Normalize before any targeted locale lookup.
        String normalized = source.trim().replaceAll("\\s+", " ").toLowerCase(Locale.ROOT);
        // Instructions screen: replace Russian headings with the selected app language.
        if (normalized.equals("инструкции") || normalized.equals("инструкция")
                || normalized.equals("руководство") || normalized.equals("руководство пользователя")
                || normalized.equals("инструкция по использованию")
                || normalized.equals("инструкция пользователя")) {
            if ("bg".equals(lang)) return "Инструкции";
            if ("es".equals(lang)) return "Instrucciones";
            return "Instructions";
        }
        // Correct known FaceForge home-screen labels without changing the existing
        // translation catalogue or already translated strings.
        if (normalized.equals("мой номер") || normalized.equals("мой циферблат")
                || normalized.equals("my number") || normalized.equals("my dial")) {
            if ("bg".equals(lang)) return "Моят циферблат";
            if ("es".equals(lang)) return "Mi esfera";
            return "My Dial";
        }
        if (normalized.equals("набирателна работилница")
                || normalized.equals("набирателна работилница за циферблати")
                || normalized.equals("набирательная мастерская")
                || normalized.equals("dial workshop") || normalized.equals("watch face workshop")) {
            if ("bg".equals(lang)) return "Майсторска работилница за циферблати";
            if ("es".equals(lang)) return "Taller de esferas";
            return "Watch Face Workshop";
        }
        if (normalized.equals("создание, конвертирование и ввод часов в одно касание")
                || normalized.equals("создание, конвертирование и установка циферблатов в одно касание")) {
            if ("bg".equals(lang)) return "Създаване, конвертиране и инсталиране на циферблати с едно докосване";
            if ("es".equals(lang)) return "Crea, convierte e instala esferas con un solo toque";
            return "Create, convert and install watch faces with one touch";
        }
        if (normalized.equals("часы galaxy watch ultra") || normalized.equals("часовник galaxy watch ultra")) {
            if ("bg".equals(lang)) return "Циферблат за Galaxy Watch Ultra";
            if ("es".equals(lang)) return "Esfera para Galaxy Watch Ultra";
            return "Galaxy Watch Ultra Watch Face";
        }
        if (normalized.equals("часовникът.galaxy watch ultra")
                || normalized.equals("часовникът galaxy watch ultra")) {
            if ("bg".equals(lang)) return "Циферблат за Galaxy Watch Ultra";
            if ("es".equals(lang)) return "Esfera para Galaxy Watch Ultra";
            return "Galaxy Watch Ultra Watch Face";
        }
        if (normalized.equals("дизайнер избор") || normalized.equals("designer choice")) {
            if ("bg".equals(lang)) return "Избор на дизайнер";
            if ("es".equals(lang)) return "Selección de diseñador";
            return "Designer Choice";
        }
        if (normalized.equals("генератор безкрайно") || normalized.equals("infinite generator")) {
            if ("bg".equals(lang)) return "Безкраен генератор";
            if ("es".equals(lang)) return "Generador infinito";
            return "Infinite Generator";
        }
        if (normalized.equals("празно платно редакционна")
                || normalized.equals("blank editing canvas")) {
            if ("bg".equals(lang)) return "Празно платно за редактиране";
            if ("es".equals(lang)) return "Lienzo de edición en blanco";
            return "Blank Editing Canvas";
        }
        // Incremental editor-only fixes: preserve the existing catalogue and
        // translate only the known labels reported as still untranslated.
        if (normalized.equals("о приложение") || normalized.equals("о приложении")
                || normalized.equals("about app") || normalized.equals("about application")) {
            if ("bg".equals(lang)) return "За приложението";
            if ("es".equals(lang)) return "Acerca de la aplicación";
            return "About App";
        }
        if (normalized.equals("von")) {
            if ("bg".equals(lang)) return "Фон";
            if ("es".equals(lang)) return "Fondo";
            return "Background";
        }
        if (normalized.equals("superfat")) {
            if ("bg".equals(lang)) return "Супер плосък";
            if ("es".equals(lang)) return "Superplano";
            return "Superflat";
        }
        if (normalized.equals("sperfat") || normalized.equals("super flat") || normalized.equals("superflat")) {
            if ("bg".equals(lang)) return "Суперплосък";
            if ("es".equals(lang)) return "Superplano";
            return "Superflat";
        }
        if (normalized.equals("antique brass") || normalized.equals("antique brass finish")) {
            if ("bg".equals(lang)) return "Античен месинг";
            if ("es".equals(lang)) return "Latón antiguo";
            return "Antique Brass";
        }
        if (normalized.equals("serifs") || normalized.equals("s serifs") || normalized.equals("с serifs")) {
            if ("bg".equals(lang)) return "Серифи";
            if ("es".equals(lang)) return "Serifas";
            return "Serifs";
        }
        if (normalized.equals("glowing power")) {
            if ("bg".equals(lang)) return "Светеща мощност";
            if ("es".equals(lang)) return "Potencia luminosa";
            return "Glowing Power";
        }
        if (normalized.equals("counter-odmeter") || normalized.equals("counter-odometer") || normalized.equals("counter odometer")) {
            if ("bg".equals(lang)) return "Брояч на изминатото разстояние";
            if ("es".equals(lang)) return "Contador de distancia";
            return "Odometer Counter";
        }
        if (normalized.equals("neez") || normalized.equals("neon")) {
            if ("bg".equals(lang)) return "Неон";
            if ("es".equals(lang)) return "Neón";
            return "Neon";
        }
        if (normalized.equals("с sheriff's") || normalized.equals("s sheriff's")) {
            if ("bg".equals(lang)) return "От Sheriff";
            if ("es".equals(lang)) return "De Sheriff";
            return "By Sheriff";
        }
        if (normalized.equals("fatty")) {
            if ("bg".equals(lang)) return "Плътен";
            if ("es".equals(lang)) return "Grueso";
            return "Bold";
        }
        if (normalized.equals("стрелба") || normalized.equals("стрелци")
                || normalized.equals("стрелци.") || normalized.equals("стрелки")
                || normalized.equals("стрелки.") || normalized.equals("analog")) {
            if ("bg".equals(lang)) return "Аналогов";
            if ("es".equals(lang)) return "Analógico";
            return "Analog";
        }
        if (normalized.equals("digital") || normalized.equals("цифров")
                || normalized.equals("цифровой") || normalized.equals("цифров.") ) {
            if ("bg".equals(lang)) return "Цифров";
            if ("es".equals(lang)) return "Digital";
            return "Digital";
        }
        // Remaining editor labels reported by Bulgarian users.
        if (normalized.equals("night")) {
            if ("bg".equals(lang)) return "Нощен";
            if ("es".equals(lang)) return "Nocturno";
            return "Night";
        }
        if (normalized.equals("squares")) {
            if ("bg".equals(lang)) return "Квадрати";
            if ("es".equals(lang)) return "Cuadrados";
            return "Squares";
        }
        if (normalized.equals("glowing")) {
            if ("bg".equals(lang)) return "Светещ";
            if ("es".equals(lang)) return "Brillante";
            return "Glowing";
        }
        if (normalized.equals("pour")) {
            if ("bg".equals(lang)) return "Изливане";
            if ("es".equals(lang)) return "Vertido";
            return "Pour";
        }
        if (normalized.equals("sharp")) {
            if ("bg".equals(lang)) return "Рязък";
            if ("es".equals(lang)) return "Nítido";
            return "Sharp";
        }
        if (normalized.equals("tick") || normalized.equals("check mark") || normalized.equals("checkmark")) {
            if ("bg".equals(lang)) return "Отметка";
            if ("es".equals(lang)) return "Marca de verificación";
            return "Check mark";
        }
        if (normalized.equals("капката") || normalized.equals("капля") || normalized.equals("drop")) {
            if ("bg".equals(lang)) return "Капка";
            if ("es".equals(lang)) return "Gota";
            return "Drop";
        }
        int column = "bg".equals(lang) ? 0 : ("es".equals(lang) ? 2 : 1);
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

    /** Replace the dynamically rendered watch bitmap in the home HeroCard with the phone-locale artwork. */
    public static Bitmap replaceHeroBitmap(Bitmap original, Context suppliedContext) {
        try {
            Context context = suppliedContext != null ? suppliedContext : appContext;
            if (context == null || original == null || original.isRecycled()) return original;
            String name = "bg".equals(language()) ? "faceforge_workshop_card"
                : ("es".equals(language()) ? "faceforge_workshop_card" : "faceforge_workshop_card");
            int id = context.getResources().getIdentifier(name, "drawable", context.getPackageName());
            if (id == 0) return original;
            Bitmap artwork = BitmapFactory.decodeResource(context.getResources(), id);
            if (artwork == null) return original;
            Canvas canvas = new Canvas(original);
            Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG | Paint.FILTER_BITMAP_FLAG);
            paint.setFilterBitmap(true);
            canvas.drawColor(Color.TRANSPARENT, android.graphics.PorterDuff.Mode.CLEAR);
            Rect src = new Rect(0, 0, artwork.getWidth(), artwork.getHeight());
            float scale = Math.min((float) original.getWidth() / artwork.getWidth(),
                (float) original.getHeight() / artwork.getHeight());
            int w = Math.round(artwork.getWidth() * scale);
            int h = Math.round(artwork.getHeight() * scale);
            int left = (original.getWidth() - w) / 2;
            int top = (original.getHeight() - h) / 2;
            canvas.drawBitmap(artwork, src, new Rect(left, top, left + w, top + h), paint);
            artwork.recycle();
            return original;
        } catch (Throwable ignored) {
            return original;
        }
    }

    /** Adds a non-interactive flag-pattern frame around the full app window. */
    public static void installHomeFlagFrame(Activity activity) {
        if (activity == null || activity.isFinishing() || activity.isDestroyed()) return;
        final String lang = language();
        final View decor = activity.getWindow().getDecorView();
        decor.post(() -> {
            if (!(decor instanceof ViewGroup)) return;
            ViewGroup root = (ViewGroup) decor;
            if (root.findViewWithTag("faceforge-national-flag-frame") != null) return;
            FlagFrame frame = new FlagFrame(activity, lang);
            frame.setTag("faceforge-national-flag-frame");
            frame.setClickable(false);
            frame.setFocusable(false);
            root.addView(frame, new ViewGroup.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
        });
    }

    /** Adds a second, independent flag-colour frame around the home workshop tile. */
    public static void installWorkshopTileFrame(Activity activity) {
        if (activity == null || activity.isFinishing() || activity.isDestroyed()) return;
        final View decor = activity.getWindow().getDecorView();
        decor.post(() -> {
            if (!(decor instanceof ViewGroup)) return;
            ViewGroup root = (ViewGroup) decor;
            if (root.findViewWithTag("faceforge-workshop-tile-frame") != null) return;
            WorkshopTileFrame frame = new WorkshopTileFrame(activity, language());
            frame.setTag("faceforge-workshop-tile-frame");
            // The overlay is a touch target only when ACTION_DOWN lands on the artwork bounds.
            // Returning false elsewhere lets every original FaceForge control receive its touch.
            frame.setClickable(true);
            frame.setFocusable(false);
            root.addView(frame, new ViewGroup.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
        });
    }

    /**
     * Shows the localized promotional artwork in the free footer area of the home screen.
     * It is deliberately separate from the workshop/editor preview and the three home cards.
     */
    public static void installHomePromoBanner(Activity activity) {
        if (activity == null || activity.isFinishing() || activity.isDestroyed()) return;
        final View decor = activity.getWindow().getDecorView();
        decor.post(() -> {
            if (!(decor instanceof ViewGroup)) return;
            ViewGroup root = (ViewGroup) decor;
            if (root.findViewWithTag("faceforge-home-promo-banner") != null) return;
            HomePromoBanner banner = new HomePromoBanner(activity);
            banner.setTag("faceforge-home-promo-banner");
            root.addView(banner, new ViewGroup.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
        });
    }

    private static final class HomePromoBanner extends View {
        private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG | Paint.FILTER_BITMAP_FLAG);
        private Bitmap artwork;
        private String artworkLanguage = "";
        private RectF bounds = new RectF();
        private final float density;
        private float offsetX;
        private float offsetY;
        private float downX;
        private float downY;
        private float startOffsetX;
        private float startOffsetY;
        private boolean dragging;

        HomePromoBanner(Context context) {
            super(context);
            density = context.getResources().getDisplayMetrics().density;
            SharedPreferences prefs = context.getSharedPreferences("faceforge_ui", Context.MODE_PRIVATE);
            offsetX = prefs.getFloat("promo_offset_x", 0f);
            offsetY = prefs.getFloat("promo_offset_y", 0f);
            setLayerType(View.LAYER_TYPE_SOFTWARE, null);
            loadArtwork();
        }

        private void loadArtwork() {
            String lang = language();
            if (lang.equals(artworkLanguage) && artwork != null && !artwork.isRecycled()) return;
            if (artwork != null && !artwork.isRecycled()) artwork.recycle();
            artwork = null;
            artworkLanguage = lang;
            String idName = "bg".equals(lang) ? "faceforge_workshop_bg"
                : ("es".equals(lang) ? "faceforge_workshop_es" : "faceforge_workshop_en");
            int id = getResources().getIdentifier(idName, "drawable", getContext().getPackageName());
            if (id == 0) return;
            try {
                android.graphics.BitmapFactory.Options options = new android.graphics.BitmapFactory.Options();
                options.inJustDecodeBounds = true;
                BitmapFactory.decodeResource(getResources(), id, options);
                int maxWidth = Math.max(1, (int)(getResources().getDisplayMetrics().widthPixels * 0.90f));
                int maxHeight = (int)(112 * density);
                int sample = 1;
                while (options.outWidth / (sample * 2) >= maxWidth
                        && options.outHeight / (sample * 2) >= maxHeight) sample *= 2;
                options.inJustDecodeBounds = false;
                options.inSampleSize = sample;
                options.inScaled = false;
                artwork = BitmapFactory.decodeResource(getResources(), id, options);
            } catch (Throwable ignored) { artwork = null; }
        }

        @Override protected void onDraw(Canvas canvas) {
            super.onDraw(canvas);
            // Refresh the flag artwork if Android's system language changed while the app stayed open.
            if (!language().equals(artworkLanguage)) loadArtwork();
            if (artwork == null || artwork.isRecycled()) return;
            float maxW = getWidth() * 0.90f;
            float maxH = 112 * density;
            float scale = Math.min(maxW / artwork.getWidth(), maxH / artwork.getHeight());
            float w = artwork.getWidth() * scale;
            float h = artwork.getHeight() * scale;
            float left = (getWidth() - w) / 2f + offsetX;
            float top = getHeight() - h - 58 * density + offsetY;
            left = Math.max(0f, Math.min(left, Math.max(0f, getWidth() - w)));
            top = Math.max(0f, Math.min(top, Math.max(0f, getHeight() - h)));
            bounds.set(left, top, left + w, top + h);
            canvas.save();
            android.graphics.Path clip = new android.graphics.Path();
            clip.addRoundRect(bounds, 14 * density, 14 * density, android.graphics.Path.Direction.CW);
            canvas.clipPath(clip);
            canvas.drawBitmap(artwork, null, bounds, paint);
            canvas.restore();
        }

        @Override public boolean onTouchEvent(MotionEvent event) {
            switch (event.getActionMasked()) {
                case MotionEvent.ACTION_DOWN:
                    if (!bounds.contains(event.getX(), event.getY())) return false;
                    downX = event.getX();
                    downY = event.getY();
                    startOffsetX = offsetX;
                    startOffsetY = offsetY;
                    dragging = false;
                    setPressed(true);
                    return true;
                case MotionEvent.ACTION_MOVE:
                    if (!isPressed()) return false;
                    float dx = event.getX() - downX;
                    float dy = event.getY() - downY;
                    if (!dragging && (Math.abs(dx) > 8 * density || Math.abs(dy) > 8 * density)) dragging = true;
                    if (dragging) {
                        offsetX = startOffsetX + dx;
                        offsetY = startOffsetY + dy;
                        invalidate();
                    }
                    return true;
                case MotionEvent.ACTION_UP:
                    if (!isPressed()) return false;
                    if (dragging) {
                        getContext().getSharedPreferences("faceforge_ui", Context.MODE_PRIVATE)
                            .edit().putFloat("promo_offset_x", offsetX)
                            .putFloat("promo_offset_y", offsetY).apply();
                    } else {
                        performClick();
                    }
                    dragging = false;
                    setPressed(false);
                    return true;
                case MotionEvent.ACTION_CANCEL:
                    dragging = false;
                    setPressed(false);
                    return true;
                default:
                    return true;
            }
        }

        @Override public boolean performClick() {
            super.performClick();
            try {
                getContext().startActivity(new Intent(Intent.ACTION_VIEW,
                    Uri.parse("https://t.me/SamsungGalaxywatchBulgaria"))
                    .setPackage("org.telegram.messenger.web"));
            } catch (Exception ignored) {}
            return true;
        }
    }

    private static Rect findWorkshopBounds(AccessibilityNodeInfo node) {
        if (node == null) return null;
        CharSequence label = node.getText();
        if (label == null) label = node.getContentDescription();
        String value = label == null ? "" : label.toString().toLowerCase(Locale.ROOT);
        if (value.contains("майсторка работилница за циферблати") ||
            value.contains("набирателна работилница за циферблати") ||
            value.contains("набирателна работилница") ||
            value.contains("работилница за циферблати") ||
            value.contains("набирательная мастерская") ||
            value.contains("мастерская циферблатов") ||
            value.contains("watchface workshop") || value.contains("watch face workshop") ||
            value.contains("dial workshop") || value.contains("taller de esferas")) {
            AccessibilityNodeInfo parent = node.getParent();
            Rect bounds = new Rect();
            (parent != null ? parent : node).getBoundsInScreen(bounds);
            if (parent != null) parent.recycle();
            if (bounds.width() > 0 && bounds.height() > 0) return bounds;
        }
        for (int i = 0; i < node.getChildCount(); i++) {
            AccessibilityNodeInfo child = node.getChild(i);
            Rect found = findWorkshopBounds(child);
            if (child != null) child.recycle();
            if (found != null) return found;
        }
        return null;
    }


    /**
     * Finds the translator credit in the real Android view hierarchy.
     * AccessibilityNodeInfo created for the decor view describes only that node;
     * it does not recursively expose the visible child views. The previous
     * implementation therefore never found the credit on the home screen.
     */
    private static Rect findAuthorCreditBounds(View view) {
        if (view == null) return null;
        CharSequence label = null;
        if (view instanceof TextView) label = ((TextView) view).getText();
        if (label == null) label = view.getContentDescription();
        String value = label == null ? "" : label.toString().toLowerCase(Locale.ROOT);
        if (value.contains("превод: георги захариев")
                || value.contains("translated by georgi zahariev")
                || value.contains("traducido por georgi zahariev")) {
            int[] location = new int[2];
            view.getLocationOnScreen(location);
            Rect bounds = new Rect(location[0], location[1],
                    location[0] + view.getWidth(), location[1] + view.getHeight());
            if (bounds.width() > 0 && bounds.height() > 0) return bounds;
        }
        if (view instanceof ViewGroup) {
            ViewGroup group = (ViewGroup) view;
            for (int i = 0; i < group.getChildCount(); i++) {
                Rect found = findAuthorCreditBounds(group.getChildAt(i));
                if (found != null) return found;
            }
        }
        return null;
    }


    /** Finds the actual workshop heading in the Android view tree. */
    private static View findWorkshopTitleView(View view) {
        if (view == null) return null;
        CharSequence label = null;
        if (view instanceof TextView) label = ((TextView) view).getText();
        if (label == null) label = view.getContentDescription();
        String value = label == null ? "" : label.toString().toLowerCase(Locale.ROOT);
        if (value.contains("набирателна работилница")
                || value.contains("набирателна")
                || value.contains("майсторка работилница")
                || value.contains("работилница за циферблати")
                || value.contains("набирательная мастерская")
                || value.contains("мастерская циферблатов")
                || value.contains("watch face workshop")
                || value.contains("watchface workshop")
                || value.contains("dial workshop")
                || value.contains("watch faces")
                || value.contains("taller de esferas")
                || value.contains("taller de esferas de reloj")) {
            return view;
        }
        if (view instanceof ViewGroup) {
            ViewGroup group = (ViewGroup) view;
            for (int i = 0; i < group.getChildCount(); i++) {
                View found = findWorkshopTitleView(group.getChildAt(i));
                if (found != null) return found;
            }
        }
        return null;
    }

    /**
     * Replaces the watch glyph on the right side of the workshop card.
     * The transparent full-screen host consumes touches only over the image,
     * so all original FaceForge controls remain interactive everywhere else.
     */
    private static final class WorkshopTileFrame extends View {
        private String lang;
        private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG | Paint.FILTER_BITMAP_FLAG);
        private final RectF artworkBounds = new RectF();
        private Bitmap artwork;
        private boolean pressedOnArtwork;

        WorkshopTileFrame(Context context, String language) {
            super(context);
            lang = language;
            setWillNotDraw(false);
            setClickable(true);
            setFocusable(false);
            setLayerType(View.LAYER_TYPE_SOFTWARE, null);
        }

        private void loadArtworkIfNeeded() {
            String currentLanguage = language();
            if (artwork != null && currentLanguage.equals(lang)) return;
            if (artwork != null && !artwork.isRecycled()) artwork.recycle();
            artwork = null;
            lang = currentLanguage;

            String imageName = "bg".equals(lang) ? "faceforge_workshop_card"
                : ("es".equals(lang) ? "faceforge_workshop_card" : "faceforge_workshop_card");
            int imageId = getResources().getIdentifier(
                imageName, "drawable", getContext().getPackageName());
            if (imageId != 0) {
                try {
                    artwork = BitmapFactory.decodeResource(getResources(), imageId);
                } catch (Exception ignored) {
                    artwork = null;
                }
            }
        }

        @Override protected void onDraw(Canvas canvas) {
            super.onDraw(canvas);
            try {
                loadArtworkIfNeeded();
                if (artwork == null || artwork.isRecycled()) {
                    artworkBounds.setEmpty();
                    postInvalidateDelayed(500);
                    return;
                }

                View title = findWorkshopTitleView(getRootView());
                if (title == null) {
                    artworkBounds.setEmpty();
                    postInvalidateDelayed(350);
                    return;
                }

                // Walk upward from the workshop heading to the rounded workshop card.
                View card = null;
                View current = title;
                float density = getResources().getDisplayMetrics().density;
                int rootWidth = getRootView().getWidth();
                int rootHeight = getRootView().getHeight();
                while (current != null) {
                    int width = current.getWidth();
                    int height = current.getHeight();
                    if (current instanceof ViewGroup
                            && width >= rootWidth * 0.72f
                            && height >= 145 * density
                            && width > height * 1.10f
                            && height < rootHeight * 0.52f) {
                        card = current;
                        break;
                    }
                    android.view.ViewParent parent = current.getParent();
                    current = parent instanceof View ? (View) parent : null;
                }
                if (card == null) {
                    artworkBounds.setEmpty();
                    postInvalidateDelayed(350);
                    return;
                }

                int[] frameLocation = new int[2];
                int[] cardLocation = new int[2];
                getLocationOnScreen(frameLocation);
                card.getLocationOnScreen(cardLocation);
                float cardWidth = card.getWidth();
                float cardHeight = card.getHeight();

                // Use most of the card's right-hand half, not just the old clock circle.
                // The left-side title and description remain fully visible.
                float left = cardLocation[0] - frameLocation[0] + cardWidth * 0.515f;
                float top = cardLocation[1] - frameLocation[1] + cardHeight * 0.055f;
                float right = cardLocation[0] - frameLocation[0] + cardWidth * 0.965f;
                float bottom = cardLocation[1] - frameLocation[1] + cardHeight * 0.945f;
                artworkBounds.set(left, top, right, bottom);

                // The source artwork is square; fit it inside the expanded right-side
                // area without distortion, maximizing readability while preserving margins.
                float boxWidth = artworkBounds.width();
                float boxHeight = artworkBounds.height();
                float imageSide = Math.min(boxWidth, boxHeight);
                float imageLeft = artworkBounds.centerX() - imageSide / 2f;
                float imageTop = artworkBounds.centerY() - imageSide / 2f;
                RectF imageRect = new RectF(imageLeft, imageTop,
                    imageLeft + imageSide, imageTop + imageSide);
                canvas.drawBitmap(artwork, null, imageRect, paint);
                // Re-check the phone language periodically while the home screen stays open.
                postInvalidateDelayed(1000);
            } catch (Exception ignored) {
                artworkBounds.setEmpty();
                postInvalidateDelayed(500);
            }
        }

        @Override public boolean onTouchEvent(MotionEvent event) {
            if (event == null) return false;
            int action = event.getActionMasked();
            if (action == MotionEvent.ACTION_DOWN) {
                pressedOnArtwork = artworkBounds.contains(event.getX(), event.getY());
                return pressedOnArtwork;
            }
            if (action == MotionEvent.ACTION_UP) {
                boolean activate = pressedOnArtwork
                    && artworkBounds.contains(event.getX(), event.getY());
                pressedOnArtwork = false;
                if (activate) {
                    try {
                        Intent intent = new Intent(Intent.ACTION_VIEW,
                            Uri.parse("https://t.me/SamsungGalaxywatchBulgaria"))
                            .setPackage("org.telegram.messenger.web");
                        getContext().startActivity(intent);
                    } catch (Exception ignored) {}
                    performClick();
                    return true;
                }
                return false;
            }
            if (action == MotionEvent.ACTION_CANCEL) {
                boolean wasPressed = pressedOnArtwork;
                pressedOnArtwork = false;
                return wasPressed;
            }
            return pressedOnArtwork;
        }

        @Override public boolean performClick() {
            super.performClick();
            return true;
        }

        @Override protected void onDetachedFromWindow() {
            if (artwork != null && !artwork.isRecycled()) artwork.recycle();
            artwork = null;
            super.onDetachedFromWindow();
        }
    }

    /** Shows the approved localized translator-credit dialog once after installation. */
    public static void showWelcome(Activity activity) {
        if (activity == null || activity.isFinishing() || activity.isDestroyed()) return;
        SharedPreferences prefs = activity.getSharedPreferences("faceforge_localization", Context.MODE_PRIVATE);
        if (prefs.getBoolean("welcome_shown_v2", false)) return;
        prefs.edit().putBoolean("welcome_shown_v2", true).apply();

        String lang = language();
        String flag = "bg".equals(lang) ? "🇧🇬" : ("es".equals(lang) ? "🇪🇸" : "🇬🇧");
        String credit = "bg".equals(lang)
            ? "Тази програма беше преведена от Георги Захариев, България 🇧🇬"
            : ("es".equals(lang)
                ? "Esta aplicación fue traducida por Georgi Zahariev, Bulgaria 🇪🇸"
                : "This application was translated by Georgi Zahariev, Bulgaria 🇬🇧");
        String ok = "bg".equals(lang) ? "OK" : "OK";

        float d = activity.getResources().getDisplayMetrics().density;
        int pad = (int)(18 * d);
        LinearLayout panel = new LinearLayout(activity);
        panel.setOrientation(LinearLayout.VERTICAL);
        panel.setPadding((int)(3*d), (int)(3*d), (int)(3*d), (int)(3*d));
        panel.setBackground(new FlagBorderDrawable(lang, 14*d, 5*d));

        TextView header = new TextView(activity);
        header.setText("FaceForge");
        header.setTextColor(Color.WHITE);
        header.setTextSize(23);
        header.setTypeface(Typeface.DEFAULT, Typeface.BOLD_ITALIC);
        header.setGravity(Gravity.CENTER);
        header.setPadding(pad, (int)(8*d), pad, (int)(8*d));
        GradientDrawable headerBg = new GradientDrawable(
            GradientDrawable.Orientation.TOP_BOTTOM,
            new int[]{Color.rgb(19, 62, 105), Color.rgb(7, 29, 53)});
        headerBg.setCornerRadii(new float[]{12*d,12*d,12*d,12*d,0,0,0,0});
        header.setBackground(headerBg);
        panel.addView(header, new LinearLayout.LayoutParams(-1, -2));

        LinearLayout body = new LinearLayout(activity);
        body.setGravity(Gravity.CENTER_VERTICAL);
        body.setOrientation(LinearLayout.HORIZONTAL);
        body.setPadding(pad, (int)(18*d), pad, (int)(12*d));
        body.setBackgroundColor(PANEL);

        TextView flagView = new TextView(activity);
        flagView.setText(flag);
        flagView.setTextSize(42);
        body.addView(flagView, new LinearLayout.LayoutParams(-2, -2));

        TextView text = new TextView(activity);
        text.setText(credit);
        text.setTextColor(Color.WHITE);
        text.setTextSize(17);
        text.setPadding((int)(14*d), 0, 0, 0);
        text.setGravity(Gravity.CENTER_VERTICAL);
        body.addView(text, new LinearLayout.LayoutParams(0, -2, 1));
        panel.addView(body, new LinearLayout.LayoutParams(-1, -2));

        View divider = new View(activity);
        divider.setBackgroundColor(Color.rgb(65, 77, 91));
        LinearLayout.LayoutParams dividerLp = new LinearLayout.LayoutParams(-1, Math.max(1,(int)d));
        dividerLp.leftMargin = pad; dividerLp.rightMargin = pad;
        panel.addView(divider, dividerLp);

        AlertDialog dialog = new AlertDialog.Builder(activity)
            .setView(panel)
            .setPositiveButton(ok, (dlg, which) -> dlg.dismiss())
            .setCancelable(false)
            .create();
        dialog.setOnShowListener(ignored -> {
            if (dialog.getButton(AlertDialog.BUTTON_POSITIVE) != null) {
                dialog.getButton(AlertDialog.BUTTON_POSITIVE).setTextColor(Color.WHITE);
                dialog.getButton(AlertDialog.BUTTON_POSITIVE).setBackgroundColor(BLUE);
            }
            if (dialog.getWindow() != null) dialog.getWindow().setBackgroundDrawableResource(android.R.color.transparent);
        });
        dialog.show();
    }

    public static String authorCredit() {
        String lang = language();
        if ("bg".equals(lang)) return "Превод: Георги Захариев 🇧🇬";
        if ("es".equals(lang)) return "Traducido por Georgi Zahariev 🇪🇸";
        return "Translated by Georgi Zahariev 🇬🇧";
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
            } catch (Exception ignored) {}
            translations = result;
            return result;
        }
    }

    /** Draws the actual national-flag motif continuously around all four screen edges. */
    private static final class FlagFrame extends View {
        private final String lang;
        private final Paint p = new Paint(Paint.ANTI_ALIAS_FLAG);
        private final float density;
        FlagFrame(Context c, String lang) { super(c); this.lang=lang; density=c.getResources().getDisplayMetrics().density; setWillNotDraw(false); }
        @Override protected void onDraw(Canvas canvas) {
            super.onDraw(canvas);
            float t = Math.max(5*density, getResources().getDisplayMetrics().density*7);
            float w=getWidth(), h=getHeight();
            drawBand(canvas,0,0,w,t,lang);
            drawBand(canvas,0,h-t,w,h,lang);
            drawBand(canvas,0,t,t,h-t,lang);
            drawBand(canvas,w-t,t,w,h-t,lang);
        }
    }

    private static void drawBand(Canvas c, float l, float top, float r, float b, String lang) {
        Paint p = new Paint(Paint.ANTI_ALIAS_FLAG);
        float h=b-top, w=r-l;
        if ("bg".equals(lang) || "es".equals(lang)) {
            int[] colors = "bg".equals(lang)
                ? new int[]{Color.WHITE, Color.rgb(0,150,80), Color.rgb(210,25,40)}
                : new int[]{Color.rgb(190,20,35), Color.rgb(245,190,20), Color.rgb(190,20,35)};
            float[] ratios = "bg".equals(lang) ? new float[]{1f/3,1f/3,1f/3} : new float[]{0.25f,0.5f,0.25f};
            float y=top;
            for(int i=0;i<3;i++){ float next=(i==2)?b:y+h*ratios[i]; p.setColor(colors[i]); c.drawRect(l,y,r,next,p); y=next; }
        } else {
            p.setColor(Color.rgb(15,35,105)); c.drawRect(l,top,r,b,p);
            p.setColor(Color.WHITE); p.setStrokeWidth(Math.max(2,h*0.52f));
            c.drawLine(l,top,r,b,p); c.drawLine(r,top,l,b,p);
            p.setColor(Color.rgb(205,25,45)); p.setStrokeWidth(Math.max(1,h*0.22f));
            c.drawLine(l,top,r,b,p); c.drawLine(r,top,l,b,p);
            p.setColor(Color.WHITE); p.setStrokeWidth(Math.max(2,h*0.68f)); c.drawLine((l+r)/2,top,(l+r)/2,b,p);
            c.drawLine(l,(top+b)/2,r,(top+b)/2,p);
            p.setColor(Color.rgb(205,25,45)); p.setStrokeWidth(Math.max(1,h*0.32f)); c.drawLine((l+r)/2,top,(l+r)/2,b,p); c.drawLine(l,(top+b)/2,r,(top+b)/2,p);
        }
    }

    private static final class FlagBorderDrawable extends android.graphics.drawable.Drawable {
        private final String lang; private final Paint paint=new Paint(Paint.ANTI_ALIAS_FLAG); private final float radius,stroke;
        FlagBorderDrawable(String lang,float radius,float stroke){this.lang=lang;this.radius=radius;this.stroke=stroke;}
        @Override public void draw(Canvas canvas) {
            android.graphics.Rect b=getBounds(); float l=b.left,t=b.top,r=b.right,bt=b.bottom;
            canvas.save(); canvas.clipRect(l,t,r,bt);
            drawBand(canvas,l,t,r,t+stroke,lang); drawBand(canvas,l,bt-stroke,r,bt,lang);
            drawBand(canvas,l,t+stroke,l+stroke,bt-stroke,lang); drawBand(canvas,r-stroke,t+stroke,r,bt-stroke,lang);
            canvas.restore();
        }
        @Override public void setAlpha(int a){paint.setAlpha(a);}
        @Override public void setColorFilter(android.graphics.ColorFilter f){paint.setColorFilter(f);}
        @Override public int getOpacity(){return android.graphics.PixelFormat.TRANSLUCENT;}
    }
}

// Build trigger: HeroCard bitmap replacement uses the Application context fallback.
