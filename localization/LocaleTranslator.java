package ru.sheriff79.faceforge;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Context;
import android.content.SharedPreferences;
import android.content.Intent;
import android.net.Uri;
import android.os.Handler;
import android.graphics.BitmapFactory;
import android.widget.ImageView;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.LinearGradient;
import android.graphics.Shader;
import android.graphics.Paint;
import android.graphics.Path;
import android.graphics.Rect;
import android.view.accessibility.AccessibilityNodeInfo;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.util.Base64;
import android.view.Gravity;
import android.view.View;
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
    private static volatile String selectedLanguage;
    private static final int NAVY = Color.rgb(9, 29, 53);
    private static final int PANEL = Color.rgb(8, 14, 22);
    private static final int BLUE = Color.rgb(0, 105, 220);

    private LocaleTranslator() {}

    public static void initialize(Context context) {
        if (context != null) appContext = context.getApplicationContext();
    }

    private static String language() {
        Context context = appContext;
        String saved = selectedLanguage;
        if (saved == null && context != null) {
            saved = context.getSharedPreferences("faceforge_localization", Context.MODE_PRIVATE)
                .getString("selected_language", null);
        }
        if ("bg".equals(saved) || "en".equals(saved) || "es".equals(saved)) return saved;
        String code = Locale.getDefault().getLanguage();
        return ("bg".equals(code) || "es".equals(code)) ? code : "en";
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
        // Correct known FaceForge home-screen labels without changing the existing
        // translation catalogue or already translated strings.
        String normalized = source.trim().replaceAll("\\s+", " ").toLowerCase(Locale.ROOT);
        if (normalized.equals("мой номер") || normalized.equals("мой циферблат")
                || normalized.equals("my number") || normalized.equals("my dial")) {
            if ("bg".equals(lang)) return "Моят циферблат";
            if ("es".equals(lang)) return "Mi esfera";
            return "My Dial";
        }
        if (normalized.equals("набирательная мастерская")
                || normalized.equals("dial workshop") || normalized.equals("watch face workshop")) {
            if ("bg".equals(lang)) return "Работилница за циферблати";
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
        if (normalized.equals("капката") || normalized.equals("капля") || normalized.equals("drop")) {
            if ("bg".equals(lang)) return "Капка";
            if ("es".equals(lang)) return "Gota";
            return "Drop";
        }
        int column = "bg".equals(lang) ? 1 : ("es".equals(lang) ? 2 : 0);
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


    /** Adds language selection and Telegram floating action controls to the main activity. */
    public static void installControls(Activity activity) {
        if (activity == null || activity.isFinishing() || activity.isDestroyed()) return;
        View decor = activity.getWindow().getDecorView();
        decor.post(() -> {
            if (!(decor instanceof ViewGroup)) return;
            ViewGroup root = (ViewGroup) decor;
            if (root.findViewWithTag("faceforge-language-control") != null) return;
            float d = activity.getResources().getDisplayMetrics().density;
            TextView language = new TextView(activity);
            language.setTag("faceforge-language-control");
            String activeLang = language();
            String activeFlag = "bg".equals(activeLang) ? "🇧🇬" : ("es".equals(activeLang) ? "🇪🇸" : "🇬🇧");
            language.setText(activeFlag);
            language.setContentDescription("bg".equals(activeLang) ? "Избор на език"
                : ("es".equals(activeLang) ? "Seleccionar idioma" : "Select language"));
            language.setTextSize(25);
            language.setGravity(Gravity.CENTER);
            language.setTextColor(Color.WHITE);
            language.setBackground(roundButton());
            FrameLayout.LayoutParams lp = new FrameLayout.LayoutParams((int)(48*d),(int)(48*d),Gravity.TOP|Gravity.END);
            lp.topMargin=(int)(76*d); lp.rightMargin=(int)(12*d);
            root.addView(language,lp);
            language.setOnClickListener(v -> {
                String current = language();
                String[] labels;
                String title;
                if ("bg".equals(current)) {
                    title = "Избери език";
                    labels = new String[]{"🇧🇬 Български", "🇬🇧 Английски", "🇪🇸 Испански"};
                } else if ("es".equals(current)) {
                    title = "Seleccionar idioma";
                    labels = new String[]{"🇧🇬 Búlgaro", "🇬🇧 Inglés", "🇪🇸 Español"};
                } else {
                    title = "Select language";
                    labels = new String[]{"🇧🇬 Bulgarian", "🇬🇧 English", "🇪🇸 Spanish"};
                }
                String[] codes={"bg","en","es"};
                new AlertDialog.Builder(activity).setTitle(title)
                    .setItems(labels,(dialog,which)->{
                        selectedLanguage=codes[which];
                        activity.getSharedPreferences("faceforge_localization",Context.MODE_PRIVATE).edit().putString("selected_language",codes[which]).apply();
                        translations=null;
                        activity.recreate();
                    }).show();
            });
            ImageView telegram = new ImageView(activity);
            telegram.setTag("faceforge-telegram-floating");
            try {
                String icon = "bg".equals(language()) ? "bg.png" : ("es".equals(language()) ? "esp.png" : "eng.png");
                InputStream in=activity.getAssets().open("locale-icons/"+icon);
                telegram.setImageBitmap(BitmapFactory.decodeStream(in)); in.close();
            } catch(Exception ignored) { telegram.setImageResource(android.R.drawable.sym_action_chat); }
            telegram.setScaleType(ImageView.ScaleType.CENTER_CROP);
            telegram.setBackground(roundButton());
            telegram.setClipToOutline(true);
            FrameLayout.LayoutParams tp=new FrameLayout.LayoutParams((int)(54*d),(int)(54*d),Gravity.BOTTOM|Gravity.END);
            tp.bottomMargin=(int)(28*d); tp.rightMargin=(int)(14*d);
            root.addView(telegram,tp);
            telegram.setOnClickListener(v -> openTelegram(activity,"https://t.me/SamsungGalaxywatchBulgaria"));
        });
    }

    /** Rebinds the developer credit link when the About screen is composed. */
    public static void installSheriffTelegramLink(Activity activity) {
        if (activity == null || activity.isFinishing() || activity.isDestroyed()) return;
        final View decor = activity.getWindow().getDecorView();
        final Handler handler = new Handler(activity.getMainLooper());
        final long deadline = android.os.SystemClock.uptimeMillis() + 60000L;
        final Runnable[] scan = new Runnable[1];
        scan[0] = () -> {
            if (activity.isFinishing() || activity.isDestroyed()) return;
            bindSheriffTelegramLink(decor, activity);
            if (android.os.SystemClock.uptimeMillis() < deadline) handler.postDelayed(scan[0], 750L);
        };
        decor.post(scan[0]);
    }

    private static void bindSheriffTelegramLink(View view, Activity activity) {
        if (view instanceof TextView) {
            TextView text = (TextView) view;
            CharSequence label = text.getText();
            if (label != null && "Sheriff79".equalsIgnoreCase(label.toString().trim())
                    && !"faceforge-sheriff-telegram-link".equals(text.getTag())) {
                text.setTag("faceforge-sheriff-telegram-link");
                text.setOnClickListener(v -> openTelegram(activity, "https://t.me/SamsungGalaxywatchBulgaria"));
            }
        }
        if (view instanceof ViewGroup) {
            ViewGroup group = (ViewGroup) view;
            for (int i = 0; i < group.getChildCount(); i++) {
                bindSheriffTelegramLink(group.getChildAt(i), activity);
            }
        }
    }

    private static android.graphics.drawable.Drawable roundButton() {
        GradientDrawable bg=new GradientDrawable();
        bg.setColor(Color.rgb(8,35,65)); bg.setCornerRadius(1000);
        bg.setStroke(2,Color.WHITE); return bg;
    }

    private static void openTelegram(Context context,String url) {
        try {
            Intent i=new Intent(Intent.ACTION_VIEW,Uri.parse(url));
            i.setPackage("org.telegram.messenger.web");
            context.startActivity(i);
        } catch(Exception missing) {
            try { context.startActivity(new Intent(Intent.ACTION_VIEW,Uri.parse(url))); } catch(Exception ignored) {}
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
            frame.setClickable(false);
            frame.setFocusable(false);
            root.addView(frame, new ViewGroup.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
        });
    }

    private static Rect findWorkshopBounds(AccessibilityNodeInfo node) {
        if (node == null) return null;
        CharSequence label = node.getText();
        if (label == null) label = node.getContentDescription();
        String value = label == null ? "" : label.toString().toLowerCase(Locale.ROOT);
        if (value.contains("работилница за циферблати") ||
            value.contains("watchface workshop") || value.contains("watch face workshop") ||
            value.contains("taller de esferas") || value.contains("мастерская циферблатов")) {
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

    private static final class WorkshopTileFrame extends View {
        private final String lang;
        private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
        private final int[] colors;
        WorkshopTileFrame(Context context, String language) {
            super(context);
            lang = language;
            colors = "bg".equals(lang)
                ? new int[]{Color.rgb(0, 210, 105), Color.WHITE, Color.rgb(220, 25, 45)}
                : ("es".equals(lang)
                    ? new int[]{Color.rgb(205, 20, 35), Color.rgb(255, 205, 20), Color.rgb(205, 20, 35)}
                    : new int[]{Color.rgb(20, 95, 235), Color.WHITE, Color.rgb(225, 25, 45)});
            setWillNotDraw(false);
            setLayerType(View.LAYER_TYPE_SOFTWARE, null);
        }
        @Override protected void onDraw(Canvas canvas) {
            super.onDraw(canvas);
            AccessibilityNodeInfo info = null;
            try {
                info = getRootView().createAccessibilityNodeInfo();
                Rect bounds = findWorkshopBounds(info);
                if (bounds == null) return;
                int[] location = new int[2];
                getLocationOnScreen(location);
                float density = getResources().getDisplayMetrics().density;
                float inset = 7 * density;
                float left = bounds.left - location[0] - inset;
                float top = bounds.top - location[1] - inset;
                float right = bounds.right - location[0] + inset;
                float bottom = bounds.bottom - location[1] + inset;
                if (right <= left || bottom <= top) return;
                float radius = 25 * density;
                float stroke = 3.2f * density;
                LinearGradient gradient = new LinearGradient(left, top, right, bottom,
                    new int[]{colors[0], colors[1], colors[2]}, null, Shader.TileMode.CLAMP);
                paint.setStyle(Paint.Style.STROKE);
                paint.setShader(gradient);
                paint.setStrokeWidth(stroke * 4.2f);
                paint.setColor(Color.WHITE);
                paint.setShadowLayer(18 * density, 0, 0, colors[0]);
                canvas.drawRoundRect(left, top, right, bottom, radius, radius, paint);
                paint.clearShadowLayer();
                paint.setStrokeWidth(stroke * 2.0f);
                paint.setShadowLayer(12 * density, 0, 0, colors[2]);
                canvas.drawRoundRect(left, top, right, bottom, radius, radius, paint);
                paint.clearShadowLayer();
                paint.setStrokeWidth(stroke);
                canvas.drawRoundRect(left, top, right, bottom, radius, radius, paint);
                paint.setShader(null);
                paint.setColor(Color.WHITE);
                paint.setStrokeWidth(Math.max(1f, density));
                paint.setAlpha(190);
                canvas.drawRoundRect(left + stroke * 1.8f, top + stroke * 1.8f,
                    right - stroke * 1.8f, bottom - stroke * 1.8f,
                    Math.max(0, radius - stroke), Math.max(0, radius - stroke), paint);
                paint.setAlpha(255);
            } catch (Exception ignored) {
            } finally {
                if (info != null) info.recycle();
            }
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
