#!/usr/bin/env python3
"""Approved primary Lagrange run: operator control only, no bundle edits."""
import ast,datetime,hashlib,json,os,pathlib,re,resource,signal,subprocess,sys,time
R=pathlib.Path('/home/daybreak/LAGRANGE_PRIMARY_20261208_73875f0')
B=R/'bundle'; O=R/'output'
APPROVAL='73875f005b8692936571c454658dee456b4ae332'
PIN='803a235412cf129f972c2913f4c5abed9ec149a6'
def stamp():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def save(path,obj):
 with path.open('x') as f:json.dump(obj,f,sort_keys=True,indent=2);f.write('\n')
def emit(**row):
 row={'utc':stamp(),**row}
 with (R/'OPERATOR_EVENTS.jsonl').open('a') as f:f.write(json.dumps(row,sort_keys=True)+'\n')
 print(json.dumps(row,sort_keys=True),flush=True)
if O.exists() or (B/'build').exists():raise SystemExit('STOP: fresh output/build required')
save(R/'RUN_STARTED.json',{'utc':stamp(),'pid':os.getpid(),'approval':APPROVAL,'bundle_commit':PIN,'single_execution_latch':True})
records=[]; states={}; status='PARTIAL'; reason=None; current=None
begin=time.monotonic()
class Stop(Exception):pass
def rss(pid):
 try:
  for line in pathlib.Path('/proc',str(pid),'status').read_text().splitlines():
   if line.startswith('VmRSS:'):return int(line.split()[1])*1024
 except (FileNotFoundError,ProcessLookupError):pass
 return 0
def step(name,args,logname,cwd=B,limit_main=False):
 global current
 row={'stage':name,'argv':args,'cwd':str(cwd),'started_utc':stamp(),'log':logname,'max_observed_rss_bytes':0}
 records.append(row); t=time.monotonic(); cpu=resource.getrusage(resource.RUSAGE_CHILDREN)
 emit(stage=name,event='START',argv=args)
 with (R/logname).open('xb') as log:
  current=subprocess.Popen(args,cwd=cwd,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
  row['pid']=current.pid
  emit(stage=name,event='PID',pid=current.pid)
  sent=False; last_heartbeat=t
  while current.poll() is None:
   elapsed=time.monotonic()-t
   if limit_main:
    memory=rss(current.pid); row['max_observed_rss_bytes']=max(memory,row['max_observed_rss_bytes'])
    if not sent and (elapsed>=10800 or memory>8000000000):
     trigger='wall_10800_seconds' if elapsed>=10800 else 'rss_8000000000_bytes'
     row['sigint_once']={'utc':stamp(),'reason':trigger,'elapsed_seconds':elapsed,'rss_bytes':memory}
     current.send_signal(signal.SIGINT);sent=True
     emit(stage=name,event='SIGINT_ONCE',**row['sigint_once'])
    if time.monotonic()-last_heartbeat>=30:
     emit(stage=name,event='HEARTBEAT',elapsed_seconds=elapsed,rss_bytes=memory,sigint_sent=sent)
     last_heartbeat=time.monotonic()
   time.sleep(0.5)
  row['returncode']=current.wait(); current=None
 after=resource.getrusage(resource.RUSAGE_CHILDREN)
 row.update(finished_utc=stamp(),wall_seconds=time.monotonic()-t,
            child_cpu_seconds=after.ru_utime+after.ru_stime-cpu.ru_utime-cpu.ru_stime)
 emit(stage=name,event='FINISH',returncode=row['returncode'],wall_seconds=row['wall_seconds'])
 if row['returncode']!=0:raise Stop(name+' exited '+str(row['returncode']))
 return row
def metrics(text):
 pattern=re.compile(r'^\s*(HIGH|LOW) (naive|ge): status (\w+), tests (\d+), tube segments (\d+), leaves (\d+), excluded (\d+), open boxes (\d+), open tube intervals (\d+), max depth (\{[^\n]+?\}), cpu ',re.M)
 rows={}
 for m in pattern.finditer(text):
  key=m[1]+' '+m[2]
  if key in rows:raise Stop('duplicate smoke metrics '+key)
  rows[key]={'status':m[3],'tests':int(m[4]),'tube_segments':int(m[5]),'leaves':int(m[6]),'excluded':int(m[7]),'open_boxes':int(m[8]),'open_tube_intervals':int(m[9]),'max_depth':ast.literal_eval(m[10])}
 return rows
try:
 step('BUILD',['bash','build.sh'],'BUILD_RUN.log')
 build=json.loads((B/'build/BUILD.json').read_text())
 if build.get('lk_env')!=15:raise Stop('lk_env is not 15')
 step('SMOKE',['python3','-B','smoke_checks.py'],'SMOKE_RUN.log')
 expected=(B/'SMOKE_CHECKS.txt').read_text();actual=(R/'SMOKE_RUN.log').read_text()
 ex=metrics(expected);ac=metrics(actual)
 keys={'HIGH naive','HIGH ge','LOW naive','LOW ge'}
 ok=bool('smoke checks: all ok' in actual and set(ex)==keys and set(ac)==keys and ex==ac)
 digest_pattern=re.compile(r'(HIGH|LOW) digest of ledgers and tubes: ([0-9a-f]{64})')
 ed=dict(digest_pattern.findall(expected));ad=dict(digest_pattern.findall(actual))
 save(R/'SMOKE_COMPARISON.json',{'status':'MATCH' if ok else 'MISMATCH','all_ok_line':'smoke checks: all ok' in actual,
      'expected_counts':ex,'observed_counts':ac,'expected_digests':ed,'observed_digests':ad,
      'digest_matches':{k:ed.get(k)==ad.get(k) for k in ('HIGH','LOW')},
      'digest_is_gate':False,'cpu_seconds_excluded':True,'approval':APPROVAL})
 emit(stage='SMOKE_GATE',event='MATCH' if ok else 'MISMATCH',digest_matches={k:ed.get(k)==ad.get(k) for k in ('HIGH','LOW')})
 if not ok:raise Stop('approved smoke counts or all-ok gate failed')
 main=step('MAIN',['python3','-B','run_case.py','--inputs','PLAN_INPUTS.json','--bundle-commit',PIN,
                  '--judge-execution',APPROVAL,str(O)],'RUN_STDOUT.log',limit_main=True)
 result=json.loads((O/'RESULT.json').read_text())
 states={k:{field:v.get(field) for field in ('status','slabs_done','slabs_planned')} for k,v in result['versions'].items()}
 emit(stage='MAIN_RESULT',versions=states)
 if 'sigint_once' in main or any(v['status'] in ('PARTIAL','INCONSISTENT') for v in states.values()):
  raise Stop('primary run stopped or returned partial/inconsistent state')
 step('RESULT_HASH',['sha256sum','-c','RESULT_SHA256SUMS.txt'],'RESULT_HASH_CHECK.log',cwd=O)
 step('VERIFY',['python3','-I','-B','verify_certificate.py',str(O)],'VERIFY_RUN.log')
 agreement=json.loads((O/'INDEPENDENT_CHECK.json').read_text()).get('agreement')
 if agreement is not True:raise Stop('independent agreement is not True')
 status='COMPLETED_PENDING_CHAT'
except BaseException as e:
 reason=type(e).__name__+': '+str(e)
 if current is not None:
  row=records[-1]
  if current.poll() is None:
   if 'sigint_once' not in row:
    row['sigint_once']={'utc':stamp(),'reason':'operator_exception','rss_bytes':rss(current.pid)}
    current.send_signal(signal.SIGINT)
   while current.poll() is None:time.sleep(0.5)
  row['returncode']=current.wait();row['finished_utc']=stamp();row['exception_cleanup_waited']=True
  current=None
 emit(stage='STOP',status='PARTIAL',reason=reason)
finally:
 # The approved runner performs its own SIGINT finalization. No second signal, TERM, or KILL is sent here.
 result={'schema':'lagrange_primary_pc_execution_v1','status':status,'reason':reason,'started_utc':json.loads((R/'RUN_STARTED.json').read_text())['utc'],
         'finished_utc':stamp(),'wall_seconds':time.monotonic()-begin,'steps':records,'variant_states':states,
         'judge_execution':APPROVAL,'bundle_commit':PIN,'scientific_judgment':'PENDING_CHAT','evidence_grade':'DIAGNOSTIC_ONLY',
         'main_launches':sum(x['stage']=='MAIN' for x in records),'smoke_launches':sum(x['stage']=='SMOKE' for x in records),
         'verify_launches':sum(x['stage']=='VERIFY' for x in records),'main_limits':{'wall_seconds':10800,'rss_bytes':8000000000,'stop_signal':'SIGINT_ONCE'},
         'current_child_pid':None if current is None else current.pid,'reexecution':False}
 save(R/'OPERATOR_RESULT.json',result)
 emit(stage='OPERATOR_FINISHED',status=status,reason=reason,variant_states=states)
sys.exit(0 if status=='COMPLETED_PENDING_CHAT' else 2)
