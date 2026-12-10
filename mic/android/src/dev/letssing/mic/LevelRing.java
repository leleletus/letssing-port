package dev.letssing.mic;

import android.content.Context;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.Paint;
import android.graphics.RectF;
import android.graphics.Typeface;
import android.view.View;

/** Anillo grande del micrófono: el nivel de voz como arco y pulso, el número de jugador en el centro. */
final class LevelRing extends View {
    private final Paint track = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Paint arc = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Paint glow = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Paint big = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Paint small = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final RectF box = new RectF();
    private float level, shown;
    private int color = Ui.ACCENT_2;
    private String center = "", caption = "";
    private boolean active;

    LevelRing(Context c) {
        super(c);
        track.setStyle(Paint.Style.STROKE);
        track.setColor(Color.argb(45, 255, 255, 255));
        arc.setStyle(Paint.Style.STROKE);
        arc.setStrokeCap(Paint.Cap.ROUND);
        glow.setStyle(Paint.Style.FILL);
        big.setColor(Color.WHITE);
        big.setTextAlign(Paint.Align.CENTER);
        big.setTypeface(Typeface.create("sans-serif-black", Typeface.BOLD));
        small.setColor(Ui.TEXT_DIM);
        small.setTextAlign(Paint.Align.CENTER);
        small.setTypeface(Typeface.create("sans-serif-medium", Typeface.NORMAL));
    }

    /** level 0..1 (pico de los últimos ~80 ms). */
    void set(float level, int color, String center, String caption, boolean active) {
        this.level = Math.max(0, Math.min(1, level));
        this.color = color;
        this.center = center;
        this.caption = caption;
        this.active = active;
        invalidate();
    }

    @Override
    protected void onMeasure(int w, int h) {
        int size = MeasureSpec.getSize(w);
        int s = Math.min(size, Ui.dp(getContext(), 280));
        setMeasuredDimension(size, s);
    }

    @Override
    protected void onDraw(Canvas c) {
        shown += (level - shown) * (level > shown ? 0.6f : 0.18f);
        float w = getWidth(), h = getHeight();
        float r = Math.min(w, h) / 2f - Ui.dp(getContext(), 14);
        float cx = w / 2f, cy = h / 2f;
        float stroke = Ui.dp(getContext(), 14);
        track.setStrokeWidth(stroke);
        arc.setStrokeWidth(stroke);
        if (active) {
            glow.setColor(Ui.alpha(color, (int) (40 + 120 * shown)));
            c.drawCircle(cx, cy, r * (0.72f + 0.12f * shown), glow);
        }
        c.drawCircle(cx, cy, r, track);
        box.set(cx - r, cy - r, cx + r, cy + r);
        arc.setColor(active ? color : Color.argb(90, 255, 255, 255));
        float sweep = active ? Math.max(4f, 360f * shown) : 0f;
        if (sweep > 0) c.drawArc(box, -90, sweep, false, arc);
        big.setTextSize(r * (center.length() > 3 ? 0.42f : 0.62f));
        c.drawText(center, cx, cy + big.getTextSize() * 0.36f, big);
        small.setTextSize(Ui.dp(getContext(), 15));
        c.drawText(caption, cx, cy + r * 0.55f, small);
        if (Math.abs(level - shown) > 0.005f) postInvalidateOnAnimation();
    }
}
