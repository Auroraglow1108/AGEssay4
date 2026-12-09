package com.ageessay4.mobile;
import android.content.*;
import android.graphics.*;
import android.graphics.pdf.PdfRenderer;
import android.net.Uri;
import android.os.*;
import android.provider.MediaStore;
import androidx.exifinterface.media.ExifInterface;
import androidx.core.content.FileProvider;
import java.io.*;
import java.util.zip.*;

public final class AppIO {
 public static byte[] bytes(InputStream input,int limit)throws IOException{ByteArrayOutputStream out=new ByteArrayOutputStream();byte[] buffer=new byte[16384];int n;while((n=input.read(buffer))!=-1){if(out.size()+n>limit)throw new IOException("文件过大，请选择较小的文件。");out.write(buffer,0,n);}return out.toByteArray();}
 public static Intent picker(String type){return new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType(type).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION|Intent.FLAG_GRANT_PERSISTABLE_URI_PERMISSION);}
 public static Intent camera(Context c,Uri output){Intent i=new Intent(MediaStore.ACTION_IMAGE_CAPTURE);i.putExtra(MediaStore.EXTRA_OUTPUT,output);i.setClipData(ClipData.newRawUri("AGEssay4 camera output",output));i.addFlags(Intent.FLAG_GRANT_WRITE_URI_PERMISSION|Intent.FLAG_GRANT_READ_URI_PERMISSION);return i;}
 public static Uri cameraUri(Context c)throws IOException{File folder=new File(c.getCacheDir(),"shared");folder.mkdirs();File photo=File.createTempFile("camera-",".jpg",folder);return FileProvider.getUriForFile(c,c.getPackageName()+".files",photo);}
 public static Bitmap image(Context c,Uri uri)throws Exception{
  BitmapFactory.Options bounds=new BitmapFactory.Options();bounds.inJustDecodeBounds=true;try(InputStream input=c.getContentResolver().openInputStream(uri)){if(input==null)throw new IOException("无法读取照片，请重新选择。");BitmapFactory.decodeStream(input,null,bounds);}
  if(bounds.outWidth<=0||bounds.outHeight<=0){if(Build.VERSION.SDK_INT>=28)return ImageDecoder.decodeBitmap(ImageDecoder.createSource(c.getContentResolver(),uri),(decoder,info,source)->{int longest=Math.max(info.getSize().getWidth(),info.getSize().getHeight());decoder.setAllocator(ImageDecoder.ALLOCATOR_SOFTWARE);if(longest>2200)decoder.setTargetSampleSize((int)Math.ceil(longest/2200.0));});throw new IOException("不支持此照片格式，请选择 JPG 或 PNG。");}
  BitmapFactory.Options options=new BitmapFactory.Options();options.inSampleSize=1;while(Math.max(bounds.outWidth,bounds.outHeight)/options.inSampleSize>2400)options.inSampleSize*=2;options.inPreferredConfig=Bitmap.Config.ARGB_8888;
  Bitmap bitmap;try(InputStream input=c.getContentResolver().openInputStream(uri)){bitmap=BitmapFactory.decodeStream(input,null,options);}if(bitmap==null)throw new IOException("照片为空或尚未下载到手机。");
  int orientation=ExifInterface.ORIENTATION_NORMAL;try(InputStream input=c.getContentResolver().openInputStream(uri)){orientation=new ExifInterface(input).getAttributeInt(ExifInterface.TAG_ORIENTATION,ExifInterface.ORIENTATION_NORMAL);}catch(IOException ignored){}
  Matrix transform=new Matrix();switch(orientation){case 2:transform.setScale(-1,1);break;case 3:transform.setRotate(180);break;case 4:transform.setScale(1,-1);break;case 5:transform.setRotate(90);transform.postScale(-1,1);break;case 6:transform.setRotate(90);break;case 7:transform.setRotate(270);transform.postScale(-1,1);break;case 8:transform.setRotate(270);break;}
  if(!transform.isIdentity()){Bitmap fixed=Bitmap.createBitmap(bitmap,0,0,bitmap.getWidth(),bitmap.getHeight(),transform,true);if(fixed!=bitmap)bitmap.recycle();bitmap=fixed;}return bitmap;
 }
 public static Bitmap pdf(Context c,Uri uri,int page)throws Exception{File copy=new File(c.getCacheDir(),"selected.pdf");try(InputStream in=c.getContentResolver().openInputStream(uri);OutputStream out=new FileOutputStream(copy)){out.write(bytes(in,30_000_000));}try(ParcelFileDescriptor descriptor=ParcelFileDescriptor.open(copy,ParcelFileDescriptor.MODE_READ_ONLY);PdfRenderer renderer=new PdfRenderer(descriptor);PdfRenderer.Page p=renderer.openPage(Math.min(Math.max(page,0),renderer.getPageCount()-1))){float scale=Math.min(2.5f,2200f/Math.max(p.getWidth(),p.getHeight()));Bitmap bitmap=Bitmap.createBitmap((int)(p.getWidth()*scale),(int)(p.getHeight()*scale),Bitmap.Config.ARGB_8888);bitmap.eraseColor(Color.WHITE);p.render(bitmap,null,null,PdfRenderer.Page.RENDER_MODE_FOR_DISPLAY);return bitmap;}}
 public static String document(byte[] data,boolean docx)throws Exception{if(!docx)return decodeText(data);try(ZipInputStream z=new ZipInputStream(new ByteArrayInputStream(data))){ZipEntry entry;while((entry=z.getNextEntry())!=null){if(!entry.getName().equals("word/document.xml"))continue;org.xmlpull.v1.XmlPullParser p=android.util.Xml.newPullParser();p.setInput(new ByteArrayInputStream(bytes(z,3_000_000)),"UTF-8");StringBuilder b=new StringBuilder();for(int event=p.getEventType();event!=org.xmlpull.v1.XmlPullParser.END_DOCUMENT;event=p.next()){if(event==org.xmlpull.v1.XmlPullParser.START_TAG&&p.getName().equals("t"))b.append(p.nextText());else if(event==org.xmlpull.v1.XmlPullParser.END_TAG&&p.getName().equals("p"))b.append('\n');}return b.toString();}}throw new IOException("DOCX 内未找到正文。");}
 public static String decodeText(byte[] data)throws IOException{
  if(data.length>=2&&((data[0]&255)==255&&(data[1]&255)==254||(data[0]&255)==254&&(data[1]&255)==255))return new String(data,java.nio.charset.StandardCharsets.UTF_16).replace("\uFEFF","");
  for(String charset:new String[]{"UTF-8","GB18030"})try{String text=java.nio.charset.Charset.forName(charset).newDecoder().onMalformedInput(java.nio.charset.CodingErrorAction.REPORT).onUnmappableCharacter(java.nio.charset.CodingErrorAction.REPORT).decode(java.nio.ByteBuffer.wrap(data)).toString().replace("\uFEFF","");if(text.indexOf('\0')>=0)throw new IOException("不是可识别的文本文件，请使用 TXT、DOCX 或 PDF。");return text;}catch(java.nio.charset.CharacterCodingException ignored){}
  throw new IOException("无法识别文本编码，请另存为 UTF-8 TXT 后重试。");
 }
 public static Uri share(Context c,File file){return FileProvider.getUriForFile(c,c.getPackageName()+".files",file);}
}
