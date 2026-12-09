"""Short-lived workers: cancellation terminates only this application's task process."""
import multiprocessing as mp,queue,threading,traceback,time
from PySide6.QtCore import QObject,Signal,QRunnable

class Events(QObject):
 success=Signal(object);error=Signal(str);done=Signal();progress=Signal(str);cancelled=Signal()

def execute(kind,args,configuration,data_dir,messages):
 try:
  import core
  from pathlib import Path
  core.DATA=Path(data_dir);core.config=lambda:dict(configuration)
  progress=lambda text:messages.put(('progress',str(text)))
  if kind=='grade':result=core.grade(args,progress=progress)
  elif kind=='ocr_prompt':result=core.ocr_prompt(*args)
  elif kind=='ocr_detailed':result=core.ocr_detailed(*args)
  elif kind=='ocr':result=core.ocr(args)
  elif kind=='spellcheck':result=core.spellcheck(args)
  elif kind=='ai_review':
   import ai_ocr
   result=ai_ocr.review_line(*args)
  elif kind=='probe':time.sleep(float(args));result={'worker_pid':__import__('os').getpid()}
  else:raise ValueError('未知任务类型')
  messages.put(('success',result))
 except Exception as exc:messages.put(('error',str(exc)))

class ProcessJob(QRunnable):
 def __init__(self,fn,spec,with_progress=False):
  super().__init__();self.fn=fn;self.spec=spec;self.events=Events();self.stopped=threading.Event();self.process=None
 @property
 def is_cancelled(self):return self.stopped.is_set()
 def cancel(self):self.stopped.set()
 def run(self):
  import core
  context=mp.get_context('spawn');messages=context.Queue();process=None
  try:
   if self.is_cancelled:return
   process=context.Process(target=execute,args=(*self.spec,core.config(),str(core.DATA),messages),daemon=True);self.process=process;process.start()
   while not self.is_cancelled:
    try:kind,value=messages.get(timeout=.1)
    except queue.Empty:
     if not process.is_alive():raise ValueError('任务进程意外退出；原文已保留，可重试。')
     continue
    if self.is_cancelled:break
    if kind=='progress':self.events.progress.emit(value)
    elif kind=='success':self.events.success.emit(value);break
    elif kind=='error':self.events.error.emit(value);break
  except Exception as exc:
   if not self.is_cancelled:self.events.error.emit(str(exc))
  finally:
   if process is not None and process.pid is not None:
    if self.is_cancelled and process.is_alive():process.terminate()
    process.join(2)
    if process.is_alive():process.terminate();process.join(2)
    process.close()
   messages.close();messages.cancel_join_thread()
   if self.is_cancelled:self.events.cancelled.emit()
   self.events.done.emit()
