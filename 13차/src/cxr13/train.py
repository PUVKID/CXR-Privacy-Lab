"""Two independent patient Re-ID tasks, original hyperparameters, epoch/step resume."""
from __future__ import annotations
from datetime import datetime,timezone
from contextlib import nullcontext
from copy import deepcopy
import json
import gc, math, os, random, time, uuid
from pathlib import Path
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
from torch.utils.data import DataLoader,Subset
from .core import (BATCH, SCHEMA, SEED, RETRIEVAL_PHASE1_EPOCHS,RETRIEVAL_PHASE2_EPOCHS,VERIFICATION_EPOCHS,
    atomic_bytes,atomic_json,read_json,sha,require_running,should_stop,Log)
from .datasets import PairDataset, RetrievalDataset, rnp, retrieval_mining_order
from .model import VerificationNet,RetrievalNet


def seed_everything(seed=3,phase='retrieval_phase1'):
 random.seed(seed);np.random.seed(seed);torch.manual_seed(seed);torch.cuda.manual_seed_all(seed)
 torch.backends.cudnn.benchmark=phase=='verification'
 torch.backends.cudnn.deterministic=phase!='verification'
 torch.backends.cuda.matmul.allow_tf32=False
 torch.backends.cudnn.allow_tf32=False


def capture_rng_state(include_cuda=False):
 """NumPy 상태를 일반 Tensor로 저장하여 weights_only 로드를 유지합니다."""
 n=np.random.get_state()
 return {'python':random.getstate(),'numpy':{'algorithm':n[0],
  'keys':torch.tensor(n[1].astype(np.int64)),'position':int(n[2]),
  'has_gauss':int(n[3]),'cached_gaussian':float(n[4])},
  'torch':torch.get_rng_state(),'cuda':torch.cuda.get_rng_state_all() if include_cuda else []}


def restore_rng_state(state,include_cuda=False):
 n=state['numpy'];keys=n['keys']
 if (n['algorithm']!='MT19937' or type(keys) is not torch.Tensor or keys.dtype!=torch.int64
     or tuple(keys.shape)!=(624,) or not bool(((keys>=0)&(keys<2**32)).all())):
  raise ValueError('잘못된 NumPy 난수 상태')
 if state['cuda'] and not include_cuda:raise ValueError('CUDA 난수 상태를 CPU로 대체하지 않습니다.')
 random.setstate(state['python'])
 np.random.set_state((n['algorithm'],keys.cpu().numpy().astype(np.uint32),n['position'],n['has_gauss'],n['cached_gaussian']))
 torch.set_rng_state(state['torch'].cpu())
 if include_cuda:
  if not state['cuda']:raise ValueError('CUDA 재개 난수 상태 누락')
  torch.cuda.set_rng_state_all(state['cuda'])


def memory_state(memory):
 if memory is None:return None
 return {'module':memory.state_dict(),'embedding_memory':memory.embedding_memory.detach().cpu().clone(),
  'label_memory':memory.label_memory.detach().cpu().clone(),'queue_idx':int(memory.queue_idx),
  'has_been_filled':bool(memory.has_been_filled),'memory_size':int(memory.memory_size),
  'embedding_size':int(memory.embedding_size)}


def restore_memory(memory,state,device):
 if memory is None or not isinstance(state,dict):raise ValueError('검색 메모리 상태 누락')
 emb,labels=state['embedding_memory'],state['label_memory']
 if (state.get('memory_size')!=memory.memory_size or state.get('embedding_size')!=memory.embedding_size
     or type(state.get('queue_idx')) is not int or not 0<=state['queue_idx']<memory.memory_size
     or type(state.get('has_been_filled')) is not bool
     or type(emb) is not torch.Tensor or tuple(emb.shape)!=(memory.memory_size,memory.embedding_size)
     or not emb.is_floating_point() or not torch.isfinite(emb).all()
     or type(labels) is not torch.Tensor or labels.dtype!=torch.long or tuple(labels.shape)!=(memory.memory_size,)):
  raise ValueError('CBM 큐·라벨·커서 상태 불일치')
 memory.load_state_dict(state['module'],strict=True)
 memory.embedding_memory=emb.to(device).clone();memory.label_memory=labels.to(device).clone()
 memory.queue_idx=state['queue_idx'];memory.has_been_filled=state['has_been_filled']


def validate_phase_record(record,cid,phase,fingerprint):
 if (not isinstance(record,dict) or record.get('schema')!=SCHEMA or record.get('condition')!=cid or record.get('phase')!=phase
     or record.get('fingerprint')!=fingerprint or record.get('completed') is not True):
  raise ValueError('다른 조건·단계·프로토콜 또는 미완료 단계 기록')


def phase_binding(root,stage,condition,weights,phase,fingerprint):
 if phase not in ('verification','retrieval_phase1','retrieval_phase2'):raise ValueError('잘못된 학습 단계')
 cid=condition['id']
 result={'condition':cid,'condition_definition':deepcopy(condition),'phase':phase,'fingerprint':fingerprint,
  'stage_ready_sha256':sha(stage/'READY.json'),'imagenet_sha256':sha(weights),'previous_phase_sha256':None}
 if phase=='retrieval_phase2':
  folder=root/'work/runs'/cid/'retrieval_phase1';rec=read_json(folder/'complete.json')
  validate_phase_record(rec,cid,'retrieval_phase1',fingerprint)
  for key in ('condition_definition','stage_ready_sha256','imagenet_sha256'):
   if rec.get(key)!=result[key]:raise ValueError('검색1단계 조건·영상·초기값 불일치')
  actual=sha(folder/'selected_weights.pth')
  if rec.get('weight_sha256')!=actual:raise ValueError('검색1단계 가중치 불일치')
  if rec.get('history_sha256')!=sha(folder/'history.jsonl'):raise ValueError('검색1단계 이력 불일치')
  result['previous_phase_sha256']=actual
 return result


def validate_checkpoint(saved,binding):
 if saved.get('schema')!=SCHEMA or not isinstance(saved.get('meta'),dict):raise ValueError('체크포인트 schema 불일치')
 if any(saved['meta'].get(k)!=v for k,v in binding.items()):raise ValueError('체크포인트 조건·단계·입력 결합 불일치')


def sync_history(folder,rows):
 payload=''.join(json.dumps(row,ensure_ascii=False,allow_nan=False)+'\n' for row in rows).encode('utf-8')
 path=folder/'history.jsonl'
 if path.exists():
  previous=path.read_bytes()
  if previous!=payload and not payload.startswith(previous):
   atomic_bytes(folder/('history.unbound.'+uuid.uuid4().hex+'.jsonl'),previous)
 atomic_bytes(path,payload)
 return sha(path)


def seal_phase(folder,binding,meta):
 exported=folder/'selected_weights.pth';actual=sha(exported)
 if meta.get('selected_weight_sha256')!=actual:raise ValueError('선택 가중치와 체크포인트 결합 불일치')
 atomic_json(folder/'complete.json',{**binding,'schema':SCHEMA,'completed':True,'weight_sha256':actual,
  'history_sha256':sync_history(folder,meta['history']),'epochs':meta['epoch']})
 return exported


def atomic_torch(path,data):
 path.parent.mkdir(parents=True,exist_ok=True)
 tmp=path.with_name(path.name+'.'+uuid.uuid4().hex+'.tmp')
 try:torch.save(data,tmp);os.replace(tmp,path)
 finally:tmp.unlink(missing_ok=True)


def checkpoint_state(model,optimizer,scaler,scheduler,memory,meta):
 return {'schema':SCHEMA,'model':model.state_dict(),'optimizer':optimizer.state_dict(),
         'scaler':scaler.state_dict(),'scheduler':scheduler.state_dict() if scheduler else None,
         'memory':memory_state(memory),'meta':deepcopy(meta),
         'rng':capture_rng_state(any(p.is_cuda for p in model.parameters()))}


def save_last(path,model,optimizer,scaler,scheduler,memory,meta):
 atomic_torch(path,checkpoint_state(model,optimizer,scaler,scheduler,memory,meta))


def gpu_gate(phase, log, root):
 if not torch.cuda.is_available():raise RuntimeError('CUDA GPU required; CPU fallback prohibited for full protocol')
 minimum=8 if phase=='verification' else 18
 started=time.monotonic()
 while True:
  require_running(root)
  free,total=torch.cuda.mem_get_info()
  if free/2**30>=minimum:return
  if time.monotonic()-started>=6*3600:raise RuntimeError(f'GPU memory wait timeout: {free/2**30:.1f} GiB free, requires {minimum}')
  log(f'GPU waiting: {free/2**30:.2f} GiB free; need {minimum} GiB');time.sleep(20)


def _loader(dataset,order,offset,workers,epoch):
 if offset<0 or offset>math.ceil(len(dataset)/BATCH):raise ValueError('Invalid checkpoint batch offset')
 # Subset does NOT leak test/validation examples into the training data.
 selected=[(index,draw) if isinstance(dataset,RetrievalDataset) else index
           for draw,index in enumerate(order) if draw>=offset*BATCH]
 return DataLoader(Subset(dataset,selected),batch_size=BATCH,shuffle=False,
                   num_workers=workers,pin_memory=True,persistent_workers=False,
                   generator=torch.Generator().manual_seed(SEED+epoch))


def author_parameter_name(name):
 """새 모듈 이름을 저자의 Sequential 매개변수 이름으로 대응합니다."""
 if name.startswith('backbone.'):
  part,_,tail=name[len('backbone.'):].partition('.')
  mapping={'conv1':'0','bn1':'1','relu':'2','maxpool':'3','layer1':'4','layer2':'5','layer3':'6','layer4':'7'}
  if part not in mapping:raise ValueError('원저자 이름 대응 불가: '+name)
  return '0.extractor_net.'+mapping[part]+'.'+tail
 for current,original in (('bottleneck.','1.bottle_neck_conv.'),('first.','1.first_fc.'),('second.','1.second_fc.')):
  if name.startswith(current):return original+name[len(current):]
 raise ValueError('원저자 검색 매개변수 대응 불가: '+name)


def _optimizer(model,phase,total_batches,epochs):
 if phase=='verification':return torch.optim.Adam(model.parameters(),lr=1e-4),None
 param_groups=[{'params':[],'weight_decay':1e-5},{'params':[],'weight_decay':0.}]
 for name,p in model.named_parameters():
  if not p.requires_grad:continue
  original=author_parameter_name(name)
  which=1 if ('bias' in original or 'bn' in original) else 0
  param_groups[which]['params'].append(p)
 groups=[g for g in param_groups if g['params']]
 opt=torch.optim.SGD(groups,lr=.158489,momentum=.9,weight_decay=1e-5)
 sched=torch.optim.lr_scheduler.OneCycleLR(opt,max_lr=.158489,
     total_steps=total_batches*epochs+1,pct_start=.3,anneal_strategy='cos',
     cycle_momentum=True,base_momentum=.85,max_momentum=.95,div_factor=25.,final_div_factor=10000.)
 return opt,sched


def _cbm():
 try:
  from pytorch_metric_learning import losses
 except ImportError as e:
  raise RuntimeError("Original author's pinned pytorch-metric-learning==0.9.94 not installed") from e
 from importlib.metadata import version,PackageNotFoundError
 try:v=version('pytorch-metric-learning')
 except PackageNotFoundError:v='missing'
 if v!='0.9.94':raise RuntimeError('Expected pytorch-metric-learning==0.9.94, found '+v)
 return losses.CrossBatchMemory(losses.ContrastiveLoss(),embedding_size=128,memory_size=128).cuda()


def _retrieval_validation(model,mem,stage,mode,rows,workers,root,cid,sanity_batches=None):
 from .evaluate import retrieval_metrics
 device=next(model.parameters()).device
 dataset=RetrievalDataset(stage,mode,rows,augment=False)
 loader=DataLoader(dataset,batch_size=BATCH,num_workers=workers,shuffle=False,pin_memory=device.type=='cuda')
 embs=[];labels=[]
 model.eval();mem.eval();total=0.;count=0
 # 저자 validation_step의 mixed16 배치32·CBM 패스를 먼저 수행합니다.
 with torch.no_grad():
  for index,(images,labs) in enumerate(loader):
   if sanity_batches is not None and index>=sanity_batches:break
   require_running(root,cid)
   context=torch.autocast('cuda',dtype=torch.float16) if device.type=='cuda' else nullcontext()
   with context:loss=mem(model(images.to(device)),labs.to(device))
   if not torch.isfinite(loss):raise FloatingPointError('검색 검증 손실 비유한')
   total+=float(loss);count+=1
  # BaseTester의 별도 FP32 전체 임베딩 패스를 배치32로 유지합니다.
  for images,labs in loader:
   require_running(root,cid)
   with torch.autocast(device.type,enabled=False):emb=model(images.to(device))
   if emb.dtype!=torch.float32 or not torch.isfinite(emb).all():raise FloatingPointError('FP32 검색 임베딩 비유한')
   embs.append(emb.cpu().numpy());labels.extend(labs.tolist())
 result=retrieval_metrics(np.concatenate(embs),np.asarray(labels),strict=True)
 return {'validation_loss':total/max(1,count),'validation_map_at_r':result['map_at_r'],'validation_precision_at_1':result['precision_at_1']}


def transactional_validation(call,model,memory):
 """중단된 validation의 부분 메모리·난수 상태를 완료로 저장하지 않습니다."""
 device=next(model.parameters()).device
 rng=capture_rng_state(device.type=='cuda');stored=memory_state(memory)
 try:return call()
 except BaseException:
  if memory is not None:restore_memory(memory,stored,device)
  restore_rng_state(rng,device.type=='cuda')
  raise


def _verification_validation(model,stage,mode,pairs,workers,root,cid):
 dataset=PairDataset(stage,mode,pairs)
 loader=DataLoader(dataset,batch_size=BATCH,num_workers=workers,shuffle=False,pin_memory=True)
 model.eval();total=0.;count=0
 with torch.no_grad():
  for index,(a,b,y) in enumerate(loader):
   if index%50==0:require_running(root,cid)
   pred=model(a.cuda(non_blocking=True),b.cuda(non_blocking=True))
   total+=float(F.binary_cross_entropy_with_logits(pred,y.cuda(non_blocking=True)))
   count+=1
 return {'validation_loss':total/max(1,count)}


def train_phase(root,stage,condition,protocol,weights,phase,workers,log,fingerprint):
 cid=condition['id'];mode=condition['mode']
 phase_folder=root/'work/runs'/cid/phase
 phase_folder.mkdir(parents=True,exist_ok=True)
 complete=read_json(phase_folder/'complete.json')
 exported=phase_folder/'selected_weights.pth'
 binding=phase_binding(root,stage,condition,weights,phase,fingerprint)
 if complete:
  validate_phase_record(complete,cid,phase,fingerprint)
  if (all(complete.get(k)==v for k,v in binding.items()) and exported.is_file()
      and complete.get('weight_sha256')==sha(exported)
      and complete.get('history_sha256')==sha(phase_folder/'history.jsonl')):
   log(cid,phase,'기존 훈련 완료 · 가중치 SHA256 검증 후 건너뛰기')
   return exported
  raise RuntimeError('Completed training record is corrupt or protocol changed: '+cid+' / '+phase)
 seed_everything(SEED,phase)
 gpu_gate(phase,log,root)
 is_verification=phase=='verification'
 if is_verification:
  net=VerificationNet(weights,checkpointing=True).cuda()
  epochs=VERIFICATION_EPOCHS
  base_pairs=protocol['verification']['train']
  full_batches=math.ceil(2*sum(label==1 for _,_,label in base_pairs)/BATCH)
 else:
  net=RetrievalNet(weights,checkpointing=True).cuda()
  if phase=='retrieval_phase1':
   for p in net.backbone.parameters():p.requires_grad_(False)
  else:
   prior=root/'work/runs'/cid/'retrieval_phase1'/'selected_weights.pth'
   if not prior.is_file():raise FileNotFoundError('Missing same-condition retrieval phase1 weights')
   net.load_state_dict(torch.load(prior,map_location='cpu',weights_only=True),strict=True)
  epochs=RETRIEVAL_PHASE1_EPOCHS if phase=='retrieval_phase1' else RETRIEVAL_PHASE2_EPOCHS
  full_batches=math.ceil(len(protocol['retrieval']['train'])/BATCH)
 optimizer,scheduler=_optimizer(net,phase,full_batches,epochs)
 scaler=torch.amp.GradScaler('cuda',enabled=not is_verification)
 memory=None if is_verification else _cbm()
 meta={**binding,'epoch':0,'batch':0,'global_step':0,'best_validation_loss':None,
       'bad_epochs':0,'loss_sum':0.,'samples':0,'finished':False,
       'sanity_completed':is_verification,'history':[],'selected_weight_sha256':None}
 last=phase_folder/'last.pt'
 if last.exists():
  saved=torch.load(last,map_location='cpu',weights_only=True)
  validate_checkpoint(saved,binding)
  net.load_state_dict(saved['model'],strict=True)
  optimizer.load_state_dict(saved['optimizer']);scaler.load_state_dict(saved['scaler'])
  if scheduler:scheduler.load_state_dict(saved['scheduler'])
  if memory is not None:restore_memory(memory,saved['memory'],next(net.parameters()).device)
  meta=saved['meta']
  restore_rng_state(saved['rng'],include_cuda=True)
  log(cid,phase,'이전 자체 체크포인트 재개',meta['epoch'],meta['batch'])
 if meta.get('finished'):
  return seal_phase(phase_folder,binding,meta)
 checkpoint_safe=True
 try:
  if not meta['sanity_completed']:
   transactional_validation(lambda:_retrieval_validation(net,memory,stage,mode,
       protocol['retrieval']['validation'],workers,root,cid,sanity_batches=2),net,memory)
   meta['sanity_completed']=True
   save_last(last,net,optimizer,scaler,scheduler,memory,meta)
  if not last.exists():save_last(last,net,optimizer,scaler,scheduler,memory,meta)
  for epoch in range(meta['epoch'],epochs):
   require_running(root,cid)
   if is_verification:
    items=rnp(base_pairs,protocol['names']['train'],epoch)
    dataset=PairDataset(stage,mode,items)
    order=np.random.RandomState(SEED+epoch).permutation(len(dataset)).tolist()
   else:
    dataset=RetrievalDataset(stage,mode,protocol['retrieval']['train'],augment=True,epoch=epoch)
    order=retrieval_mining_order(protocol['retrieval']['train'],epoch)
   offset=meta['batch'] if epoch==meta['epoch'] else 0
   loader=_loader(dataset,order,offset,workers,epoch)
   net.train();
   if memory:memory.train()
   summed=meta['loss_sum'] if offset else 0.; samples=meta['samples'] if offset else 0
   for index,batch in enumerate(loader,start=offset):
    if should_stop(root,cid):
     save_last(last,net,optimizer,scaler,scheduler,memory,meta)
     raise KeyboardInterrupt('13차 단계별 중단 요청: 체크포인트 저장 완료')
    # 적용 도중 중단되면 직전의 완료된 배치 체크포인트를 보존합니다.
    checkpoint_safe=False
    a=batch[0].cuda(non_blocking=True);y=batch[-1].cuda(non_blocking=True)
    optimizer.zero_grad(set_to_none=True)
    with torch.autocast('cuda',dtype=torch.float16,enabled=not is_verification):
     if is_verification:
      b=batch[1].cuda(non_blocking=True)
      loss=F.binary_cross_entropy_with_logits(net(a,b),y)
     else:loss=memory(net(a),y)
    if not torch.isfinite(loss):raise FloatingPointError('NaN/inf training loss; no automatic restart')
    if is_verification:loss.backward();optimizer.step()
    else:scaler.scale(loss).backward();scaler.step(optimizer);scaler.update()
    if scheduler:scheduler.step()
    summed+=float(loss.detach())*len(y);samples+=len(y)
    meta.update(epoch=epoch,batch=index+1,global_step=meta['global_step']+1,loss_sum=summed,samples=samples)
    checkpoint_safe=True
    if meta['global_step']%250==0:save_last(last,net,optimizer,scaler,scheduler,memory,meta)
    if index%25==0 or index+1==full_batches:
     atomic_json(root/'work/progress.json',{'condition':cid,'phase':phase,'status':'training',
      'epoch':epoch+1,'epochs':epochs,'step':index+1,'steps':full_batches,
      'loss':float(loss.detach()),'learning_rate':optimizer.param_groups[0]['lr'],
      'global_step':meta['global_step'],'batch_size':BATCH})
   checkpoint_safe=False
   atomic_json(root/'work/progress.json',{'condition':cid,'phase':phase,'status':'validating',
         'epoch':epoch+1,'epochs':epochs,'step':full_batches,'steps':full_batches})
   if is_verification:
    vals=transactional_validation(lambda:_verification_validation(net,stage,mode,
         protocol['verification']['validation'],workers,root,cid),net,memory)
    val_loss=vals['validation_loss']
    if meta['best_validation_loss'] is None or val_loss<meta['best_validation_loss']:
     meta['best_validation_loss']=val_loss;meta['bad_epochs']=0
     atomic_torch(exported,net.state_dict())
    else:meta['bad_epochs']+=1
   else:
    vals=transactional_validation(lambda:_retrieval_validation(net,memory,stage,mode,
         protocol['retrieval']['validation'],workers,root,cid),net,memory)
    atomic_torch(exported,net.state_dict())
   meta.update(epoch=epoch+1,batch=0,loss_sum=0.,samples=0,
        finished=(epoch+1==epochs or (is_verification and meta['bad_epochs']>=5)),
        selected_weight_sha256=sha(exported))
   meta['history'].append({'epoch':epoch+1,'loss':summed/max(1,samples),**vals,
       'timestamp':datetime.now(timezone.utc).isoformat()})
   checkpoint_safe=True
   save_last(last,net,optimizer,scaler,scheduler,memory,meta)
   sync_history(phase_folder,meta['history'])
   atomic_json(root/'work/progress.json',{'condition':cid,'phase':phase,'status':'epoch_complete',
       'epoch':epoch+1,'epochs':epochs,'step':full_batches,'steps':full_batches,
       'loss':summed/max(1,samples),**vals})
   log(cid,phase,'에폭 완료',epoch+1,'/',epochs,vals)
   if meta['finished']:break
  return seal_phase(phase_folder,binding,meta)
 except KeyboardInterrupt:
  if checkpoint_safe:save_last(last,net,optimizer,scaler,scheduler,memory,meta)
  else:log(cid,phase,'적용 중 중단: 부분 상태 대신 직전 안전 체크포인트를 보존합니다.')
  raise
 finally:
  del net,optimizer,memory,scaler,scheduler
  gc.collect();torch.cuda.empty_cache()
