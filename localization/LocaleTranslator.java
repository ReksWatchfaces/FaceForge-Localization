package ru.sheriff79.faceforge;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Context;
import android.content.SharedPreferences;
import android.content.Intent;
import android.net.Uri;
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
import android.view.MotionEvent;
import android.view.ViewConfiguration;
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

    private static String phoneUiLanguage() {
        String system = Locale.getDefault().getLanguage();
        if ("bg".equals(system) || "en".equals(system) || "es".equals(system)) return system;
        return "bg";
    }

    private static String language() {
        // An explicit in-app choice wins. Until the user chooses, follow the
        // Android locale when supported and use Bulgarian as the project default.
        String saved = selectedLanguage;
        Context context = appContext;
        if (saved == null && context != null) {
            saved = context.getSharedPreferences("faceforge_localization", Context.MODE_PRIVATE)
                .getString("selected_language", null);
        }
        if ("bg".equals(saved) || "en".equals(saved) || "es".equals(saved)) return saved;
        String system = Locale.getDefault().getLanguage();
        if ("bg".equals(system) || "en".equals(system) || "es".equals(system)) return system;
        return "bg";
    }

    public static String translate(String source) {
        if (source == null || source.length() == 0) return source;
        String lang = language();
        String warning = source.trim().replaceAll("\\s+", " ").toLowerCase(Locale.ROOT);
        if (warning.contains("копирование, перевод, изменение и перепаковка") || warning.contains("копирование и размещение приложения на других ресурсах без разрешения") || warning.contains("copying, translating, modifying, and repackaging the application")) return "";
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
        // Correct additional English home-screen/editor labels reported from device screenshots.
        String normalized = source.trim().replaceAll("\\s+", " ").toLowerCase(Locale.ROOT);

        // Precise UI wording corrections requested for the BG/EN/ES release.
        if (normalized.equals("копирование, перевод, изменение и перепаковка приложений запрещены. изменённая копия не работает.")
                || normalized.equals("копирование, перевод, изменение и перепаковка приложения запрещены. измененная копия не работает.")
                || normalized.equals("копирование, перевод, изменение и перепаковка приложения запрещены. изменённая копия не работает.")
                || normalized.equals("copying, translating, modifying, and repackaging the application are prohibited. the modified copy does not work.")) {
            if ("bg".equals(lang)) return "Копирането, преводът, промяната и преопаковането на приложението са забранени. Промененото копие не работи.";
            if ("es".equals(lang)) return "Está prohibido copiar, traducir, modificar y volver a empaquetar la aplicación. La copia modificada no funciona.";
            return "Copying, translating, modifying, and repackaging the application are prohibited. The modified copy does not work.";
        }
        if (normalized.equals("долу") || normalized.equals("вниз") || normalized.equals("внизу")) {
            if ("bg".equals(lang)) return "Долу";
            if ("es".equals(lang)) return "Abajo";
            return "Bottom";
        }
        if (normalized.equals("стрелците") || normalized.equals("стрелцы") || normalized.equals("стрелци")) {
            if ("bg".equals(lang)) return "Стрелките";
            if ("es".equals(lang)) return "Flechas";
            return "Arrows";
        }
        if (normalized.equals("секундичка") || normalized.equals("секундочка") || normalized.equals("секунда")) {
            if ("bg".equals(lang)) return "Секунда";
            if ("es".equals(lang)) return "Segundo";
            return "Second";
        }
        if (normalized.equals("карты 16стилй)") || normalized.equals("карты (16 стилей)")
                || normalized.equals("карты(16 стилей)") || normalized.equals("карты 16 стилей")) {
            if ("bg".equals(lang)) return "Карти (16 стила)";
            if ("es".equals(lang)) return "Tarjetas (16 estilos)";
            return "Cards (16 styles)";
        }
        if (normalized.equals("помощник на печати") || normalized.equals("помощник печати")
                || normalized.equals("помощник по циферблатам") || normalized.equals("помощник за печати")
                || normalized.equals("stamp assistant") || normalized.equals("watchface assistant")
                || normalized.equals("dial workshop") || normalized.equals("watch face workshop")) {
            if ("bg".equals(lang)) return "Майсторска работилница за циферблати";
            if ("es".equals(lang)) return "Taller de esferas";
            return "Watch Face Workshop";
        }
        if (normalized.equals("създайте, превьрнете и поставете на часовник в докосване")
                || normalized.equals("създайте, превърнете и поставете на часовник в докосване")
                || normalized.equals("създайте, превърнете и поставете на часовника с едно докосване")
                || normalized.equals("создайте, преобразуйте и установите на часы одним касанием")
                || normalized.equals("create, convert and install on the watch with one touch")) {
            if ("bg".equals(lang)) return "Създавайте, конвертирайте и поставете на часовника с едно докосване";
            if ("es".equals(lang)) return "Crea, convierte e instala en el reloj con un solo toque";
            return "Create, convert and install on the watch with one touch";
        }
        if (normalized.equals("hourgalaxy") || normalized.equals("watchgalaxy")) {
            if ("bg".equals(lang)) return "WatchGalaxy";
            if ("es".equals(lang)) return "WatchGalaxy";
            return "WatchGalaxy";
        }
        if (normalized.equals("imports of huawei / wear os / zepp")
                || normalized.equals("import from huawei / wear os / zepp")) {
            if ("bg".equals(lang)) return "Импорт от Huawei / Wear OS / Zepp";
            if ("es".equals(lang)) return "Importar desde Huawei / Wear OS / Zepp";
            return "Import from Huawei / Wear OS / Zepp";
        }
        if (normalized.equals("an empty canvas in the editor")
                || normalized.equals("a blank canvas in the editor")) {
            if ("bg".equals(lang)) return "Празно платно в редактора";
            if ("es".equals(lang)) return "Un lienzo en blanco en el editor";
            return "A blank canvas in the editor";
        }
        if (normalized.equals("apk for clocks and apps")
                || normalized.equals("watch and app apk files")) {
            if ("bg".equals(lang)) return "APK файлове за часовници и приложения";
            if ("es".equals(lang)) return "Archivos APK para relojes y aplicaciones";
            return "Watch and app APK files";
        }
        if (normalized.equals("qr zepp from image or photo")
                || normalized.equals("import zepp qr code from image or photo")) {
            if ("bg".equals(lang)) return "Импортиране на Zepp QR код от изображение или снимка";
            if ("es".equals(lang)) return "Importar código QR de Zepp desde una imagen o foto";
            return "Import Zepp QR code from image or photo";
        }
        if (normalized.equals("vorkshop") || normalized.equals("workshop")) {
            if ("bg".equals(lang)) return "Работилница";
            if ("es".equals(lang)) return "Taller";
            return "Workshop";
        }
        if (normalized.equals("инструкция") || normalized.equals("инструкции")
                || normalized.equals("руководство") || normalized.equals("помощь")) {
            if ("bg".equals(lang)) return "Инструкции";
            if ("es".equals(lang)) return "Instrucciones";
            return "Instructions";
        }
        if (normalized.equals("мой номер") || normalized.equals("мой циферблат")
                || normalized.equals("my number") || normalized.equals("my dial")) {
            if ("bg".equals(lang)) return "Моят циферблат";
            if ("es".equals(lang)) return "Mi esfera";
            return "My Dial";
        }
        if (normalized.equals("набирательная мастерская")
                || normalized.equals("dial workshop") || normalized.equals("watch face workshop")
                || normalized.equals("watchface workshop")
                || normalized.equals("помощник за печати")
                || normalized.equals("помощник по циферблатам")
                || normalized.equals("помощник циферблатов")
                || normalized.equals("stamp assistant")
                || normalized.equals("watchface assistant")) {
            if ("bg".equals(lang)) return "Майсторска работилница за циферблати";
            if ("es".equals(lang)) return "Taller de esferas";
            return "Watch Face Workshop";
        }
        if (normalized.equals("создание, конвертирование и ввод часов в одно касание")
                || normalized.equals("создание, конвертирование и установка циферблатов в одно касание")
                || normalized.equals("създайте, превьрнете и поставете на часовника в докосване")
                || normalized.equals("създайте, превърнете и поставете на часовника в докосване")
                || normalized.equals("създайте, превьрнете и поставете на часовника с едно докосване")
                || normalized.equals("създайте, превърнете и поставете на часовника с едно докосване")
                || normalized.equals("създайте, превьрнете и поставете на часовника в докосване. създаване, конвертиране и въвеждане на часовника с едно докосване.")
                || normalized.equals("създаване, конвертиране и въвеждане на часовника с едно докосване")
                || normalized.equals("създаване, конвертиране и инсталиране на циферблати с едно докосване")
                || normalized.equals("create, convert and install watch faces with one touch")
                || normalized.equals("create, convert and install watch faces with one tap")
                || normalized.equals("crea, convierte e instala esferas con un solo toque")) {
            if ("bg".equals(lang)) return "Създавайте, конвертирайте и поставете на часовника с едно докосване";
            if ("es".equals(lang)) return "Crear, convertir e instalar esferas con un solo toque";
            return "Create, convert and install watch faces with one tap";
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


    /** Adds language selection and a draggable Telegram floating action control. */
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
            language.setText("bg".equals(language()) ? "🇧🇬" : ("es".equals(language()) ? "🇪🇸" : "🇬🇧"));
            language.setTextSize(25);
            language.setGravity(Gravity.CENTER);
            language.setTextColor(Color.WHITE);
            language.setBackground(roundButton());
            FrameLayout.LayoutParams lp = new FrameLayout.LayoutParams((int)(48*d),(int)(48*d),Gravity.TOP|Gravity.END);
            lp.topMargin=(int)(76*d); lp.rightMargin=(int)(12*d);
            root.addView(language,lp);
            language.setOnClickListener(v -> {
                String[] codes={"bg","en","es"};
                // Keep the menu labels synchronized with the currently selected FaceForge language.
                String phoneLang = language();
                String[] labels;
                if ("en".equals(phoneLang)) {
                    labels = new String[]{"🇧🇬  Bulgarian","🇬🇧  English","🇪🇸  Spanish"};
                } else if ("es".equals(phoneLang)) {
                    labels = new String[]{"🇧🇬  Búlgaro","🇬🇧  Inglés","🇪🇸  Español"};
                } else {
                    labels = new String[]{"🇧🇬  Български","🇬🇧  Английски","🇪🇸  Испански"};
                }
                String title = "bg".equals(phoneLang) ? "Език" : ("es".equals(phoneLang) ? "Idioma" : "Language");
                android.widget.ArrayAdapter<String> languageAdapter = new android.widget.ArrayAdapter<String>(
                    activity, android.R.layout.simple_list_item_1, labels) {
                    @Override public View getView(int position, View convertView, ViewGroup parent) {
                        TextView row = convertView instanceof TextView ? (TextView)convertView : new TextView(activity);
                        row.setText(getItem(position));
                        row.setTextColor(Color.WHITE);
                        row.setTextSize(15);
                        row.setGravity(Gravity.CENTER_VERTICAL);
                        row.setSingleLine(true);
                        row.setMinHeight((int)(42*d));
                        row.setPadding((int)(16*d), (int)(7*d), (int)(16*d), (int)(7*d));
                        row.setBackgroundColor(Color.TRANSPARENT);
                        return row;
                    }
                };
                AlertDialog chooser = new AlertDialog.Builder(activity)
                    .setTitle(title)
                    .setAdapter(languageAdapter,(dialog,which)->{
                        if (which < 0 || which >= codes.length) return;
                        selectedLanguage=codes[which];
                        activity.getSharedPreferences("faceforge_localization",Context.MODE_PRIVATE)
                            .edit().putString("selected_language",codes[which]).apply();
                        translations=null;
                        activity.recreate();
                    }).create();
                chooser.setOnShowListener(ignored -> {
                    android.view.Window window = chooser.getWindow();
                    if (window != null) {
                        GradientDrawable menuBackground = new GradientDrawable();
                        menuBackground.setColor(PANEL);
                        menuBackground.setCornerRadius(16*d);
                        menuBackground.setStroke(Math.max(1,(int)(1*d)), Color.rgb(55,91,125));
                        window.setBackgroundDrawable(menuBackground);
                        window.setLayout((int)(280*d), ViewGroup.LayoutParams.WRAP_CONTENT);
                        window.addFlags(android.view.WindowManager.LayoutParams.FLAG_DIM_BEHIND);
                        android.view.WindowManager.LayoutParams params = window.getAttributes();
                        params.dimAmount = 0.55f;
                        window.setAttributes(params);
                    }
                    android.widget.ListView options = chooser.getListView();
                    options.setBackgroundColor(PANEL);
                    options.setDivider(new android.graphics.drawable.ColorDrawable(Color.rgb(42,68,94)));
                    options.setDividerHeight(Math.max(1,(int)(1*d)));
                    options.setPadding(0,(int)(5*d),0,(int)(5*d));
                    options.setOverScrollMode(View.OVER_SCROLL_NEVER);
                });
                chooser.show();
            });

            ImageView telegram = new ImageView(activity);
            telegram.setTag("faceforge-telegram-floating");
            try {
                String phoneLanguage = language();
                String icon = "bg".equals(phoneLanguage) ? "bg.png" : ("es".equals(phoneLanguage) ? "esp.png" : "eng.png");
                InputStream in=activity.getAssets().open("locale-icons/"+icon);
                try { telegram.setImageBitmap(BitmapFactory.decodeStream(in)); } finally { in.close(); }
            } catch(Exception ignored) { telegram.setImageResource(android.R.drawable.sym_action_chat); }
            telegram.setScaleType(ImageView.ScaleType.CENTER_CROP);
            telegram.setBackground(roundButton());
            telegram.setClipToOutline(true);

            final int buttonSize = (int)(54*d);
            final int margin = (int)(14*d);
            final android.content.SharedPreferences positionPrefs =
                activity.getSharedPreferences("faceforge_telegram_button", Context.MODE_PRIVATE);
            FrameLayout.LayoutParams tp = new FrameLayout.LayoutParams(buttonSize,buttonSize,Gravity.TOP|Gravity.START);
            int maxX = Math.max(0, root.getWidth() - buttonSize);
            int maxY = Math.max(0, root.getHeight() - buttonSize);
            int savedX = positionPrefs.getInt("x", -1);
            int savedY = positionPrefs.getInt("y", -1);
            tp.leftMargin = savedX >= 0 ? Math.min(savedX,maxX) : Math.max(0,root.getWidth()-buttonSize-margin);
            tp.topMargin = savedY >= 0 ? Math.min(savedY,maxY) : Math.max(0,root.getHeight()-buttonSize-(int)(28*d));
            root.addView(telegram,tp);

            telegram.setOnClickListener(v -> openTelegram(activity,"https://t.me/SamsungGalaxywatchBulgaria"));
            // The original APK exposes the author label as "Sheriff79".
            // Make that label open the same official Telegram community link.
            // The About submenu is opened after startup; rescan the view tree whenever
            // Android lays out the menu so Sheriff79 remains clickable there.
            root.getViewTreeObserver().addOnGlobalLayoutListener(
                () -> wireSheriffTelegramLinks(root, activity));
            final float touchSlop = ViewConfiguration.get(activity).getScaledTouchSlop();
            telegram.setOnTouchListener(new View.OnTouchListener() {
                private float downRawX, downRawY;
                private int startLeft, startTop;
                private boolean dragging;
                @Override public boolean onTouch(View view, MotionEvent event) {
                    FrameLayout.LayoutParams params = (FrameLayout.LayoutParams)view.getLayoutParams();
                    switch (event.getActionMasked()) {
                        case MotionEvent.ACTION_DOWN:
                            downRawX = event.getRawX();
                            downRawY = event.getRawY();
                            startLeft = params.leftMargin;
                            startTop = params.topMargin;
                            dragging = false;
                            return true;
                        case MotionEvent.ACTION_MOVE:
                            float dx = event.getRawX() - downRawX;
                            float dy = event.getRawY() - downRawY;
                            if (!dragging && (Math.abs(dx) > touchSlop || Math.abs(dy) > touchSlop)) dragging = true;
                            if (dragging) {
                                int maxLeft = Math.max(0,root.getWidth()-view.getWidth());
                                int maxTop = Math.max(0,root.getHeight()-view.getHeight());
                                params.leftMargin = Math.max(0,Math.min(maxLeft,startLeft+(int)dx));
                                params.topMargin = Math.max(0,Math.min(maxTop,startTop+(int)dy));
                                root.updateViewLayout(view,params);
                            }
                            return true;
                        case MotionEvent.ACTION_UP:
                            if (dragging) {
                                positionPrefs.edit().putInt("x",params.leftMargin).putInt("y",params.topMargin).apply();
                            } else {
                                view.performClick();
                            }
                            return true;
                        case MotionEvent.ACTION_CANCEL:
                            return true;
                    }
                    return true;
                }
            });
        });
    }

    private static void wireSheriffTelegramLinks(View view, Activity activity) {
        if (view == null) return;
        if (view instanceof TextView) {
            CharSequence text = ((TextView) view).getText();
            CharSequence description = view.getContentDescription();
            String label = (text == null ? "" : text.toString()) + " " +
                (description == null ? "" : description.toString());
            if (label.toLowerCase(Locale.ROOT).contains("sheriff79")) {
                view.setClickable(true);
                view.setOnClickListener(v ->
                    openTelegram(activity, "https://t.me/SamsungGalaxywatchBulgaria"));
            }
        }
        if (view instanceof ViewGroup) {
            ViewGroup group = (ViewGroup) view;
            for (int i = 0; i < group.getChildCount(); i++) {
                wireSheriffTelegramLinks(group.getChildAt(i), activity);
            }
        }
    }

    private static android.graphics.drawable.Drawable roundButton() {
        GradientDrawable bg=new GradientDrawable();
        bg.setColor(Color.rgb(8,35,65)); bg.setCornerRadius(1000);
        bg.setStroke(2,Color.WHITE); return bg;
    }

    private static void openTelegram(Context context,String url) {
        Uri uri = Uri.parse(url);
        String[] packages = {"org.telegram.messenger.web", "org.telegram.messenger"};
        for (String packageName : packages) {
            Intent telegram = new Intent(Intent.ACTION_VIEW, uri);
            telegram.addCategory(Intent.CATEGORY_BROWSABLE);
            telegram.setPackage(packageName);
            if (!(context instanceof Activity)) telegram.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
            try {
                context.startActivity(telegram);
                return;
            } catch (Exception unavailable) {
                // Try the next installed Telegram package, then a browser.
            }
        }
        Intent fallback = new Intent(Intent.ACTION_VIEW, uri);
        fallback.addCategory(Intent.CATEGORY_BROWSABLE);
        if (!(context instanceof Activity)) fallback.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
        try {
            context.startActivity(fallback);
        } catch (Exception noHandler) {
            android.widget.Toast.makeText(context, "Не е намерено приложение за отваряне на Telegram връзката.", android.widget.Toast.LENGTH_LONG).show();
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
        if (value.contains("майсторска работилница за циферблати") || value.contains("работилница за циферблати") ||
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
        if ("bg".equals(lang)) return "Превод и локализация: Георги Захариев 🇧🇬";
        if ("es".equals(lang)) return "Traducción y localización: Georgi Zahariev 🇪🇸";
        return "Translated & localized by Georgi Zahariev 🇬🇧";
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
            AccessibilityNodeInfo info = null;
            try {
                info = getRootView().createAccessibilityNodeInfo();
                // Show a subtle full flag only on the home workshop screen.
                if (findWorkshopBounds(info) != null) {
                    drawSoftFlag(canvas, getWidth(), getHeight(), lang);
                } else {
                    float t = Math.max(5*density, getResources().getDisplayMetrics().density*7);
                    float w=getWidth(), h=getHeight();
                    drawBand(canvas,0,0,w,t,lang);
                    drawBand(canvas,0,h-t,w,h,lang);
                    drawBand(canvas,0,t,t,h-t,lang);
                    drawBand(canvas,w-t,t,w,h-t,lang);
                }
            } catch (Exception ignored) {
            } finally {
                if (info != null) info.recycle();
            }
        }
    }

    private static void drawSoftFlag(Canvas canvas, float width, float height, String lang) {
        Paint p = new Paint(Paint.ANTI_ALIAS_FLAG);
        if ("bg".equals(lang)) {
            int[] colors = {Color.WHITE, Color.rgb(0,150,80), Color.rgb(210,25,40)};
            p.setAlpha(24);
            for (int i=0;i<3;i++) {
                p.setColor(colors[i]);
                canvas.drawRect(0, height*i/3f, width, height*(i+1)/3f, p);
            }
        } else if ("es".equals(lang)) {
            int[] colors = {Color.rgb(190,20,35), Color.rgb(245,190,20), Color.rgb(190,20,35)};
            float[] heights = {0.25f,0.5f,0.25f};
            float y=0;
            p.setAlpha(25);
            for (int i=0;i<3;i++) {
                float next=y+height*heights[i];
                p.setColor(colors[i]);
                canvas.drawRect(0,y,width,next,p);
                y=next;
            }
        } else {
            p.setColor(Color.rgb(15,35,105)); p.setAlpha(22);
            canvas.drawRect(0,0,width,height,p);
            p.setColor(Color.WHITE); p.setAlpha(25); p.setStrokeWidth(Math.max(5,height*0.10f));
            canvas.drawLine(0,0,width,height,p); canvas.drawLine(width,0,0,height,p);
            p.setColor(Color.rgb(205,25,45)); p.setAlpha(24); p.setStrokeWidth(Math.max(2,height*0.035f));
            canvas.drawLine(0,0,width,height,p); canvas.drawLine(width,0,0,height,p);
            p.setColor(Color.WHITE); p.setAlpha(30); p.setStrokeWidth(Math.max(8,width*0.12f));
            canvas.drawLine(width/2f,0,width/2f,height,p); canvas.drawLine(0,height/2f,width,height/2f,p);
            p.setColor(Color.rgb(205,25,45)); p.setAlpha(28); p.setStrokeWidth(Math.max(4,width*0.055f));
            canvas.drawLine(width/2f,0,width/2f,height,p); canvas.drawLine(0,height/2f,width,height/2f,p);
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
