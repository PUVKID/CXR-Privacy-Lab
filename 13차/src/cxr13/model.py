"""Original paper's two ResNet50 heads; ImageNet V1 weights ONLY, never prior CXR models."""
from __future__ import annotations
from contextlib import contextmanager, nullcontext
from pathlib import Path
import torch
from torch import nn
from torch.utils.checkpoint import checkpoint
from torchvision.models import resnet50
from .imagenet import safe_imagenet_weights

@contextmanager
def _preserve_running_bn(module):
 """Activation recomputation must not advance batchnorm's running stats twice."""
 saved=[(b,b.detach().clone()) for name,b in module.named_buffers() if
        name.endswith(('running_mean','running_var','num_batches_tracked'))]
 try:yield
 finally:
  with torch.no_grad():
   for current,old in saved:current.copy_(old)


class ResNetFeatures(nn.Module):
 def __init__(self,weights_path:Path,checkpointing=True):
  super().__init__()
  net=resnet50(weights=None)
  state=torch.load(safe_imagenet_weights(weights_path),map_location='cpu',weights_only=True)
  net.load_state_dict(state,strict=True)
  self.conv1=net.conv1;self.bn1=net.bn1;self.relu=net.relu;self.maxpool=net.maxpool
  self.layer1=net.layer1;self.layer2=net.layer2;self.layer3=net.layer3;self.layer4=net.layer4
  self.avgpool=net.avgpool
  self.checkpointing=checkpointing

 def _layer(self,part,x):
  if self.training and self.checkpointing and any(p.requires_grad for p in part.parameters()):
   def contexts():return nullcontext(),_preserve_running_bn(part)
   return checkpoint(part,x,use_reentrant=False,context_fn=contexts)
  return part(x)

 def forward(self,x):
  x=self.maxpool(self.relu(self.bn1(self.conv1(x))))
  for layer in (self.layer1,self.layer2,self.layer3,self.layer4):x=self._layer(layer,x)
  return x

class VerificationNet(nn.Module):
 """Shared ResNet50 -> sigmoid(128) -> absolute difference -> one logit."""
 def __init__(self,weights_path,checkpointing=True):
  super().__init__()
  self.backbone=ResNetFeatures(weights_path,checkpointing)
  self.fc=nn.Linear(2048,128)
  self.fc_end=nn.Linear(128,1)
 def encode(self,x):
  z=self.backbone(x)
  z=self.backbone.avgpool(z).flatten(1)
  return torch.sigmoid(self.fc(z))
 def forward(self,left,right):
  return self.fc_end(torch.abs(self.encode(left)-self.encode(right))).flatten()

class PoolConcat(nn.Module):
 def __init__(self):
  super().__init__();self.max=nn.AdaptiveMaxPool2d(5);self.avg=nn.AdaptiveAvgPool2d(5)
 def forward(self,x):return torch.cat([self.max(x),self.avg(x)],dim=1)

class RetrievalNet(nn.Module):
 """Author's 5x5 concatenated pooling, reshaping, 1x1 bottleneck & 128D head."""
 def __init__(self,weights_path,checkpointing=True):
  super().__init__()
  self.backbone=ResNetFeatures(weights_path,checkpointing)
  self.pool=PoolConcat()
  self.bottleneck=nn.Conv2d(2048,100,1,bias=False)
  self.first=nn.Sequential(nn.Flatten(),nn.BatchNorm1d(5000),nn.Dropout(.5),nn.Linear(5000,2048),nn.ReLU(inplace=True))
  self.second=nn.Sequential(nn.BatchNorm1d(2048),nn.Dropout(.25),nn.Linear(2048,128))
 def forward(self,x):
  z=self.pool(self.backbone(x))
  b,c,h,w=z.shape
  z=z.reshape(b,c//2,h*2,w)
  return self.second(self.first(self.bottleneck(z)))
