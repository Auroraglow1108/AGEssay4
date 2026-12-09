package com.ageessay4.mobile;
import android.content.Context;
import androidx.test.platform.app.InstrumentationRegistry;
import androidx.test.ext.junit.runners.AndroidJUnit4;
import org.json.JSONObject;
import org.junit.Test;
import org.junit.runner.RunWith;
import static org.junit.Assert.*;
@RunWith(AndroidJUnit4.class)
public class NetworkChecks {
 @Test public void liveFreeServiceHasModel()throws Exception{
  Context context=InstrumentationRegistry.getInstrumentation().getTargetContext();Store store=new Store(context);
  try{Ai ai=new Ai(context,store,new JSONObject().put("mode","free"));String model=ai.model();assertTrue(model.contains("gemma-3"));android.util.Log.i("AGEssayQA","Anonymous free model: "+model);}finally{store.close();}
 }
}
