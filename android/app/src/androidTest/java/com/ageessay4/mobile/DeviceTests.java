package com.ageessay4.mobile;
import android.app.Activity;
import android.content.*;
import android.graphics.*;
import android.net.Uri;
import androidx.test.core.app.ActivityScenario;
import androidx.test.platform.app.InstrumentationRegistry;
import androidx.test.ext.junit.runners.AndroidJUnit4;
import com.google.mlkit.vision.common.InputImage;
import com.google.mlkit.vision.text.*;
import com.google.mlkit.vision.text.latin.TextRecognizerOptions;
import com.google.mlkit.vision.text.chinese.ChineseTextRecognizerOptions;
import com.google.android.gms.tasks.Tasks;
import org.json.*;
import org.junit.*;
import org.junit.runner.RunWith;
import java.io.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;
import static org.junit.Assert.*;

@RunWith(AndroidJUnit4.class)
public class DeviceTests {
 final Context context=InstrumentationRegistry.getInstrumentation().getTargetContext();
 @Test public void photosUseRealAndroidContentProviderAndCameraNullReturn()throws Exception{
  Uri uri=AppIO.cameraUri(context);Bitmap image=Bitmap.createBitmap(800,200,Bitmap.Config.ARGB_8888);image.eraseColor(Color.WHITE);try(OutputStream out=context.getContentResolver().openOutputStream(uri)){assertNotNull(out);image.compress(Bitmap.CompressFormat.PNG,100,out);}Bitmap decoded=AppIO.image(context,uri);assertEquals(800,decoded.getWidth());assertEquals(200,decoded.getHeight());assertEquals("content",uri.getScheme());
  try(ActivityScenario<MainActivity> scenario=ActivityScenario.launch(MainActivity.class)){scenario.onActivity(activity->{activity.store.prefs.edit().putBoolean("ai_selected",true).apply();activity.navigate("作文批改");activity.answer.setText("Original answer must survive.");activity.saveDraft();activity.pendingCamera=uri;activity.photoTarget="answer";activity.onActivityResult(MainActivity.CAPTURE_PHOTO,Activity.RESULT_OK,null);});Thread.sleep(1000);scenario.onActivity(activity->{assertNotNull(activity.currentDialog);assertTrue(activity.currentDialog.isShowing());assertEquals("Original answer must survive.",activity.store.draft("作文_answer"));activity.currentDialog.dismiss();});}
 }
 @Test public void bundledEnglishAndChineseOcrWorkWithoutGooglePlay()throws Exception{
  for(String language:new String[]{"en","zh"}){Bitmap image=Bitmap.createBitmap(1400,180,Bitmap.Config.ARGB_8888);image.eraseColor(Color.WHITE);Paint paint=new Paint(3);paint.setColor(Color.BLACK);paint.setTextSize(48);Canvas canvas=new Canvas(image);canvas.drawText(language.equals("en")?"Teachers pass on knowledge.":"在中国，尊师重教是一种传统美德。",24,96,paint);TextRecognizer recognizer=language.equals("en")?TextRecognition.getClient(TextRecognizerOptions.DEFAULT_OPTIONS):TextRecognition.getClient(new ChineseTextRecognizerOptions.Builder().build());try{Text result=Tasks.await(recognizer.process(InputImage.fromBitmap(image,0)),45,TimeUnit.SECONDS);assertTrue(result.getText(),result.getText().contains(language.equals("en")?"Teachers":"尊师重教"));}finally{recognizer.close();}}
 }
 @Test public void pdfHasMultipleCompletePagesAndSupportsChinese()throws Exception{
  Store store=new Store(context);JSONObject result=new JSONObject().put("score",11).put("review","中文点评：围绕阅读经历提供具体建议。").put("rewrite","Reading helps students learn.").put("grammar",new JSONArray().put(new JSONObject().put("original","reading improve").put("correction","reading improves").put("reason","单数主语第三人称一般现在时。")));StringBuilder original=new StringBuilder();for(int i=0;i<45;i++)original.append("Reading gives students a chance to understand other people. ");JSONObject record=new JSONObject().put("module","作文").put("title","原生设备 PDF 测试（示例分数，仅验证排版）").put("prompt","Write about the benefits of reading.").put("original",original.toString()).put("result",result);File pdf=ReportPdf.export(context,record);assertTrue(pdf.length()>3000);try(android.os.ParcelFileDescriptor descriptor=android.os.ParcelFileDescriptor.open(pdf,android.os.ParcelFileDescriptor.MODE_READ_ONLY);android.graphics.pdf.PdfRenderer renderer=new android.graphics.pdf.PdfRenderer(descriptor)){assertTrue(renderer.getPageCount()>=2);}android.content.ContentValues values=new android.content.ContentValues();values.put(android.provider.MediaStore.MediaColumns.DISPLAY_NAME,"AGEssay4-device-report-test.pdf");values.put(android.provider.MediaStore.MediaColumns.MIME_TYPE,"application/pdf");values.put(android.provider.MediaStore.MediaColumns.RELATIVE_PATH,"Download/AGEssay4QA");Uri destination=context.getContentResolver().insert(android.provider.MediaStore.Downloads.EXTERNAL_CONTENT_URI,values);try(InputStream in=new FileInputStream(pdf);OutputStream out=context.getContentResolver().openOutputStream(destination)){out.write(AppIO.bytes(in,20_000_000));}store.close();
 }
 @Test public void stopDoesNotSaveLateResultsAndPreservesDraft()throws Exception{
  try(ActivityScenario<MainActivity> scenario=ActivityScenario.launch(MainActivity.class)){AtomicInteger records=new AtomicInteger();scenario.onActivity(activity->{activity.navigate("作文批改");activity.answer.setText("Cancellation keeps this original.");activity.saveDraft();records.set(activity.store.records().length());activity.run("测试可中断任务",()->{Thread.sleep(5000);return true;},v->{activity.store.save("作文","SHOULD NOT SAVE","","",new JSONObject());});activity.cancelTask();assertFalse(activity.busy);});Thread.sleep(200);scenario.onActivity(activity->{assertEquals(records.get(),activity.store.records().length());assertEquals("Cancellation keeps this original.",activity.store.draft("作文_answer"));});}
 }
}
