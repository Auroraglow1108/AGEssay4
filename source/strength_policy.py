"""A bounded, evidence-based teaching leniency setting, not an official CET mode."""
RULES='''Always grade the submission first with the existing STRONG/strict holistic CET-4 standard and return that baseline in score. grading_strength=weak is a separate teaching leniency option: return weak_assessment {adjustment: integer 0,1,or 2; reason: specific Chinese explanation tied to this actual submission}. Do NOT increase score yourself. Do not automatically add points. Consider 1 point only for minor local language/organization imperfections where meaning and task completion remain clear; consider 2 only for multiple such borderline imperfections with strong task completion and understandable evidence, not major defects. Give 0 for blank/off-topic/unintelligible text, serious omissions or weak task completion, or a strong baseline already justified. Complexity and ornate vocabulary are not requirements for CET-4. Preserve all errors and honest feedback in both modes. If ignore_spelling is enabled, do not use the same spelling errors again as a reason for leniency (the client already reduces that penalty to 15%). The client caps the total at 15 and records the baseline and the actual 0..2 increase. This is a teaching option, not an official generous examination score.'''

def apply(result,payload):
 from core import band
 strict=result['score'];mode=payload.get('grading_strength','strong')
 if mode not in ['strong','weak']:raise ValueError('未知批改强度。')
 adjustment=0;reason='按现有强模式总体评分，不额外增加分数。'
 if mode=='weak':
  item=result.get('weak_assessment')
  if not isinstance(item,dict) or type(item.get('adjustment')) is not int or not 0<=item['adjustment']<=2 or not isinstance(item.get('reason'),str) or not item['reason'].strip():raise ValueError('AI 未返回有效的宽松依据，未保存分数。请重试或换用其他模型。')
  adjustment=min(item['adjustment'],15-strict);reason=item['reason']
  if strict==0:adjustment=0
 result.update(score=strict+adjustment,band=band(strict+adjustment),grading_strength=mode,strict_score=strict,weak_adjustment=adjustment)
 result['strength_note']=f'批改强度：{"弱" if mode=="weak" else "强"}。强模式基础分 {strict}/15，本次增加 {adjustment} 分，最终 {strict+adjustment}/15。'+reason+'（软件练习设置，非官方宽严评分档。）'
 result['score_reason']=str(result.get('score_reason',''))+'\n'+result['strength_note']
 return result
