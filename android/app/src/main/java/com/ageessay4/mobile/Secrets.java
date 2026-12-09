package com.ageessay4.mobile;
import android.content.Context;
import android.security.keystore.*;
import android.util.Base64;
import java.security.KeyStore;
import javax.crypto.*;
import javax.crypto.spec.GCMParameterSpec;

public final class Secrets {
 static final String ALIAS="AGEssay4MobileKey";
 static javax.crypto.SecretKey key()throws Exception{KeyStore k=KeyStore.getInstance("AndroidKeyStore");k.load(null);if(!k.containsAlias(ALIAS)){KeyGenerator g=KeyGenerator.getInstance("AES","AndroidKeyStore");g.init(new KeyGenParameterSpec.Builder(ALIAS,KeyProperties.PURPOSE_ENCRYPT|KeyProperties.PURPOSE_DECRYPT).setBlockModes(KeyProperties.BLOCK_MODE_GCM).setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE).build());g.generateKey();}return (javax.crypto.SecretKey)k.getKey(ALIAS,null);}
 public static void save(Context c,long owner,String host,String text)throws Exception{Cipher cipher=Cipher.getInstance("AES/GCM/NoPadding");cipher.init(Cipher.ENCRYPT_MODE,key());String raw=Base64.encodeToString(cipher.getIV(),2)+":"+Base64.encodeToString(cipher.doFinal(text.getBytes(java.nio.charset.StandardCharsets.UTF_8)),2);c.getSharedPreferences("secrets",0).edit().putString(owner+"_"+host,raw).apply();}
 public static String load(Context c,long owner,String host)throws Exception{String raw=c.getSharedPreferences("secrets",0).getString(owner+"_"+host,"");if(raw.isEmpty())return "";String[] parts=raw.split(":");Cipher cipher=Cipher.getInstance("AES/GCM/NoPadding");cipher.init(Cipher.DECRYPT_MODE,key(),new GCMParameterSpec(128,Base64.decode(parts[0],2)));return new String(cipher.doFinal(Base64.decode(parts[1],2)),java.nio.charset.StandardCharsets.UTF_8);}
}
