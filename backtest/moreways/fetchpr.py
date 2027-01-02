"""NSE daily PR zips 2010+: every company announcement (An) and board-meeting notice (Bm), kept as text. Zip file date = the trading day on which NSE published it."""
import os,io,zipfile,gzip,subprocess,time; from concurrent.futures import ThreadPoolExecutor
LAB=os.environ['LAB_DIR']; days=sorted(f[:8] for f in os.listdir(LAB+'/raw') if f.endswith('.gz') and f>='20100101')[::-1]
def one(s):
    p=f'{LAB}/pr/{s}.txt.gz'
    if os.path.exists(p): return 1
    for t in range(3):
        b=subprocess.run(['curl','-s','-m','60','-A','Mozilla/5.0',f'https://nsearchives.nseindia.com/archives/equities/bhavcopy/pr/PR{s[6:]}{s[4:6]}{s[2:4]}.zip'],capture_output=True).stdout
        try:
            z=zipfile.ZipFile(io.BytesIO(b)); o=b''
            for n in z.namelist():
                l=os.path.basename(n).lower()
                if l[:2] in('an','bm') and l.endswith('.txt'): o+=b'#'+l[:2].encode()+b'\n'+z.read(n)+b'\n'
            gzip.open(p,'wb').write(o); return 1
        except Exception: time.sleep(1+t)
    return 0
with ThreadPoolExecutor(8) as ex: r=list(ex.map(one,days))
print('DONE',sum(r),len(r))
