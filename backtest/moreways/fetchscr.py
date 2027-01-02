"""Screener public company pages (shareholding by quarter) for shares traded since 2024. One page every ~1.3 s."""
import os,sys,time,numpy as np; sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','twoweek')); import base; Z=base.load(); i=int(np.searchsorted(Z['D'].values,np.datetime64('2024-01-01')))
import subprocess,urllib.parse
q=Z['el'][i:].sum(0); S=Z['S'][np.argsort(-q,kind='stable')][:int((q>20).sum())]; print(len(S),flush=True); D=base.LAB+'/scrp/'; S=S[::-1] if len(sys.argv)>1 else S
for k,s in enumerate(S):
    p=D+s+'.html'
    if os.path.exists(p): continue
    for c in('consolidated/',''):
        b=subprocess.run(['curl','-s','-L','-m','25','-A','Mozilla/5.0',f'https://www.screener.in/company/{urllib.parse.quote(s,safe="")}/{c}'],capture_output=True).stdout; time.sleep(1.1)
        if b'quarterly-shp' in b: open(p,'wb').write(b); break
    if k%50==0: print(k,len(os.listdir(D)),time.strftime('%H:%M:%S'),flush=True)
print('DONE')
