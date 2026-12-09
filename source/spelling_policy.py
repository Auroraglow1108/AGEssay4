"""Apply the user's reduced spelling impact consistently after all AI adapters."""
import math

def apply(result,payload):
 from core import band,spellcheck
 assessment=result.get('spelling_assessment')
 if not isinstance(assessment,dict):raise ValueError('AI 未返回拼写影响分项，无法确保 15% 规则。未保存分数，请重试或更换模型。')
 baseline=assessment.get('non_spelling_score');deduction=assessment.get('ordinary_spelling_deduction')
 for value in (baseline,deduction):
  if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value) or not 0<=value<=15:raise ValueError('AI 拼写分项无效，未保存分数。')
 if deduction>baseline:raise ValueError('AI 拼写扣分大于基础分，未保存分数。')
 score=max(0,min(15,int(math.floor(baseline-.15*deduction+.5))))
 result['score']=score;result['band']=band(score);result['ignore_spelling']=True;result['spelling_impact_factor']=.15
 if not result.get('spelling'):
  # Preserve local dictionary findings as tentative entries, not score penalties.
  result['spelling']=[{'original':e['word'],'correction':', '.join(e['suggestions'][:3]),'reason':'本地词典疑似拼写；姓名、专有名词请人工确认，不据此自动扣分。'} for e in spellcheck(payload['text'])]
 count=len(result.get('spelling',[]));result['spelling_policy_note']=f'拼写影响按普通规则的 15% 计算；报告保留全部问题。报告条目 {count} 条（条目数可能不等于错误次数）。10 处错误相当于 1.5 处等效错误，并非扣 1.5 分。不计拼写基础分 {baseline:g}，普通拼写扣分 {deduction:g}，本次扣分 {deduction*.15:g}，最终四舍五入为 {score}/15。'+str(assessment.get('reason',''))
 result['score_reason']=str(result.get('score_reason',''))+'\n'+result['spelling_policy_note']
 return result
