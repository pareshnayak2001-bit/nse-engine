"""Screener standalone pages for a random (hash) sample of BSE codes; one request at a time, resumable."""
import subprocess,time,os,glob,hashlib,pandas as pd,sys
P='/root/w/pg/';GAP=0.6;SHARE=float(sys.argv[1]);UA='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36'
os.makedirs(P,exist_ok=True);h=lambda c:int(hashlib.md5(c.encode()).hexdigest()[:8],16)/2**32
q=[c for c in open('q.txt').read().split() if h(c)<SHARE];print(len(q),flush=True);bad=0
for i,s in enumerate(q):
    if os.path.exists(P+s+'.html') or os.path.exists(P+s+'.none'):continue
    while True:
        c=subprocess.run(['curl','-sSL','-m','40','--compressed','-A',UA,'-w','%{http_code}','-o','/tmp/p.html',f'https://www.screener.in/company/{s}/'],capture_output=True,text=True).stdout;time.sleep(GAP)
        if c=='200':os.replace('/tmp/p.html',P+s+'.html');bad=0;break
        if c=='404':open(P+s+'.none','w').write(c);break
        bad+=1;print(time.strftime('%T'),s,c,flush=True);time.sleep(min(30*bad,240))
        if bad>8:sys.exit('blocked')
    if i%200==0:print(i,time.strftime('%T'),flush=True)
print('DONE')
