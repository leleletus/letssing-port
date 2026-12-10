package dev.letssing.mic;

import android.content.Context;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.Paint;
import android.graphics.RectF;
import android.view.View;

/** Barra de puntuación redondeada que se mueve suave hacia su valor. */
final class Bar extends View {
    private final Paint back = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Paint fill = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final RectF r = new RectF();
    private float value, shown;

    Bar(Context c, int color) {
        super(c);
        back.setColor(Color.argb(40, 255, 255, 255));
        fill.setColor(color);
    }

    void set(float v01) {
        value = Math.max(0, Math.min(1, v01));
        invalidate();
    }

    @Override
    protected void onMeasure(int w, int h) {
        setMeasuredDimension(MeasureSpec.getSize(w), Ui.dp(getContext(), 10));
    }

    @Override
    protected void onDraw(Canvas c) {
        shown += (value - shown) * 0.2f;
        float h = getHeight(), w = getWidth();
        r.set(0, 0, w, h);
        c.drawRoundRect(r, h / 2, h / 2, back);
        if (shown > 0.002f) {
            r.set(0, 0, Math.max(h, w * shown), h);
            c.drawRoundRect(r, h / 2, h / 2, fill);
        }
        if (Math.abs(value - shown) > 0.002f) postInvalidateOnAnimation();
    }
}
