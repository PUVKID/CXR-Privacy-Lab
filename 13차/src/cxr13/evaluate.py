"""정확한 자기 인덱스 제외 주지표와 명시적으로 분리한 저자 보조 비교입니다."""
from __future__ import annotations
import gc, json, math, os, time, shutil, uuid
from collections import Counter
from pathlib import Path
from .core import BATCH, atomic_json,read_json,sha,stage_file,require_running
from .integrity import (checked_file, load_record, check_binding, validate_metrics,
                        evaluation_binding, validate_evaluation)


def bootstrap(truth,prob,repeats=10000,seed=3,author=True,progress=None):
 import numpy as np
 from sklearn.metrics import roc_auc_score
 y=np.asarray(truth,dtype=np.int8).reshape(-1)
 score=np.asarray(prob,dtype=np.float64).reshape(-1)
 if len(y)!=len(score) or len(y)<3 or set(np.unique(y))!={0,1}:
  raise ValueError('Bootstrap needs two classes and equal-length predictions')
 rng=np.random.RandomState(seed)
 out=[]
 for i in range(repeats):
  selection=rng.randint(0,len(y)-1 if author else len(y),len(y))
  yi=y[selection]
  if np.unique(yi).size!=2:
   if author:raise ValueError('Author literal bootstrap sampled only one class; no fabricated CI')
   continue
  out.append(float(roc_auc_score(yi,score[selection])))
  if progress and i%200==0:progress(i+1,repeats)
 if not out:raise ValueError('No valid bootstrap samples')
 out.sort();count=len(out)
 low=float(out[int(.025*count)]) if author else float(np.quantile(out,.025))
 high=float(out[int(.975*count)]) if author else float(np.quantile(out,.975))
 return {'mean':float(np.mean(out)),'low':low,'high':high,'repeats':count,
  'method':('author_2022_excludes_last_observation_bug' if author else 'corrected_all_observations_percentile'),
  'seed':seed,'unit':'image_pair_not_patient_cluster'}


def verification_metrics(y,p):
 import numpy as np
 from sklearn.metrics import roc_auc_score,accuracy_score,precision_score,recall_score,f1_score,confusion_matrix
 y=np.asarray(y,dtype=np.int8);p=np.asarray(p,dtype=np.float64)
 if len(y)!=len(p) or not np.isfinite(p).all() or not set(np.unique(y)).issubset({0,1}):
  raise ValueError('Verification labels/scores invalid')
 binary=(p>.5).astype(np.int8)
 tn,fp,fn,tp=confusion_matrix(y,binary,labels=[0,1]).ravel()
 if not (tn+fp) or not (tp+fn):raise ValueError('Cannot evaluate a single-class test set')
 auc=float(roc_auc_score(y,p))
 return {'n_pairs':len(y),'auc':auc,'accuracy':float(accuracy_score(y,binary)),
   'precision':float(precision_score(y,binary,zero_division=0)),
   'recall':float(recall_score(y,binary,zero_division=0)),
   'specificity':float(tn/(tn+fp)),'f1':float(f1_score(y,binary,zero_division=0)),
   'tp':int(tp),'tn':int(tn),'fp':int(fp),'fn':int(fn),
   'threshold':.5}


def retrieval_metrics(vectors,ids,strict=True):
 import numpy as np
 from .faiss_local import flat_l2_search
 e=np.asarray(vectors,dtype=np.float32)
 labs=np.asarray(ids).astype(str)
 if e.ndim!=2 or len(e)!=len(labs) or not np.isfinite(e).all() or len(e)<2:
  raise ValueError('Invalid retrieval input')
 norms=np.linalg.norm(e,axis=1,keepdims=True)
 if not np.isfinite(norms).all() or (norms<=0).any():raise ValueError('영벡터·비유한 임베딩은 평가하지 않습니다.')
 e=e/norms
 label_counts=Counter(labs)
 k=min(1023,max(label_counts.values()),len(e)-1)
 if k<1:raise ValueError('No retrieval neighbors')
 # 이웃 검색은 CPU FlatL2로 고정하며 여기서 GPU 상태 조회·GPU 작업을 시작하지 않습니다.
 gpu_faiss=False
 distances,raw,faiss_version=flat_l2_search(np.ascontiguousarray(e),np.ascontiguousarray(e),k+1)
 if (raw<0).any():raise ValueError('FAISS incomplete neighbors')
 # 저자 skip-first는 동점에서 자기 영상이 남을 수 있으므로 보조 비교로만 보존합니다.
 author=raw[:,1:]
 # 주지표는 실제 원본 인덱스만 제외하고 남은 k개를 사용합니다.
 corrected=[]
 for i,row in enumerate(raw):
  keep=row[row!=i]
  if len(keep)<k:raise RuntimeError('No enough distinct source-image neighbors')
  corrected.append(keep[:k])
 corrected=np.asarray(corrected,dtype=np.int64)

 def aggregate(nn):
  valid=0;p1=0.;rprec=0.;m_ap=0.;chance=0.;tp=0
  for idx,pid in enumerate(labs):
   R=label_counts[pid]-1
   if R<=0:continue
   valid+=1
   limit=min(R,k)
   truth=(labs[nn[idx,:limit]]==pid).astype(np.float64)
   p1+=float(labs[nn[idx,0]]==pid)
   rprec+=float(truth.mean())
   m_ap+=float(np.sum((np.cumsum(truth)/np.arange(1,limit+1))*truth)/limit)
   chance+=float(R/(len(labs)-1))
  if valid==0:raise ValueError('All patients singleton; no re-identification test')
  return {'eligible_queries':valid,'precision_at_1':p1/valid,'map_at_r':m_ap/valid,
          'r_precision':rprec/valid,'chance_rank1':chance/valid}
 author_r=aggregate(author);corrected_r=aggregate(corrected)
 chance=corrected_r['chance_rank1'];attack=corrected_r['precision_at_1']
 strength=float(np.clip((attack-chance)/max(1-chance,1e-10),0,1))
 tie_count=sum(int(len(np.flatnonzero(d==d.min()))>1) for d in distances)
 return {**corrected_r,'n_queries':len(labs),'n_gallery':len(labs),
    'n_patients':len(label_counts),
    'custom_attack_failure':{'attack_failure_at_1_pct':100*(1-attack),
      'chance_adjusted_attack_failure_at_1_pct':100*(1-strength),
      'definition':'100*(1-primary_precision_at_1)',
      'warning':'사용자 정의 공격별 실패율이며 공식 논문 지표·익명성 보장이 아닙니다.'},
    'author_first_skip_auxiliary':{**author_r,'policy':'저자 보조 비교: 최근접 하나를 자기 영상으로 가정해 제외'},
    'tied_top_distance_queries':int(tie_count),
    'faiss_gpu':gpu_faiss,'faiss_version':faiss_version,
    'source':'exact_source_index_excluded_FAISS_flatL2',
    'privacy_warning':'Attacker-specific rank1 failure, not patient anonymization'}


class EvalVerificationDataset:
 def __init__(self,stage,mode,names,dataset):
  from torchvision import transforms
  from .datasets import MEAN,STD
  self.stage=stage;self.mode=mode;self.names=names;self.dataset=dataset
  self.transform=transforms.Compose([transforms.Resize((256,256)),transforms.ToTensor(),transforms.Normalize(MEAN,STD)])
 def __len__(self):return len(self.names)
 def __getitem__(self,i):
  from PIL import Image
  name=self.names[i]
  with Image.open(stage_file(self.stage,self.dataset,name,self.mode)) as im:
   return self.transform(im.convert('RGB')),i


def _verification(root,condition,stage,model,protopairs,dataset,workers,log):
 import numpy as np
 import torch
 from torch.utils.data import DataLoader
 names=sorted({im for a,b,_ in protopairs for im in (a,b)})
 loader=DataLoader(EvalVerificationDataset(stage,condition['mode'],names,dataset),
                   batch_size=BATCH,num_workers=workers,pin_memory=True)
 model.eval();enc=np.zeros((len(names),128),dtype=np.float32)
 with torch.no_grad():
  for i,(images,ind) in enumerate(loader):
   if i%50==0:require_running(root,condition['id'])
   enc[ind.numpy()]=model.encode(images.cuda(non_blocking=True)).float().cpu().numpy()
 lookup={v:i for i,v in enumerate(names)}
 y=[];probs=[]
 with torch.no_grad():
  for start in range(0,len(protopairs),4096):
   require_running(root,condition['id'])
   batch=protopairs[start:start+4096]
   a=np.asarray([lookup[x] for x,_,_ in batch]);b=np.asarray([lookup[z] for _,z,_ in batch])
   diff=np.abs(enc[a]-enc[b]).astype(np.float32)
   with torch.no_grad():
    xt=torch.from_numpy(diff).cuda()
    score=torch.sigmoid(model.fc_end(xt)).flatten().cpu().numpy()
   probs.extend(score.tolist());y.extend([z for _,_,z in batch])
 metr=verification_metrics(y,probs)
 metr['bootstrap_author']=bootstrap(y,probs,10000,seed=3,author=True)
 metr['bootstrap_corrected']=bootstrap(y,probs,10000,seed=3,author=False)
 np.savez_compressed(root/'work/runs'/condition['id']/(dataset+'_verification_predictions.npz'),
    labels=np.asarray(y,dtype=np.int8),predictions=np.asarray(probs,dtype=np.float32))
 return metr


def _retrieval(root,condition,stage,model,rows,dataset,workers,log):
 import numpy as np
 import torch
 from torch.utils.data import DataLoader
 from .datasets import RetrievalDataset
 data=RetrievalDataset(stage,condition['mode'],rows,dataset=dataset,augment=False)
 loader=DataLoader(data,batch_size=BATCH,num_workers=workers,shuffle=False,pin_memory=True)
 model.eval();enc=[];labels=[]
 with torch.no_grad():
  for i,(x,ids) in enumerate(loader):
   if i%50==0:require_running(root,condition['id'])
   emb=model(x.cuda(non_blocking=True))
   enc.append(emb.float().cpu().numpy());labels.extend(ids.numpy().tolist())
 vectors=np.concatenate(enc)
 folder=root/'work/runs'/condition['id']
 np.savez_compressed(folder/(dataset+'_retrieval_embeddings.npz'),embeddings=vectors,
                     labels=np.asarray(labels,dtype=np.int64))
 return retrieval_metrics(vectors,labels)


def preserve_partial_evaluation(root,cond,fingerprint):
 # 미봉인 부분 결과는 재사용하지 않습니다. 같은 조건의 정상 부분 원문을 보존한 뒤 전면 재평가합니다.
 folder=Path(root)/'work/runs'/cond['id'];path=folder/'evaluation_results.json'
 if (folder/'evaluation_complete.json').exists():raise ValueError('봉인된 평가는 부분 보존 경로로 우회하지 않습니다.')
 binding=evaluation_binding(root,cond,fingerprint);partial=load_record(path)
 check_binding(partial,binding)
 if partial.get('completed') is not False:raise RuntimeError('봉인 없는 완료 주장·오염 결과는 보존하고 거절합니다.')
 validate_metrics(partial,binding['weights'],allow_partial=True)
 files=[checked_file(path)]
 for dataset in ('NIH_ChestXray14','COVID19'):
  for suffix in ('verification_predictions','retrieval_embeddings'):
   candidate=folder/(dataset+'_'+suffix+'.npz')
   if candidate.exists():files.append(checked_file(candidate))
 archive=folder/'중단평가_보존'/uuid.uuid4().hex;archive.mkdir(parents=True,exist_ok=False)
 records=[]
 for source in files:
  before=sha(source);target=archive/source.name
  shutil.copyfile(source,target)
  if sha(target)!=before or sha(source)!=before:raise ValueError('부분 평가 원문 보존 중 SHA가 바뀌었습니다.')
  records.append({'name':source.name,'bytes':source.stat().st_size,'sha256':before})
 atomic_json(archive/'보존_근거.json',{'condition':cond,'fingerprint':fingerprint,'files':records,
  'policy':'미봉인 부분 결과와 NPZ 원문 보존 후 동일 조건 전체 재평가; 측정값 소급 재사용 없음'})
 for source,record in zip(files,records):
  if sha(checked_file(source))!=record['sha256']:raise ValueError('부분 평가 보존 후 원문이 바뀌었습니다.')
 # 모든 원문 보존·검증이 끝난 뒤에만 작업 위치를 비웁니다. 보존 사본은 삭제하지 않습니다.
 for source in files:source.unlink()
 return archive


def evaluate(root,stage,cond,protocol,weights,fingerprint,workers,log):
 cid=cond['id'];folder=root/'work/runs'/cid
 folder.mkdir(parents=True,exist_ok=True)
 path=folder/'evaluation_results.json'
 if (folder/'evaluation_complete.json').exists():
  result=validate_evaluation(root,cond,fingerprint)
  log(cid,'조건·단계 seal·가중치·완료 평가 SHA 검증 후 재사용',path)
  return result
 if path.exists():
  archive=preserve_partial_evaluation(root,cond,fingerprint)
  log(cid,'중단 평가 원문·NPZ 보존 후 같은 조건 전면 재평가',archive)
 binding=evaluation_binding(root,cond,fingerprint)
 import torch
 from .model import VerificationNet,RetrievalNet
 if not torch.cuda.is_available():raise RuntimeError('GPU needed for evaluation')
 output={**binding,
   'author_commit':'880168f564afa07936a8d8fb3b868b140ab937d9',
   'datasets':['NIH_ChestXray14','COVID19'],'NIH':{},'COVID19':{},'completed':False}
 for task,model_class,phase in (
   ('verification',VerificationNet,'verification'),('retrieval',RetrievalNet,'retrieval_phase2')):
  w=folder/phase/'selected_weights.pth'
  checkpoint=read_json(folder/phase/'complete.json')
  if not w.is_file() or not checkpoint or sha(w)!=binding['weights'][phase]:
   raise RuntimeError('Missing/mismatched completed model for evaluation '+phase)
  model=model_class(weights,checkpointing=False).cuda().eval()
  model.load_state_dict(torch.load(w,map_location='cpu',weights_only=True),strict=True)
  for data_key,dataset in (('NIH','NIH_ChestXray14'),('COVID19','COVID19')):
   existing=output[data_key].get(task)
   if existing and existing.get('weight_sha256')==sha(w):
    log(cid,task,data_key,'기존 시험 결과 재사용');continue
   require_running(root,cid)
   log(cid,'평가',task,data_key)
   atomic_json(root/'work/progress.json',{'condition':cid,'phase':'evaluation_'+task,
       'status':data_key,'epoch':0,'step':0})
   if task=='verification':
    pairs=protocol['verification']['test' if data_key=='NIH' else 'covid_test']
    metrics=_verification(root,cond,stage,model,pairs,dataset,workers,log)
   else:
    rows=protocol['retrieval']['test' if data_key=='NIH' else 'covid_test']
    metrics=_retrieval(root,cond,stage,model,rows,dataset,workers,log)
   metrics['weight_sha256']=sha(w)
   output[data_key][task]=metrics
   atomic_json(path,output)
  del model;gc.collect();torch.cuda.empty_cache()
 output['completed']=all('verification' in output[key] and 'retrieval' in output[key] for key in ('NIH','COVID19'))
 if not output['completed']:raise RuntimeError('Missing evaluation on one of NIH/COVID')
 atomic_json(path,output)
 atomic_json(folder/'evaluation_complete.json',{**binding,'result_sha256':sha(path),'completed':True})
 return validate_evaluation(root,cond,fingerprint)
