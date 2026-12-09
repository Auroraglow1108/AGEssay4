package com.ageessay4.mobile;
import android.content.Context;
import androidx.test.platform.app.InstrumentationRegistry;
import androidx.test.ext.junit.runners.AndroidJUnit4;
import org.json.JSONObject;
import org.junit.Test;
import org.junit.runner.RunWith;
import static org.junit.Assert.*;
@RunWith(AndroidJUnit4.class)
public class LiveGradeCheck {
 @Test public void liveFreeGradeReturnsCompleteReport()throws Exception{
  Context context=InstrumentationRegistry.getInstrumentation().getTargetContext();Store store=new Store(context);
  try{
   Ai ai=new Ai(context,store,new JSONObject().put("mode","free"));
   JSONObject input=new JSONObject().put("module","作文").put("grading_strength","strong").put("ignore_spelling",false).put("prompt","Write an essay on the benefits of reading in 120 to 180 words.").put("text","Reading is an important habit for college students. It helps us learn about the world and understand people who have different experiences. When I read a novel about a young teacher, I began to think more carefully about the difficulties that teachers face every day. Reading also improves our ability to express ideas. We can learn useful words from books and see how writers organize their arguments. However, we should not simply copy every sentence we find. We need to connect what we read with our own lives. In my opinion, students should set aside twenty minutes each evening for reading. This small habit can gradually increase our knowledge and make our free time more meaningful. Therefore, I would like to encourage my classmates to read regularly.");
   JSONObject result;try{result=ai.grade(input,text->android.util.Log.i("AGEssayQA",text));}catch(Exception ex){android.util.Log.i("AGEssayQA","Public fixture last response: "+ai.lastFreeResponse);throw ex;}
   assertTrue(result.getInt("score")>=0&&result.getInt("score")<=15);assertFalse(result.getString("rewrite").isEmpty());assertFalse(result.getString("review").isEmpty());assertNotNull(result.getJSONArray("grammar"));
   android.util.Log.i("AGEssayQA","Complete live report validated; score="+result.getInt("score"));
  }finally{store.close();}
 }
}
