"""Auditable algorithms and real Agent jobs on the same frozen 10000 papers."""
import json
import os
from pathlib import Path
import subprocess
import sys
import threading
import time
import uuid
from typing import Literal

ROOT=Path(__file__).resolve().parents[1]
PORT=8802
WORKER_PYTHON=os.environ.get('PAPERTRAIL_WORKER_PYTHON') or (str(ROOT/'.cache/stage6-env/Scripts/python.exe') if os.name=='nt' else sys.executable)
WORKER_FLAGS=['-E','-s','-u'] if os.name=='nt' else ['-u']
BIND=os.environ.get('PAPERTRAIL_BIND','127.0.0.1')
AGENT_TOKEN=os.environ.get('PAPERTRAIL_AGENT_TOKEN')

class AuditModel:
    def __init__(self,model): self.base=model
    def __getattr__(self,key): return getattr(self.base,key)
    def recommend(self,user,at,method='content',k=3,alpha=.25):
        import numpy as np
        papers=self.base.recommend(user,at,method,k,alpha)
        cf,content=self.base.components(user)
        eligible=self.base.eligible(user,at)
        cold=user not in self.base.user2row or user in self.base.zero_profile_users
        scores=None
        if method=='cold_aware' and not cold:
            values=self.base.fused_scores(cf,content,eligible,alpha,True)
            scores={int(i):float(s) for i,s in zip(eligible,values)}
        history=self.base.history_matrix[self.base.user2row[user]].indices if not cold else []
        for paper in papers:
            i=self.base.position[paper['doc_id']]
            paper['algorithm_evidence']={'catalog':10000,'eligible_count':len(eligible),'history_size':len(history),
                'profile_kind':'frozen_training_history' if not cold else 'cold_user_popularity_fallback',
                'sar_score':float(cf[i]),'content_score':float(content[i]),
                'cf_branch_supported':bool(self.base._cf_supported[i]),
                'selected_score':float(self.base.popularity[i]) if cold else scores[i] if scores is not None else float(content[i]) if method=='content' else float(cf[i]) if method=='sar' else float(self.base.popularity[i]) if method=='popular' else None,
                'score_note':'RRF exposes component scores; no invented combined score' if method=='hybrid' else 'actual native score; score scales differ by method'}
            if len(history):
                similarities=(self.base.documents[history]@self.base.documents[i].T).toarray().ravel()
                j=int(np.argmax(similarities));doc=self.base.catalog[int(history[j])]
                paper['algorithm_evidence']['nearest_history_paper']={'doc_id':doc,'title':self.base.by_id[doc]['title'],'cosine':float(similarities[j])}
        return papers

def main():
    # Load the verified relocation, not a refit with newer packages or new data.
    import sys
    replica=ROOT/'.cache/stage17/replica'
    os.chdir(replica);sys.path.insert(0,str(replica))
    from gsearch.local_service import load_model
    from gsearch.unified_service import create_app
    from fastapi import HTTPException,Request,Query
    from fastapi.responses import FileResponse,JSONResponse,StreamingResponse
    from pydantic import BaseModel,ConfigDict,Field
    from threadpoolctl import threadpool_limits
    model=AuditModel(load_model());app=create_app(model,'algorithm-agent-lab63')

    from fastapi.responses import JSONResponse
    @app.middleware('http')
    async def agent_token_guard(request, call_next):
        if not AGENT_TOKEN:
            return await call_next(request)
        supplied = (request.query_params.get('token') or request.headers.get('x-papertrail-token')
                    or request.cookies.get('papertrail_lab'))
        if supplied != AGENT_TOKEN:
            return JSONResponse({'detail': 'token required'}, status_code=401)
        response = await call_next(request)
        if request.query_params.get('token'):
            response.set_cookie('papertrail_lab', AGENT_TOKEN, httponly=True, samesite='lax', max_age=86400)
        return response
    tasks=json.loads((ROOT/'data/stage19-unified/benchmark/evaluation-tasks.json').read_text())[:3]
    presets={t['id']:t for t in tasks}
    folder=ROOT/'data/stage77-lab';folder.mkdir(parents=True,exist_ok=True)
    jobs={};lock=threading.Lock();stream_counts={}
    from research71.custom_tasks import CustomTasks,PlanRequest,CustomRun,CustomRank
    custom=CustomTasks(model,tasks,ROOT/'data/stage77-custom/plans')
    from research76.handoff import register as register_handoff
    register_handoff(app,custom)
    @app.middleware('http')
    async def boundary(request:Request,call_next):
        if request.headers.get('host')!=f'127.0.0.1:{PORT}' or request.headers.get('sec-fetch-site')=='cross-site':
            return JSONResponse({'detail':'Use the local lab origin'},403)
        if request.method not in ('GET','HEAD') and request.headers.get('origin') not in (None,f'http://127.0.0.1:{PORT}'):
            return JSONResponse({'detail':'Same origin required'},403)
        response=await call_next(request);response.headers['Cache-Control']='no-store';response.headers['X-Content-Type-Options']='nosniff';return response
    @app.get('/')
    def home():return FileResponse(ROOT/'research77/lab.html')
    @app.get('/first-view77.css')
    def first_view_style():return FileResponse(ROOT/'research77/first-view.css',media_type='text/css')
    @app.get('/first-view77.js')
    def first_view_script():return FileResponse(ROOT/'research77/first-view.js',media_type='text/javascript')
    @app.get('/workspace76.js')
    def workspace_script():return FileResponse(ROOT/'research76/workspace.js',media_type='text/javascript')
    @app.get('/profiles76.js')
    def profile_script():return FileResponse(ROOT/'research76/profile-ui.js',media_type='text/javascript')
    @app.get('/handoff76.js')
    def handoff_script():return FileResponse(ROOT/'research77/handoff-ui.js',media_type='text/javascript')
    @app.get('/workspace76.css')
    def workspace_style():return FileResponse(ROOT/'research76/workspace.css',media_type='text/css')
    @app.get('/graphic-colors.css')
    def graphic_colors():return FileResponse(ROOT/'research75/graphic-colors.css',media_type='text/css')
    @app.get('/monochrome.css')
    def theme():return FileResponse(ROOT/'deploy/stage66/web/monochrome.css',media_type='text/css')
    @app.get('/live-events.js')
    def live_script():return FileResponse(ROOT/'research70/live-events.js',media_type='text/javascript')
    @app.get('/custom-ui.js')
    def custom_script():return FileResponse(ROOT/'research77/custom-ui.js',media_type='text/javascript')
    @app.get('/candidate-ui.js')
    def candidate_script():return FileResponse(ROOT/'research76/candidate-ui.js',media_type='text/javascript')
    @app.get('/lab.js')
    def js():return FileResponse(ROOT/'research76/lab.js',media_type='text/javascript')
    @app.get('/shared-design.css')
    def shared_design():return FileResponse(ROOT/'deploy/stage66/web/shared-design.css',media_type='text/css')
    @app.get('/mark.svg')
    def mark():return FileResponse(ROOT/'deploy/stage66/web/mark.svg',media_type='image/svg+xml')
    @app.get('/lab.css')
    def css():return FileResponse(ROOT/'research72/lab.css',media_type='text/css')
    @app.get('/visuals.js')
    def visuals_script():return FileResponse(ROOT/'research74/visuals.js',media_type='text/javascript')
    @app.get('/visuals.css')
    def visuals_style():return FileResponse(ROOT/'research74/visuals.css',media_type='text/css')
    @app.get('/visuals/vendor/{filename}')
    def visual_vendor(filename:str):
        if filename not in ('d3-path.min.js','d3-shape.min.js'):raise HTTPException(404,'Unknown visualization asset')
        return FileResponse(ROOT/'research74/vendor'/filename,media_type='text/javascript')
    @app.get('/lab/presets')
    def choices():return {'tasks':[{k:t[k] for k in ('id','intent','query','instruction')} for t in tasks],
        'scope':'frozen training users, not current browser favorites; reused controlled tasks, not independent evaluation',
        'catalog':len(model.catalog),'default_algorithm':'content'}
    class Job(BaseModel):
        model_config=ConfigDict(extra='forbid')
        task_id:str='evaluation-002'
        policy:Literal['fixed','llm_agent','constrained','guarded']='constrained'
        compare:bool=False
    def launch(spec,request_data,base_folder):
        with lock:
            if any(j['process'].poll() is None for j in jobs.values()):raise HTTPException(409,'A model job is already running')
            if len(jobs)>=16:raise HTTPException(429,'Restart lab after 16 jobs; prior files retained')
            ident=str(uuid.uuid4());base=base_folder/ident;base.mkdir(parents=True)
            (base/'input.json').write_text(json.dumps(spec),encoding='utf8')
            log=(base/'worker.log').open('w',encoding='utf8')
            process=subprocess.Popen([WORKER_PYTHON,*WORKER_FLAGS,'-m','research88.runner','--input',str(base/'input.json'),'--output',str(base/'result.json'),'--events',str(base/'events.jsonl')],cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
            def expire_job():
                if process.poll() is None:process.kill()
            timer=threading.Timer(900,expire_job);timer.daemon=True;timer.start()
            log.close();jobs[ident]={'process':process,'folder':base,'accepted_at':time.time(),'request':request_data,'context':spec.get('task_context')}
            return {'id':ident,'status':'running','attempt_budget':6,'llm_calls':8,'model':'Qwen2.5-1.5B-Instruct','timeout_seconds':900}
    @app.post('/lab/run')
    def run(body:Job):
        if body.task_id not in presets:raise HTTPException(422,'Unknown preset')
        spec={'tasks':[presets[body.task_id]],'policies':['fixed','guarded','constrained'] if body.compare else [body.policy]}
        return launch(spec,body.model_dump(),folder)
    @app.get('/lab/custom/options')
    def custom_options():return custom.choices()
    @app.post('/lab/custom/plan')
    def custom_plan(body:PlanRequest):
        with lock:return custom.prepare(body)
    @app.get('/lab/custom/plans/{ident}')
    def custom_plan_by_id(ident:str):return custom.get(ident)['plan']
    @app.post('/lab/custom/run')
    def custom_run(body:CustomRun):
        with lock:task,context=custom.resolve(body)
        request_data={'task_id':task['id'],'policy':body.policy,'compare':False,'task_kind':'custom','plan_id':body.plan_id}
        return launch({'tasks':[task],'policies':[body.policy],'task_context':context},request_data,ROOT/'data/stage77-custom/jobs')
    @app.get('/lab/activity')
    def activity():
        # Read-only recovery index. This route cannot start/retry/cancel a job.
        with lock:
            return {'jobs':[{'id':ident,'accepted_at':job['accepted_at'],**job['request'],
                'status':'running' if job['process'].poll() is None else 'exited'} for ident,job in jobs.items()]}
    @app.get('/lab/jobs/{ident}/events')
    async def events(ident:str,request:Request,after:int=Query(0,ge=0,le=10000)):
        from research70.event_stream import available,stream
        if ident not in jobs:raise HTTPException(404,'Unknown job')
        raw=request.headers.get('last-event-id')
        if raw is not None:
            if not raw.isdigit() or int(raw)>10000:raise HTTPException(400,'Invalid Last-Event-ID')
            after=max(after,int(raw))
        job=jobs[ident];path=job['folder']/'events.jsonl'
        rows,_=available(path)
        if after>(rows[-1]['id'] if rows else 0):raise HTTPException(409,'Cursor beyond existing event log')
        with lock:
            if sum(stream_counts.values())>=8 or stream_counts.get(ident,0)>=3:
                raise HTTPException(429,'Too many event readers')
            stream_counts[ident]=stream_counts.get(ident,0)+1
        async def body():
            try:
                async for chunk in stream(path,after,job['process'],lambda:status(ident)):
                    yield chunk
            finally:
                with lock:stream_counts[ident]-=1
        return StreamingResponse(body(),media_type='text/event-stream',headers={'X-Accel-Buffering':'no'})
    @app.get('/lab/jobs/{ident}')
    def status(ident:str):
        if ident not in jobs:raise HTTPException(404,'Unknown job')
        job=jobs[ident];code=job['process'].poll();path=job['folder']/'result.json'
        try:value=json.loads(path.read_text(encoding='utf8')) if path.exists() else None
        except json.JSONDecodeError:value=None
        return {'status':'running' if code is None else 'complete' if code==0 and value and value['complete'] else 'failed','exit_code':code,'result':value,'task_context':job.get('context'),'error':'Worker failed; retained local worker.log' if code not in (None,0) else None}

    # Stage90: follow-ups answer only from papers already read in a finished job.
    followups={}
    conversations={}
    appended_followups=set()
    class Pick(BaseModel):
        model_config=ConfigDict(extra='forbid')
        doc_id:str=Field(min_length=1,max_length=64)
        quote_index:int=Field(ge=0,le=10)
    class Followup(BaseModel):
        model_config=ConfigDict(extra='forbid')
        question:str=Field(min_length=1,max_length=500)
        picks:list[Pick]|None=None
    def read_papers(ident:str):
        job=jobs[ident];path=job['folder']/'result.json'
        if not path.exists():raise HTTPException(409,'任务尚未产生结果')
        value=json.loads(path.read_text(encoding='utf8'));rows=value.get('results') or []
        if not rows:raise HTTPException(409,'任务尚无结果')
        row=rows[0]
        if not row.get('completed_protocol'):raise HTTPException(409,'任务未完成提交，不能追问')
        papers={}
        for entry in (row.get('trace') or {}).get('trace') or []:
            result=entry.get('result') or {}
            if entry.get('tool')!='read_paper' or result.get('error') or not result.get('doc_id'):continue
            papers.setdefault(result['doc_id'],{'doc_id':result['doc_id'],'version_key':result.get('version_key'),
                'title':result.get('title'),'abstract':result.get('abstract'),
                'quotes':result.get('quotes') or [],'source_url':result.get('source_url')})
        if not papers:raise HTTPException(422,'本次没有读取任何论文，无法追问')
        return list(papers.values())
    @app.post('/lab/jobs/{ident}/followup')
    def followup(ident:str,body:Followup):
        if ident not in jobs:raise HTTPException(404,'Unknown job')
        papers=read_papers(ident)
        if body.picks:
            from research90.followup import validate_picks
            picks=[pick.model_dump() for pick in body.picks]
            if not validate_picks(papers,picks):
                raise HTTPException(422,'A selected sentence was not read in this task')
        with lock:
            if any(j['process'].poll() is None for j in followups.values()):raise HTTPException(409,'A follow-up is already running')
            if len(followups)>=16:raise HTTPException(429,'Restart lab after 16 follow-ups')
            fid=str(uuid.uuid4());base=jobs[ident]['folder']/('followup-'+fid);base.mkdir(parents=True)
            history=conversations.get(ident,[])[-3:]
            payload={'question':body.question,'papers':papers,'history':history}
            if body.picks:payload['picks']=[pick.model_dump() for pick in body.picks]
            (base/'input.json').write_text(json.dumps(payload,ensure_ascii=False),encoding='utf8')
            log=(base/'worker.log').open('w',encoding='utf8')
            process=subprocess.Popen([WORKER_PYTHON,*WORKER_FLAGS,'-m','research90.followup','--input',str(base/'input.json'),'--output',str(base/'result.json')],cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
            def expire_followup():
                if process.poll() is None:process.kill()
            timer=threading.Timer(300,expire_followup);timer.daemon=True;timer.start()
            log.close();followups[fid]={'process':process,'folder':base,'job':ident,'accepted_at':time.time(),'question':body.question}
            return {'id':fid,'status':'running','papers':len(papers),'mode':'answer-only' if body.picks else 'model-select','picks':len(body.picks or []),'history_turns':len(conversations.get(ident,[]))}
    @app.get('/lab/followups/{fid}')
    def followup_status(fid:str):
        if fid not in followups:raise HTTPException(404,'Unknown follow-up')
        item=followups[fid];code=item['process'].poll();path=item['folder']/'result.json'
        try:value=json.loads(path.read_text(encoding='utf8')) if path.exists() else None
        except json.JSONDecodeError:value=None
        if code==0 and value and value.get('complete') and fid not in appended_followups:
            with lock:
                if fid not in appended_followups:
                    appended_followups.add(fid)
                    conversations.setdefault(item['job'],[]).append({'question':item['question'],
                        'answer':(value.get('answer') or '')[:600],'citations':[c.get('doc_id') for c in value.get('citations') or []]})
        return {'id':fid,'status':'running' if code is None else 'complete' if code==0 and value and value.get('complete') else 'failed','history_turns':len(conversations.get(item['job'],[])),
                'result':value,'job':item['job'],'question':item['question'],
                'error':None if value else 'Follow-up worker did not finish'}
    class Algorithm(BaseModel):
        task_id:str='evaluation-002'
    def rank_for(task):
        with lock:
            methods={name:model.recommend(task['user_id'],task['at'],name,10,.25 if name!='hybrid' else .5) for name in ('popular','sar','content','hybrid','cold_aware')}
            # Display metadata only: keep native order, scores and evidence unchanged.
            for papers in methods.values():
                for paper in papers:
                    row=model.by_id[paper['doc_id']]
                    for key in ('title','published_at','available_at','version_key'):
                        paper[key]=row[key]
            return {'as_of':task['at'],'profile_kind':'custom_confirmed_profile' if task.get('task_kind')=='custom' else 'frozen_training_user','methods':methods,
                'scope':'same user, time, availability and seen mask; scores on incomparable scales; current diagnostic rankings, not quality evaluation'}
    @app.post('/lab/algorithms')
    def algorithms(body:Algorithm):
        if body.task_id not in presets:raise HTTPException(422,'Unknown preset')
        return rank_for(presets[body.task_id])
    @app.post('/lab/custom/algorithms')
    def custom_algorithms(body:CustomRank):
        item=custom.get(body.plan_id)
        return rank_for(custom.bound_task(item))
    @app.get('/lab/examples')
    def examples():
        # Read retained actual transport runs; never synthesize calls or timestamps.
        import hashlib
        items=[]
        for policy,label in [('constrained','LLM 搜索 · 已提交'),('llm_agent','LLM 推荐 · 未提交'),('fixed','固定组合流程 · 已提交')]:
            path=ROOT/f'data/stage64-http/{policy}-http-result.json'
            if not path.exists():continue
            raw=path.read_bytes();value=json.loads(raw)['result']
            results=[]
            for original in value['results']:
                row=dict(original);meta=dict(row.get('metadata') or {})
                # Preserve tool proposals/timing/errors; private model prompts stay on disk.
                meta['steps']=[{k:step[k] for k in ('step_number','timing','tool_calls','error','token_usage','is_final_answer') if k in step} for step in meta.get('steps',[]) if 'step_number' in step]
                meta.pop('unverified_model_final',None)
                row['metadata']=meta;results.append(row)
            items.append({'id':policy,'label':label,'source_sha256':hashlib.sha256(raw).hexdigest(),'result':{'complete':value['complete'],'results':results}})
        return {'source':'2026-11-14 retained HTTP acceptance; different tasks, not a policy quality comparison','items':items}
    @app.get('/lab/aggregates')
    def aggregates():return json.loads((ROOT/'research68/aggregates.json').read_text())
    @app.get('/lab/quality')
    def quality():
        return {'scope':'historical frozen descriptive dev; NOT this run or independent quality validation',
            'methods':{name:json.loads((ROOT/f'reports/stage15/{file}-dev.json').read_text())['summary'] for name,file in [('content','content'),('rrf','rrf'),('cold_aware','gated')]},
            'denominator':'49533 positive events; out-of-catalog positives remain misses; 3587-user macro mean'}
    from research76.candidate_routes import register
    register(app,model,custom,presets,jobs,lock,ROOT)
    import gsearch
    gsearch.__path__.append(str(ROOT/'gsearch'))
    from research75.site import register_evaluation
    register_evaluation(app,ROOT)
    import uvicorn
    with threadpool_limits(limits=1):uvicorn.run(app,host=BIND,port=PORT,access_log=False,ws='none')

if __name__=='__main__':main()
