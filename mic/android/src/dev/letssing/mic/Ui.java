package dev.letssing.mic;

import android.content.Context;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.graphics.drawable.RippleDrawable;
import android.content.res.ColorStateList;
import android.text.InputType;
import android.view.Gravity;
import android.view.View;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.TextView;

/** Colores, tipografía y piezas de la interfaz (sin bibliotecas externas). */
final class Ui {
    static final int BG_TOP = Color.rgb(28, 12, 58);
    static final int BG_BOTTOM = Color.rgb(74, 18, 92);
    static final int CARD_STROKE = Color.argb(40, 255, 255, 255);
    static final int TEXT = Color.WHITE;
    static final int TEXT_DIM = Color.rgb(201, 189, 230);
    static final int ACCENT = Color.rgb(255, 77, 166);
    static final int ACCENT_2 = Color.rgb(140, 92, 255);
    static final int GOOD = Color.rgb(64, 220, 150);
    static final int WARN = Color.rgb(255, 196, 64);
    static final int BAD = Color.rgb(255, 92, 92);
    /** Colores de jugador 1 a 4 (azul, rosa, verde, amarillo). */
    static final int[] PLAYER = {Color.rgb(64, 160, 255), Color.rgb(255, 77, 166), Color.rgb(64, 220, 150),
            Color.rgb(255, 196, 64)};

    private Ui() {
    }

    static int dp(Context c, float v) {
        return Math.round(v * c.getResources().getDisplayMetrics().density);
    }

    static GradientDrawable round(int color, float radiusPx) {
        GradientDrawable d = new GradientDrawable();
        d.setColor(color);
        d.setCornerRadius(radiusPx);
        return d;
    }

    static GradientDrawable card(Context c) {
        GradientDrawable d = round(Color.argb(34, 255, 255, 255), dp(c, 20));
        d.setStroke(dp(c, 1), CARD_STROKE);
        return d;
    }

    static GradientDrawable background() {
        GradientDrawable d = new GradientDrawable(GradientDrawable.Orientation.TOP_BOTTOM, new int[]{BG_TOP, BG_BOTTOM});
        return d;
    }

    static TextView text(Context c, String s, float sp, int color, boolean bold) {
        TextView t = new TextView(c);
        t.setText(s);
        t.setTextSize(sp);
        t.setTextColor(color);
        if (bold) t.setTypeface(Typeface.create("sans-serif-medium", Typeface.BOLD));
        return t;
    }

    static TextView button(Context c, String s, int color, View.OnClickListener l) {
        TextView b = text(c, s, 17, Color.WHITE, true);
        b.setGravity(Gravity.CENTER);
        b.setAllCaps(false);
        b.setPadding(dp(c, 18), dp(c, 14), dp(c, 18), dp(c, 14));
        b.setBackground(new RippleDrawable(ColorStateList.valueOf(Color.argb(70, 255, 255, 255)),
                round(color, dp(c, 28)), null));
        b.setClickable(true);
        b.setFocusable(true);
        b.setOnClickListener(l);
        return b;
    }

    static TextView ghostButton(Context c, String s, View.OnClickListener l) {
        TextView b = button(c, s, Color.argb(40, 255, 255, 255), l);
        b.setTextSize(15);
        return b;
    }

    static void setButtonColor(TextView b, int color) {
        Context c = b.getContext();
        b.setBackground(new RippleDrawable(ColorStateList.valueOf(Color.argb(70, 255, 255, 255)),
                round(color, dp(c, 28)), null));
    }

    static EditText field(Context c, String value, String hint) {
        EditText e = new EditText(c);
        e.setText(value);
        e.setHint(hint);
        e.setHintTextColor(Color.argb(120, 255, 255, 255));
        e.setSingleLine(true);
        e.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_CAP_WORDS);
        e.setTextColor(Color.WHITE);
        e.setTextSize(17);
        GradientDrawable d = round(Color.argb(40, 255, 255, 255), dp(c, 14));
        d.setStroke(dp(c, 1), Color.argb(60, 255, 255, 255));
        e.setBackground(d);
        e.setPadding(dp(c, 16), dp(c, 12), dp(c, 16), dp(c, 12));
        return e;
    }

    static TextView chip(Context c, String s, int color) {
        TextView t = text(c, s, 13, Color.WHITE, true);
        t.setPadding(dp(c, 12), dp(c, 5), dp(c, 12), dp(c, 5));
        t.setBackground(round(color, dp(c, 14)));
        return t;
    }

    static void setChip(TextView t, String s, int color) {
        t.setText(s);
        t.setBackground(round(color, dp(t.getContext(), 14)));
    }

    static LinearLayout column(Context c) {
        LinearLayout l = new LinearLayout(c);
        l.setOrientation(LinearLayout.VERTICAL);
        return l;
    }

    static LinearLayout row(Context c) {
        LinearLayout l = new LinearLayout(c);
        l.setOrientation(LinearLayout.HORIZONTAL);
        l.setGravity(Gravity.CENTER_VERTICAL);
        return l;
    }

    static LinearLayout cardColumn(Context c) {
        LinearLayout l = column(c);
        l.setBackground(card(c));
        int p = dp(c, 18);
        l.setPadding(p, p, p, p);
        return l;
    }

    static LinearLayout.LayoutParams matchWrap(Context c, int topDp) {
        LinearLayout.LayoutParams p = new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT,
                LinearLayout.LayoutParams.WRAP_CONTENT);
        p.topMargin = dp(c, topDp);
        return p;
    }

    static LinearLayout.LayoutParams weight(float w) {
        return new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, w);
    }

    static int alpha(int color, int a) {
        return Color.argb(a, Color.red(color), Color.green(color), Color.blue(color));
    }
}
