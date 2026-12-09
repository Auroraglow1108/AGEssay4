package com.ageessay4.mobile;
import android.content.*;
import android.graphics.*;
import android.net.Uri;
import android.provider.MediaStore;
import android.widget.*;
import org.json.*;
import org.junit.*;
import org.junit.runner.RunWith;
import org.robolectric.*;
import org.robolectric.annotation.Config;
import androidx.core.content.FileProvider;
import java.io.*;
import org.robolectric.shadows.ShadowContentResolver;
import static org.junit.Assert.*;

@RunWith(RobolectricTestRunner.class)
@Config(sdk=35)
public class MobileTests {
 Context context;Store store;
 @Before public void setup(){context=RuntimeEnvironment.getApplication();store=new Store(context);store.prefs.edit().clear().commit();store.getWritableDatabase().delete("records",null,null);store.getWritableDatabase().delete("users",null,null);}
 @After public void cleanup(){store.close();}
 JSONObject result()throws Exception{JSONObject r=new JSONObject().put("score",8).put("review","针对性中文点评").put("rewrite","A complete English revision.").put("score_reason","信息完整，局部错误不影响理解。");for(String f:new String[]{"spelling","grammar","content","expression","suggestions","omissions","mistranslations","additions"})r.put(f,new JSONArray());return r;}
 @Test public void boundedWeakAndSpellingFifteenPercent()throws Exception{JSONObject r=result();for(int i=0;i<10;i++)r.getJSONArray("spelling").put("recieve");r.put("spelling_assessment",new JSONObject().put("non_spelling_score",12).put("ordinary_spelling_deduction",4));r.put("weak_assessment",new JSONObject().put("adjustment",1).put("reason","时态小问题不影响阅读经历的表达。"));Policy.apply(r,new JSONObject().put("ignore_spelling",true).put("grading_strength","weak"));assertEquals(11,r.getInt("strict_score"));assertEquals(12,r.getInt("score"));assertEquals(10,r.getJSONArray("spelling").length());}
 @Test public void weakNeverExceedsFifteenAndDoesNotBoostZero()throws Exception{for(int score:new int[]{0,14}){JSONObject r=result().put("score",score).put("weak_assessment",new JSONObject().put("adjustment",2).put("reason","边界表现依据。"));Policy.apply(r,new JSONObject().put("grading_strength","weak"));assertEquals(score==0?0:15,r.getInt("score"));}}
 @Test public void incompleteAndUnsafeApiAreRejected()throws Exception{try{Policy.apply(result().put("grammar",JSONObject.NULL),new JSONObject());fail();}catch(Exception expected){}for(String uri:new String[]{"http://example.com","https://user:password@example.com","https://example.com?key=secret"})try{Policy.endpoint(uri);fail();}catch(Exception expected){}assertEquals("https://api.deepseek.com/chat/completions",Policy.endpoint("https://api.deepseek.com"));}
 @Test public void loginPersistsAndAccountsHaveSeparateHistory()throws Exception{long first=store.register("alice","Alice","password-123");store.save("作文","title","prompt","original",result());Store reopened=new Store(context);assertEquals(first,reopened.owner());assertEquals(1,reopened.records().length());long second=reopened.register("bobby","Bob","another-123");assertNotEquals(first,second);assertEquals(0,reopened.records().length());reopened.login("alice","password-123");assertEquals(1,reopened.records().length());try{reopened.login("alice","wrong");fail();}catch(Exception expected){}reopened.close();}
 public static class PhotoProvider extends android.content.ContentProvider {
  static File image;public boolean onCreate(){return true;}
  public android.os.ParcelFileDescriptor openFile(Uri uri,String mode)throws java.io.FileNotFoundException{return android.os.ParcelFileDescriptor.open(image,android.os.ParcelFileDescriptor.MODE_READ_ONLY);}
  public android.database.Cursor query(Uri uri,String[] p,String s,String[] a,String o){return null;}public String getType(Uri uri){return "image/png";}public Uri insert(Uri uri,ContentValues v){return null;}public int delete(Uri uri,String s,String[] a){return 0;}public int update(Uri uri,ContentValues v,String s,String[] a){return 0;}
 }
 @Test public void contentUriImageWorksWithoutFilesystemPath()throws Exception{File directory=new File(context.getCacheDir(),"shared");directory.mkdirs();File image=new File(directory,"photo uri test.png");Bitmap b=Bitmap.createBitmap(80,40,Bitmap.Config.ARGB_8888);b.eraseColor(Color.BLACK);try(OutputStream out=new FileOutputStream(image)){b.compress(Bitmap.CompressFormat.PNG,100,out);}PhotoProvider.image=image;PhotoProvider provider=new PhotoProvider();android.content.pm.ProviderInfo info=new android.content.pm.ProviderInfo();info.authority="test.photos";provider.attachInfo(context,info);ShadowContentResolver.registerProviderInternal("test.photos",provider);Uri uri=Uri.parse("content://test.photos/document/opaque-photo-id");Bitmap decoded=AppIO.image(context,uri);assertEquals(80,decoded.getWidth());assertEquals(40,decoded.getHeight());assertEquals(Color.BLACK,decoded.getPixel(4,4));}
 @Test public void cameraGivesFullSizeOutputAndBothUriGrants()throws Exception{Uri uri=Uri.parse("content://com.ageessay4.mobile.files/shared/complete-photo.jpg");Intent i=AppIO.camera(context,uri);assertEquals(MediaStore.ACTION_IMAGE_CAPTURE,i.getAction());assertEquals(uri,i.getParcelableExtra(MediaStore.EXTRA_OUTPUT));assertTrue((i.getFlags()&Intent.FLAG_GRANT_WRITE_URI_PERMISSION)!=0);assertTrue((i.getFlags()&Intent.FLAG_GRANT_READ_URI_PERMISSION)!=0);assertEquals(uri,i.getClipData().getItemAt(0).getUri());}
 @Test public void galleryUsesSystemDocumentsAndNoBroadStoragePermission(){Intent i=AppIO.picker("image/*");assertEquals(Intent.ACTION_OPEN_DOCUMENT,i.getAction());assertTrue(i.hasCategory(Intent.CATEGORY_OPENABLE));assertEquals("image/*",i.getType());assertTrue((i.getFlags()&Intent.FLAG_GRANT_READ_URI_PERMISSION)!=0);}
 @Test public void nativePageSurvivesSmallPhoneAndTabletRotation()throws Exception{MainActivity activity=Robolectric.buildActivity(MainActivity.class).setup().get();activity.navigate("作文批改");activity.answer.setText("Students recieve useful advice.");activity.saveDraft();android.content.res.Configuration config=new android.content.res.Configuration(activity.getResources().getConfiguration());config.screenWidthDp=1280;config.screenHeightDp=800;activity.onConfigurationChanged(config);assertEquals("Students recieve useful advice.",activity.answer.getText().toString());assertNotNull(activity.ignore);assertNotNull(activity.weak);activity.finish();}
 @Test public void knowledgeContainsTwentySetsAndHasNoPrivateData()throws Exception{assertEquals(40,store.questions().length());JSONObject knowledge=new JSONObject(store.asset("knowledge/scoring.json"));assertEquals(17,knowledge.getJSONArray("samples").length());assertEquals(5,knowledge.getJSONArray("case_notes").length());assertFalse(store.asset("questions.json").contains("api_key"));}
 @Test public void wordCountAndEvidenceFilterAreStable()throws Exception{assertEquals(5,Policy.words("Students don't need complex sentences."));JSONObject r=result();r.getJSONArray("grammar").put(new JSONObject().put("original","invented quote").put("correction","changed"));Policy.apply(r,new JSONObject().put("text","Actual student's text."));assertEquals(0,r.getJSONArray("grammar").length());}
}
