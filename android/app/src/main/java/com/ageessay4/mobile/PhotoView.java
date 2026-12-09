package com.ageessay4.mobile;
import android.content.Context;
import android.graphics.*;
import android.view.*;

/** Crop coordinates are measured in the displayed bitmap, not guessed from file paths. */
public final class PhotoView extends View {
 public Bitmap bitmap;final RectF bounds=new RectF(),selection=new RectF();float startX,startY;boolean selecting=false;
 final Paint paint=new Paint(Paint.ANTI_ALIAS_FLAG);
 public PhotoView(Context c,Bitmap b){super(c);bitmap=b;setMinimumHeight((int)(260*c.getResources().getDisplayMetrics().density));setContentDescription("照片预览，拖动框选文字范围");}
 protected void onDraw(Canvas canvas){super.onDraw(canvas);canvas.drawColor(Color.rgb(25,27,31));float scale=Math.min(getWidth()/(float)bitmap.getWidth(),getHeight()/(float)bitmap.getHeight());float w=bitmap.getWidth()*scale,h=bitmap.getHeight()*scale;bounds.set((getWidth()-w)/2,(getHeight()-h)/2,(getWidth()+w)/2,(getHeight()+h)/2);canvas.drawBitmap(bitmap,null,bounds,paint);if(selection.width()>4){paint.setStyle(Paint.Style.STROKE);paint.setColor(0xffff6771);paint.setStrokeWidth(3);canvas.drawRect(selection,paint);paint.setStyle(Paint.Style.FILL);}}
 public boolean onTouchEvent(MotionEvent event){float x=Math.max(bounds.left,Math.min(bounds.right,event.getX())),y=Math.max(bounds.top,Math.min(bounds.bottom,event.getY()));if(event.getAction()==MotionEvent.ACTION_DOWN){startX=x;startY=y;selecting=true;getParent().requestDisallowInterceptTouchEvent(true);}if(selecting){selection.set(Math.min(startX,x),Math.min(startY,y),Math.max(startX,x),Math.max(startY,y));invalidate();}if(event.getAction()==MotionEvent.ACTION_UP||event.getAction()==MotionEvent.ACTION_CANCEL){selecting=false;getParent().requestDisallowInterceptTouchEvent(false);performClick();}return true;}
 public boolean performClick(){super.performClick();return true;}
 public void rotate(){Matrix m=new Matrix();m.setRotate(90);bitmap=Bitmap.createBitmap(bitmap,0,0,bitmap.getWidth(),bitmap.getHeight(),m,true);selection.setEmpty();invalidate();}
 public Bitmap cropped(){if(selection.width()<12||selection.height()<12||bounds.width()==0)return bitmap;float sx=bitmap.getWidth()/bounds.width(),sy=bitmap.getHeight()/bounds.height();int x=Math.max(0,(int)((selection.left-bounds.left)*sx)),y=Math.max(0,(int)((selection.top-bounds.top)*sy));int w=Math.min(bitmap.getWidth()-x,Math.max(1,(int)(selection.width()*sx))),h=Math.min(bitmap.getHeight()-y,Math.max(1,(int)(selection.height()*sy)));return Bitmap.createBitmap(bitmap,x,y,w,h);}
}
